import psutil
import sqlite3
import time
import threading
import numpy as np
import pandas as pd
import subprocess
import platform
from datetime import datetime, date
from win11toast import toast
import os

class NetworkMonitor:
    def __init__(self, db_path="network_data.db"):
        self.db_path = db_path
        self._init_db()
        
        self.is_running = False
        self.lock = threading.Lock()
        
        # O(1) Previous State for Delta Calculation
        self.prev_bytes_sent = 0
        self.prev_bytes_recv = 0
        self.prev_time = time.time()
        
        # Real-time state
        self.current_upload_speed = 0.0 # bytes/sec
        self.current_download_speed = 0.0 # bytes/sec
        
        # ML Models (using numpy heuristics)
        self.is_models_trained = False
        
        # Stats for anomaly detection
        self.mean_upload = 0
        self.std_upload = 0
        self.mean_download = 0.0
        self.std_download = 0.0
        
        self.monitor_thread = threading.Thread() # Initial empty thread
        self.lin_reg_coefs = np.array([0.0, 0.0])
        
        # Per-Process & Health State
        self.process_traffic = {} # pid: {name, sent, recv}
        self.latency = 0.0 # ms
        self.health_score = 100
        
        self.anomaly_detected = False
        self.predicted_days_to_cap = -1
        self.data_cap_bytes = 1_000_000_000_000 # 1 Terabyte Default Cap
        
        # Initialize initial counters
        counters = psutil.net_io_counters()
        self.prev_bytes_sent = counters.bytes_sent
        self.prev_bytes_recv = counters.bytes_recv
        self.prev_time = time.time()

    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute('''
            CREATE TABLE IF NOT EXISTS usage_log (
                timestamp DATETIME PRIMARY KEY,
                upload_bytes INTEGER,
                download_bytes INTEGER
            )
        ''')
        c.execute('''
            CREATE TABLE IF NOT EXISTS daily_usage (
                date DATE PRIMARY KEY,
                total_bytes INTEGER
            )
        ''')
        conn.commit()
        conn.close()

    def _log_to_db(self, upload_bytes, download_bytes):
        now = datetime.now()
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        
        # Log granular ping
        c.execute("INSERT INTO usage_log VALUES (?, ?, ?)", 
                  (now, upload_bytes, download_bytes))
        
        # Update daily aggregate
        today = date.today()
        c.execute("SELECT total_bytes FROM daily_usage WHERE date = ?", (today,))
        row = c.fetchone()
        
        total = upload_bytes + download_bytes
        if row is None:
            c.execute("INSERT INTO daily_usage VALUES (?, ?)", (today, total))
        else:
            c.execute("UPDATE daily_usage SET total_bytes = total_bytes + ? WHERE date = ?", (total, today))
            
        conn.commit()
        conn.close()

    def _train_ml_models(self):
        try:
            conn = sqlite3.connect(self.db_path)
            # Fetch recent history for Isolation Forest (last 1000 logs)
            df_logs = pd.read_sql_query("SELECT * FROM usage_log ORDER BY timestamp DESC LIMIT 1000", conn)
            
            # Fetch daily for Linear Reg
            df_daily = pd.read_sql_query("SELECT * FROM daily_usage ORDER BY date ASC", conn)
            conn.close()
            
            if len(df_logs) >= 50:
                features_up = df_logs['upload_bytes'].values
                features_down = df_logs['download_bytes'].values
                self.mean_upload, self.std_upload = np.mean(features_up), np.std(features_up)
                self.mean_download, self.std_download = np.mean(features_down), np.std(features_down)
                
            if len(df_daily) >= 3:
                # Simple Linear Regression via numpy polyfit (degree 1)
                df_daily['cumulative'] = df_daily['total_bytes'].cumsum()
                X = np.arange(len(df_daily))
                y = df_daily['cumulative'].values
                # [slope, intercept]
                self.lin_reg_coefs = np.polyfit(X, y, 1)
                
            if len(df_logs) >= 50 and len(df_daily) >= 3:
                self.is_models_trained = True
                
        except Exception as e:
            print(f"ML Model Training Error: {e}")

    def _monitor_loop(self):
        while self.is_running:
            time.sleep(1.0) # Tick every 1 second
            
            counters = psutil.net_io_counters()
            current_time = time.time()
            
            delta_sent = counters.bytes_sent - self.prev_bytes_sent
            delta_recv = counters.bytes_recv - self.prev_bytes_recv
            time_interval = current_time - self.prev_time
            
            if time_interval > 0:
                with self.lock:
                    self.current_upload_speed = delta_sent / time_interval
                    self.current_download_speed = delta_recv / time_interval
            
            self._log_to_db(delta_sent, delta_recv)
            
            # ML Anomaly Detection (Flow State) using Z-Score > 3 (Anomaly)
            if self.is_models_trained and (delta_sent > 0 or delta_recv > 0):
                up_z = (delta_sent - self.mean_upload) / (self.std_upload + 1)
                down_z = (delta_recv - self.mean_download) / (self.std_download + 1)
                
                with self.lock:
                    is_anomaly = up_z > 3.0 or down_z > 3.0
                    if is_anomaly and not self.anomaly_detected:
                        self.anomaly_detected = True
                        toast('Whinhosa Network Manager', '⚠️ Data Leak Detected! Abnormal background traffic flow.', duration='short')
                    elif not is_anomaly:
                        self.anomaly_detected = False
                        
            # ML Predictive Cap
            if self.is_models_trained:
                with self.lock:
                    # Predict slope (bytes per day)
                    daily_rate = self.lin_reg_coefs[0]
                    if daily_rate > 0:
                        conn = sqlite3.connect(self.db_path)
                        c = conn.cursor()
                        c.execute("SELECT SUM(total_bytes) FROM daily_usage")
                        current_total = c.fetchone()[0] or 0
                        conn.close()
                        
                        remaining_bytes = self.data_cap_bytes - current_total
                        if remaining_bytes > 0:
                            self.predicted_days_to_cap = int(remaining_bytes / daily_rate)
                        else:
                            self.predicted_days_to_cap = 0
            
            # Per-Process Update (O(n) but limited to top)
            try:
                new_process_stats = {}
                # This can be heavy, so we only sample a few or use a more efficient way if needed
                # For now, let's get connections and map them
                for conn in psutil.net_connections(kind='inet'):
                    if conn.status == 'ESTABLISHED' and conn.pid:
                        try:
                            p = psutil.Process(conn.pid)
                            name = p.name()
                            if name not in new_process_stats:
                                new_process_stats[name] = 0
                            # Note: psutil doesn't give per-connection bytes easily without io_counters per process
                        except: continue
                
                # Real approach for per-process bytes: use p.io_counters()
                proc_data = []
                for proc in psutil.process_iter(['pid', 'name', 'io_counters']):
                    try:
                        io = proc.info['io_counters']
                        if io:
                            proc_data.append({
                                "name": proc.info['name'],
                                "total": io.read_bytes + io.write_bytes
                            })
                    except: continue
                
                # Sort and keep top 5
                proc_data.sort(key=lambda x: x['total'], reverse=True)
                with self.lock:
                    self.process_traffic = proc_data[:5]
            except: pass

            # Latency Check (Ping)
            try:
                host = "8.8.8.8"
                param = "-n" if platform.system().lower() == "windows" else "-c"
                command = ["ping", param, "1", host]
                output = subprocess.check_output(command).decode()
                if "time=" in output:
                    time_str = output.split("time=")[1].split("ms")[0].strip()
                    self.latency = float(time_str)
                    # Simple health score: 0-100 (100 is < 20ms, 0 is > 500ms)
                    self.health_score = max(0, min(100, int(100 - (self.latency / 5))))
            except:
                self.latency = -1
                self.health_score = 0

            self.prev_bytes_sent = counters.bytes_sent
            self.prev_bytes_recv = counters.bytes_recv
            self.prev_time = current_time

    def start(self):
        if not self.is_running:
            self.is_running = True
            
            # Start background ML trainer (runs once initially)
            threading.Thread(target=self._train_ml_models, daemon=True).start()
            
            # Start Core Monitor Loop
            self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
            self.monitor_thread.start()

    def stop(self):
        self.is_running = False
        if hasattr(self, 'monitor_thread'):
            self.monitor_thread.join(timeout=2)
            
    def get_stats(self):
        with self.lock:
            return {
                "upload_speed": self.current_upload_speed,
                "download_speed": self.current_download_speed,
                "anomaly": self.anomaly_detected,
                "days_to_cap": self.predicted_days_to_cap,
                "process_traffic": self.process_traffic,
                "latency": self.latency,
                "health_score": self.health_score
            }

    def get_today_usage(self):
        try:
            conn = sqlite3.connect(self.db_path)
            c = conn.cursor()
            today = date.today()
            c.execute("SELECT total_bytes FROM daily_usage WHERE date = ?", (today,))
            row = c.fetchone()
            conn.close()
            return row[0] if row else 0
        except:
            return 0

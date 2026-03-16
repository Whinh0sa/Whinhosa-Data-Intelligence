import customtkinter as ctk
import pywinstyles
import pystray
from PIL import Image, ImageDraw
import threading
import os
import sys
import time
from network_monitor import NetworkMonitor

# Whinhosa Integrated Palette (Color Theory Refined)
# Using HSL-based harmony for both modes
PALETTE = {
    "dark": {
        "bg": "#0B0B0B",
        "card": "#1A1A1A",
        "card_inner": "#222222",
        "text_main": "#F5F5F5",
        "text_sub": "#A0A0A0",
        "purple": "#9126EF", # Electric Purple
        "lime": "#32CD32",   # Cyber Neon Lime
        "danger": "#FF3131",
        "border": "#2A2A2A"
    },
    "light": {
        "bg": "#F0F2F5",
        "card": "#FFFFFF",
        "card_inner": "#F8F9FA",
        "text_main": "#1A1A1B",
        "text_sub": "#65676B",
        "purple": "#7D12E8", # Deepened for light contrast
        "lime": "#28A745",   # Standardized for light contrast
        "danger": "#D73A49",
        "border": "#E4E6EB"
    }
}

class FloatingCounter(ctk.CTkToplevel):
    def __init__(self, parent, monitor, current_theme="dark"):
        super().__init__(master=parent)
        self.monitor = monitor
        self.current_theme = current_theme
        
        # Window Setup
        self.overrideredirect(True) 
        self.geometry("160x70")
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.9)
        
        # Rounding the window (Canvas trick for high mobility/compatibility)
        self.canvas = ctk.CTkCanvas(self, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        
        # Draggable
        self.canvas.bind("<Button-1>", self._start_move)
        self.canvas.bind("<B1-Motion>", self._do_move)

        self.apply_theme(current_theme)
        self.update_stats()

    def apply_theme(self, theme):
        self.current_theme = theme
        colors = PALETTE[theme]
        self.configure(fg_color=colors["bg"])
        self.canvas.configure(bg=colors["bg"])
        
        # Create/Update labels on canvas or as children
        if hasattr(self, 'dl_lbl'): self.dl_lbl.destroy()
        if hasattr(self, 'ul_lbl'): self.ul_lbl.destroy()
        
        self.dl_lbl = ctk.CTkLabel(self.canvas, text="D: 0.0 B/s", font=("Segoe UI", 11, "bold"), text_color=colors["purple"])
        self.dl_lbl.place(relx=0.5, rely=0.35, anchor="center")
        
        self.ul_lbl = ctk.CTkLabel(self.canvas, text="U: 0.0 B/s", font=("Segoe UI", 11, "bold"), text_color=colors["lime"])
        self.ul_lbl.place(relx=0.5, rely=0.65, anchor="center")
        
        pywinstyles.set_opacity(self, value=0.9)
        pywinstyles.apply_style(self, "normal")

    def _start_move(self, event):
        self.x = event.x
        self.y = event.y

    def _do_move(self, event):
        deltax = event.x - self.x
        deltay = event.y - self.y
        x = self.winfo_x() + deltax
        y = self.winfo_y() + deltay
        self.geometry(f"+{x}+{y}")

    def format_speed(self, size):
        for unit in ['B/s', 'K/s', 'M/s', 'G/s']:
            if size < 1024: return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} T/s"

    def update_stats(self):
        stats = self.monitor.get_stats()
        self.dl_lbl.configure(text=f"D: {self.format_speed(stats['download_speed'])}")
        self.ul_lbl.configure(text=f"U: {self.format_speed(stats['upload_speed'])}")
        self.after(1000, self.update_stats)

class NetworkManagerApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        self.current_theme = "dark"
        self.stealth_mode = False
        
        # Window Config
        self.title("Whinhosa Network Intelligence")
        self.geometry("750x600")
        ctk.set_appearance_mode("dark")
        
        # Initialize Monitor
        self.monitor = NetworkMonitor()
        self.monitor.start()

        self._build_ui()
        self.floating_counter = FloatingCounter(self, self.monitor, self.current_theme)
        self._setup_tray()
        self.update_loop()

    def _setup_tray(self):
        # Create a simple icon image
        image = Image.new('RGB', (64, 64), color=PALETTE[self.current_theme]["bg"])
        d = ImageDraw.Draw(image)
        d.ellipse((16, 16, 48, 48), fill=PALETTE[self.current_theme]["purple"])
        
        menu = pystray.Menu(
            pystray.MenuItem('Show Dashboard', self._show_dashboard),
            pystray.MenuItem('Toggle Floating Counter', self._toggle_counter),
            pystray.MenuItem('Toggle Light/Dark', self.toggle_theme),
            pystray.MenuItem('Exit', self.on_closing)
        )
        self.tray_icon = pystray.Icon("NetworkMgr", image, "Whinhosa Network", menu)
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def _show_dashboard(self):
        self.deiconify()
        self.lift()

    def _toggle_counter(self):
        if self.floating_counter.winfo_viewable():
            self.floating_counter.withdraw()
        else:
            self.floating_counter.deiconify()

    def toggle_theme(self):
        self.current_theme = "light" if self.current_theme == "dark" else "dark"
        ctk.set_appearance_mode(self.current_theme)
        colors = PALETTE[self.current_theme]
        
        self.configure(fg_color=colors["bg"])
        self.floating_counter.apply_theme(self.current_theme)
        self.header.configure(fg_color="transparent")
        self.perf_card.configure(fg_color=colors["card"])
        self.dl_card.configure(fg_color=colors["card_inner"])
        self.ul_card.configure(fg_color=colors["card_inner"])
        self.anomaly_bar.configure(fg_color=colors["bg"])
        
        # Redraw UI labels
        self.update_loop() # Forces a text color refresh if needed

    def _toggle_stealth(self):
        self.stealth_mode = not self.stealth_mode
        if self.stealth_mode:
            self.stealth_btn.configure(text="STEALTH: ON", fg_color=PALETTE[self.current_theme]["purple"])
            # Suggest closing background apps logic could go here
        else:
            self.stealth_btn.configure(text="STEALTH MODE", fg_color="#333333")

    def _build_ui(self):
        colors = PALETTE[self.current_theme]
        self.configure(fg_color=colors["bg"])
        pywinstyles.apply_style(self, "mica")

        # Header
        self.header = ctk.CTkFrame(self, fg_color="transparent")
        self.header.pack(fill="x", padx=40, pady=(30, 10))
        
        self.title_lbl = ctk.CTkLabel(self.header, text="Network Intelligence", 
                                      font=("Segoe UI", 28, "bold"), text_color=colors["text_main"])
        self.title_lbl.pack(side="left")
        
        self.theme_btn = ctk.CTkButton(self.header, text="🌓", width=40, fg_color="transparent", 
                                       text_color=colors["text_sub"], command=self.toggle_theme)
        self.theme_btn.pack(side="right", padx=10)

        # Performance Stats Card
        self.perf_card = ctk.CTkFrame(self, fg_color=colors["card"], corner_radius=25)
        self.perf_card.pack(fill="both", expand=True, padx=40, pady=10)
        
        # Top Row: Health & Connectivity
        self.top_row = ctk.CTkFrame(self.perf_card, fg_color="transparent")
        self.top_row.pack(fill="x", padx=30, pady=(20, 0))
        
        self.health_lbl = ctk.CTkLabel(self.top_row, text="HEALTH: 100%", font=("Segoe UI", 12, "bold"), text_color=colors["lime"])
        self.health_lbl.pack(side="left")
        
        self.latency_lbl = ctk.CTkLabel(self.top_row, text="LATENCY: 12ms", font=("Segoe UI", 12), text_color=colors["text_sub"])
        self.latency_lbl.pack(side="left", padx=20)

        # Speed Display
        self.speed_grid = ctk.CTkFrame(self.perf_card, fg_color="transparent")
        self.speed_grid.pack(fill="x", pady=20)
        
        self.dl_card = ctk.CTkFrame(self.speed_grid, fg_color=colors["card_inner"], corner_radius=20, width=300, height=140)
        self.dl_card.pack_propagate(False)
        self.dl_card.pack(side="left", expand=True, padx=20)
        ctk.CTkLabel(self.dl_card, text="DOWNLOAD", font=("Segoe UI", 12), text_color=colors["text_sub"]).pack(pady=(20, 0))
        self.dl_val = ctk.CTkLabel(self.dl_card, text="0.0 MB/s", font=("Segoe UI", 38, "bold"), text_color=colors["purple"])
        self.dl_val.pack()

        self.ul_card = ctk.CTkFrame(self.speed_grid, fg_color=colors["card_inner"], corner_radius=20, width=300, height=140)
        self.ul_card.pack_propagate(False)
        self.ul_card.pack(side="left", expand=True, padx=20)
        ctk.CTkLabel(self.ul_card, text="UPLOAD", font=("Segoe UI", 12), text_color=colors["text_sub"]).pack(pady=(20, 0))
        self.ul_val = ctk.CTkLabel(self.ul_card, text="0.0 MB/s", font=("Segoe UI", 38, "bold"), text_color=colors["lime"])
        self.ul_val.pack()

        # Middle Section: Processes
        self.proc_title = ctk.CTkLabel(self.perf_card, text="TOP FLOW PROCESSES", font=("Segoe UI", 11, "bold"), text_color=colors["text_sub"])
        self.proc_title.pack(anchor="w", padx=40, pady=(10, 5))
        
        self.proc_frame = ctk.CTkFrame(self.perf_card, fg_color="transparent")
        self.proc_frame.pack(fill="x", padx=40)
        self.proc_labels = []
        for i in range(3):
            lbl = ctk.CTkLabel(self.proc_frame, text="", font=("Consolas", 10), text_color=colors["text_main"])
            lbl.pack(anchor="w")
            self.proc_labels.append(lbl)

        # Anomaly Status
        self.anomaly_bar = ctk.CTkFrame(self.perf_card, fg_color=colors["bg"], corner_radius=15, height=50)
        self.anomaly_bar.pack(fill="x", padx=40, pady=20)
        self.anomaly_bar.pack_propagate(False)
        self.anomaly_text = ctk.CTkLabel(self.anomaly_bar, text="FLOW PATTERN: STABLE", font=("Segoe UI", 12, "bold"), text_color=colors["text_sub"])
        self.anomaly_text.pack(expand=True)

        # Actions
        self.actions = ctk.CTkFrame(self, fg_color="transparent")
        self.actions.pack(fill="x", padx=40, pady=20)
        
        self.stealth_btn = ctk.CTkButton(self.actions, text="STEALTH MODE", width=140, fg_color="#333333", command=self._toggle_stealth)
        self.stealth_btn.pack(side="left")
        
        ctk.CTkButton(self.actions, text="Restore Default", width=140, fg_color="transparent", border_width=1, command=self.withdraw).pack(side="left", padx=10)
        ctk.CTkButton(self.actions, text="SHUTDOWN", width=140, fg_color="#222222", hover_color=colors["danger"], command=self.on_closing).pack(side="right")

    def format_bytes(self, size, is_speed=True):
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024:
                return f"{size:.2f} {unit}" + ("/s" if is_speed else "")
            size /= 1024
        return f"{size:.2f} TB"

    def update_loop(self):
        colors = PALETTE[self.current_theme]
        stats = self.monitor.get_stats()
        
        # Update Speeds
        self.dl_val.configure(text=self.format_bytes(stats["download_speed"]), text_color=colors["purple"])
        self.ul_val.configure(text=self.format_bytes(stats["upload_speed"]), text_color=colors["lime"])
        
        # Update Health
        self.health_lbl.configure(text=f"HEALTH: {stats['health_score']}%", text_color=colors["lime"] if stats['health_score'] > 70 else colors["danger"])
        self.latency_lbl.configure(text=f"LATENCY: {int(stats['latency'])}ms" if stats['latency'] != -1 else "LATENCY: OFFLINE", text_color=colors["text_sub"])
        
        # Update Processes
        top_procs = stats.get("process_traffic", [])
        for i, lbl in enumerate(self.proc_labels):
            if i < len(top_procs):
                name = top_procs[i]['name'][:20]
                usage = self.format_bytes(top_procs[i]['total'], False)
                lbl.configure(text=f"> {name:<20} | {usage:>10}", text_color=colors["text_main"])
            else:
                lbl.configure(text="")

        # Update Anomaly
        if stats["anomaly"]:
            self.anomaly_text.configure(text="⚠️ IRREGULAR TRAFFIC DETECTED", text_color=colors["danger"])
            self.anomaly_bar.configure(border_width=1, border_color=colors["danger"])
        else:
            self.anomaly_text.configure(text="SYSTEM FLOW: SECURE & ENCRYPTED", text_color=colors["lime"])
            self.anomaly_bar.configure(border_width=0)

        # Update theme-dependent static text
        self.title_lbl.configure(text_color=colors["text_main"])
        self.proc_title.configure(text_color=colors["text_sub"])
        
        self.after(1000, self.update_loop)

    def on_closing(self):
        try: self.tray_icon.stop()
        except: pass
        self.monitor.stop()
        self.destroy()
        sys.exit()

if __name__ == "__main__":
    app = NetworkManagerApp()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()

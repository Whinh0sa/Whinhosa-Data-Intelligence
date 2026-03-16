# Whinhosa Network Intelligence

A high-performance, real-time Windows network data manager featuring a soft Mica UI, machine learning-driven anomaly detection, and an always-on-top draggable mini-counter.

![Main Dashboard](https://raw.githubusercontent.com/username/repo/main/assets/preview.png)

## Core Features
- **Real-time Monitoring**: Precise $O(1)$ calculations for Up/Down speeds.
- **Floating Mini-Counter**: Draggable, minimalist overlay with rounded corners.
- **Network Health**: Integrated ping-based QoS score and stability tracking.
- **Per-Process Traffic**: Identify which applications are consuming your bandwidth.
- **Flow State ML**: Heuristic-based anomaly detection (Isolation Forest & Z-Score) to flag potential data leaks.
- **Predictive Caps**: Linear regression models to predict ISP data cap dates based on usage patterns.
- **Stealth Mode**: One-click toggling for minimizing background telemetry.
- **Adaptive UI**: Full support for both **Light** and **Dark** modes with refined color theory.

## Technology Stack
- **UI**: CustomTkinter, pywinstyles (Mica/Acrylic effects).
- **Backend**: psutil, SQLite3.
- **Intelligence**: Numpy (Statistics & Linear Algebra).

## Installation
1. Clone the repository.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the application:
   ```bash
   python main.py
   ```

## Security & Privacy
Whinhosa Network Intelligence is designed with privacy in mind. No data ever leaves your machine. All monitoring, ML predictions, and usage logs are stored in a local SQLite database.

## Creative Commons / License
This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

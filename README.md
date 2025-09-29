Real-Time Anomaly Detection in CCTV Footage

🚨 An intelligent surveillance system that uses deep learning to detect suspicious and abnormal activities (e.g., fighting, falling, loitering, robbery) in CCTV footage.
This project integrates I3D + YOLOv8 models for spatiotemporal anomaly detection, with a Flask-based dashboard for real-time monitoring, analytics, and alerts.

✨ Features

🎥 Real-Time CCTV Monitoring

🔍 Anomaly Detection (falling, loitering, fighting, robbery, etc.)

📊 Interactive Dashboard with live camera feed, analytics, and anomaly reports

📂 Event Gallery – view and manage detected anomalies with snapshots

📈 Analytics & Reports – pie charts, statistics, downloadable reports (PDF)

📬 Email Alerts (SMTP) – automatic email notifications when anomalies are detected

🔔 Audio Alerts – sound notification on anomaly detection

⚡ Upload & Test Mode – detect anomalies from uploaded images/videos

🎨 Modern UI – Tailwind CSS, animations, and responsive design

📂 Project Structure
├── app.py                  # Flask main application
├── models/                 # Model definitions (I3D, YOLOv8)
│   ├── i3d.py
│   └── yolo_utils.py
├── static/                 # CSS, JS, images
│   ├── css/
│   └── js/
├── templates/              # HTML templates for Flask
│   ├── base.html
│   ├── home.html
│   ├── live_feed.html
│   ├── upload.html
│   ├── gallery.html
│   ├── analytics.html
│   ├── cameras.html
│   ├── settings.html
│   └── reports.html
├── saved_models/           # Pretrained models (.pth, .pt)
├── uploads/                # Uploaded files
├── detections/             # Saved anomaly snapshots
└── requirements.txt        # Python dependencies

⚙️ Installation
1. Clone Repository
git clone https://github.com/yourusername/anomaly-detection-cctv.git
cd anomaly-detection-cctv

2. Create Virtual Environment
python -m venv venv
source venv/bin/activate    # On Linux/Mac
venv\Scripts\activate       # On Windows

3. Install Dependencies
pip install -r requirements.txt

4. Download Pretrained Models

Place your trained I3D model (i3d_model.pth) and YOLOv8 model (best.pt) inside saved_models/.

▶️ Usage
Run Flask Application
python app.py


Open browser → http://127.0.0.1:5000

Modes

Live CCTV Feed – Start/Stop webcam anomaly detection

Upload – Detect anomalies in uploaded videos/images

Dashboard – View analytics, anomaly statistics, and reports

📧 Email Alerts

Configure your SMTP settings in app.py or .env file:

EMAIL_USER=your_email@gmail.com
EMAIL_PASS=your_password
ALERT_RECEIVER=receiver_email@gmail.com


Whenever an anomaly is detected with confidence above threshold, an email alert will be sent automatically.

📊 Sample Output

✅ Dashboard with real-time anomaly pie chart

✅ Detected anomaly snapshots in event gallery

✅ Email + audio alert triggered on abnormal activity

🚀 Future Enhancements

Support for multiple CCTV streams

Integration with cloud storage (AWS/GCP/Azure)

Advanced behavioral anomaly detection with ConvLSTM

Mobile app support for anomaly alerts

🤝 Contributing

Pull requests are welcome!
If you’d like to improve detection accuracy, UI design, or add features, please open an issue first to discuss changes.

📜 License

This project is licensed under the MIT License – free to use and modify.

🔥 Real-Time Anomaly Detection in CCTV Footage helps enhance public safety and monitoring efficiency using cutting-edge AI!

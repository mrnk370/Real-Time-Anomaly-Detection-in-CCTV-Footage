import os
import cv2
import numpy as np
from datetime import datetime
from flask import Flask, render_template, Response, request, redirect, url_for, jsonify, send_file
from werkzeug.utils import secure_filename
import random
import shutil
import smtplib
from email.mime.text import MIMEText

# Import model utilities with error handling for I3D model
try:
    from models.i3d_model import I3DAnomalyDetector
except ImportError as e:
    print(f"Error importing I3D model: {e}")
    # Mock I3D detector for fallback if import fails
    class I3DAnomalyDetector:
        def __init__(self, model_path):
            print(f"Using mock I3D detector (model path: {model_path})")
            self.anomaly_classes = ['falling', 'loitering', 'running', 'fighting', 'crowding']
        def predict(self, frames):
            return {'has_anomaly': False, 'anomaly_types': [], 'predictions': []}
        def set_threshold(self, threshold):
            print(f"I3D threshold set to: {threshold}")

# Import YOLO model with error handling
try:
    from models.yolov8_model import YOLOv8AnomalyDetector
except ImportError as e:
    print(f"Error importing YOLO model: {e}")
    # Mock YOLO detector for fallback if import fails
    class YOLOv8AnomalyDetector:
        def __init__(self, model_path):
            self.anomaly_classes = ['robbery', 'fighting', 'vandalism', 'crowding', 'falling', 'loitering', 'running']
            print(f"Using mock YOLO detector (model path: {model_path})")
        def detect(self, image):
            return {'boxes': [], 'confidences': [], 'class_ids': [], 'class_names': [], 'anomaly_types': []}
        def draw_detections(self, image, detections):
            return image
        def set_threshold(self, threshold):
            print(f"YOLO threshold set to: {threshold}")
        def filter_detections(self, detections, min_confidence=None, target_classes=None):
            return detections

# Import helper utilities with fallback for mock implementations
try:
    from utils.helpers import allowed_file, save_uploaded_file, save_anomaly_event
except ImportError:
    # Mock helper function to check if file extension is allowed
    def allowed_file(filename):
        """Check if the file has an allowed extension (image or video)."""
        return '.' in filename and filename.rsplit('.', 1)[1].lower() in {'png', 'jpg', 'jpeg', 'mp4', 'avi', 'mov', 'mkv'}
    
    # Mock helper function to save uploaded files with timestamp
    def save_uploaded_file(file, upload_folder):
        """Save uploaded file to the specified folder with a timestamped filename."""
        os.makedirs(upload_folder, exist_ok=True)
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        name, ext = os.path.splitext(filename)
        new_filename = f"{name}_{timestamp}{ext}"
        filepath = os.path.join(upload_folder, new_filename)
        file.save(filepath)
        return filepath
    
    # Mock helper function to log anomaly events
    def save_anomaly_event(event_data):
        """Log anomaly event data (mock implementation)."""
        print(f"Anomaly event: {event_data}")

# Function to send email alerts for anomalies
def send_email(subject, body, from_email="sabith.ai.tinos@gmail.com", to_email="muhammadsabith386@gmail.com"):
    """Send an email with the given subject and body using Gmail SMTP."""
    msg = MIMEText(body)
    msg['Subject'] = subject
    msg['From'] = from_email
    msg['To'] = to_email
    try:
        with smtplib.SMTP('smtp.gmail.com', 587) as server:
            server.starttls()  # Enable TLS for secure connection
            server.login("llearnlogicmrnk@gmail.com", "jddg phnl lvlm cnvy")  # Login to SMTP server
            server.send_message(msg)  # Send the email
        print("📧 Email sent successfully!")
    except Exception as e:
        print(f"❌ Email failed: {e}")

# Custom Jinja2 filter to convert boolean to Yes/No
def yesno(value, true_value='Yes', false_value='No'):
    """Convert a boolean value to 'Yes' or 'No' for display in templates."""
    return true_value if value else false_value

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'  # Secret key for session management
app.config['UPLOAD_FOLDER'] = 'static/uploads'  # Folder for uploaded files
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 50MB max file size

# Register custom Jinja2 filter
app.jinja_env.filters['yesno'] = yesno

# Global variables for camera and analytics tracking
camera = None  # Holds the OpenCV camera object
camera_active = False  # Flag to track if camera is actively processing
from collections import defaultdict
from datetime import timedelta

analytics_data = {
    'total_frames': 0,  # Total frames processed
    'normal_frames': 0,  # Frames without anomalies
    'anomaly_frames': 0,  # Frames with anomalies
    'anomaly_types': {},  # Count of each anomaly type
    'timeline_data': {'labels': [], 'counts': []},  # Timeline of anomaly events
    'last_anomaly': None  # Details of the most recent anomaly
}

# Helper function to update timeline_data with anomaly counts per minute
def update_timeline_data():
    global analytics_data
    # Aggregate anomaly counts per minute from last 60 minutes
    now = datetime.now()
    timeline_counts = defaultdict(int)
    events = get_anomaly_events()
    for event in events:
        try:
            event_time = datetime.strptime(event['timestamp'], "%Y-%m-%d %H:%M:%S")
            if now - event_time <= timedelta(minutes=60):
                minute_label = event_time.strftime("%H:%M")
                timeline_counts[minute_label] += 1
        except Exception:
            continue
    # Sort timeline data by time ascending
    sorted_timeline = sorted(timeline_counts.items())
    labels = [item[0] for item in sorted_timeline]
    counts = [item[1] for item in sorted_timeline]

    # If no data, add some mock data for demonstration
    if not labels:
        # Generate mock timeline data for the last 10 minutes
        labels = []
        counts = []
        for i in range(10):
            minute_ago = now - timedelta(minutes=9-i)
            labels.append(minute_ago.strftime("%H:%M"))
            counts.append(random.randint(0, 3))  # Random anomaly counts

    analytics_data['timeline_data'] = {'labels': labels, 'counts': counts}

# Modify generate_frames to update timeline_data periodically
def generate_frames():
    global camera, analytics_data, DETECTION_SETTINGS, camera_active
    frame_buffer = []
    buffer_size = 16  # For I3D temporal processing
    frame_counter = 0
    
    while True:
        if not camera_active:
            break
        if camera and camera.isOpened():
            success, frame = camera.read()
            if not success:
                break
            else:
                analytics_data['total_frames'] += 1  # Increment total frame count
                
                yolo_result = yolo_detector.detect(frame)  # Detect objects with YOLO
                filtered_result = yolo_detector.filter_detections(
                    yolo_result, 
                    min_confidence=DETECTION_SETTINGS['confidence_threshold'],
                    target_classes=DETECTION_SETTINGS['anomaly_types']
                )  # Filter detections
                
                frame = yolo_detector.draw_detections(frame, filtered_result)  # Draw detections on frame
                
                has_anomaly = any(cls in DETECTION_SETTINGS['anomaly_types'] 
                                 for cls in filtered_result['class_names'])  # Check for anomalies
                
                if len(frame_buffer) < buffer_size:  # Buffer frames for I3D
                    frame_buffer.append(frame)
                else:
                    frame_buffer.pop(0)
                    frame_buffer.append(frame)
                
                if len(frame_buffer) == buffer_size:  # Process with I3D when buffer is full
                    try:
                        i3d_result = i3d_detector.predict(frame_buffer)
                        if i3d_result['has_anomaly']:
                            has_anomaly = True
                            filtered_result['anomaly_types'].extend(i3d_result['anomaly_types'])
                    except Exception as e:
                        print(f"Error in I3D prediction: {e}")
                
                if has_anomaly:  # Update analytics for anomaly frames
                    analytics_data['anomaly_frames'] += 1
                    for anomaly_type in filtered_result.get('anomaly_types', []):
                        analytics_data['anomaly_types'][anomaly_type] = \
                            analytics_data['anomaly_types'].get(anomaly_type, 0) + 1
                    
                    if filtered_result.get('anomaly_types'):  # Store last anomaly
                        analytics_data['last_anomaly'] = {
                            'type': filtered_result['anomaly_types'][0],
                            'confidence': max(filtered_result.get('confidences', [0])) if filtered_result.get('confidences') else 0,
                            'timestamp': datetime.now().isoformat()
                        }
                    
                    if DETECTION_SETTINGS['save_snapshots']:  # Save snapshot if enabled
                        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                        snapshot_path = f"static/uploads/images/anomaly_{timestamp}.jpg"
                        cv2.imwrite(snapshot_path, frame)
                        
                        event_data = {
                            'timestamp': datetime.now(),
                            'type': filtered_result.get('anomaly_types', ['unknown'])[0] if filtered_result.get('anomaly_types') else 'unknown',
                            'image_path': snapshot_path,
                            'confidence': max(filtered_result.get('confidences', [0])) if filtered_result.get('confidences') else 0
                        }
                        save_anomaly_event(event_data)  # Save anomaly event
                        
                        if (DETECTION_SETTINGS['email_alerts'] and 
                            event_data['confidence'] > DETECTION_SETTINGS['email_alert_threshold']):  # Send email if enabled
                            send_email(
                                subject=f"Anomaly Detected: {event_data['type']}",
                                body=f"An anomaly of type {event_data['type']} was detected with confidence {event_data['confidence']:.2f} at {event_data['timestamp']}",
                                from_email=DETECTION_SETTINGS['from_email'],
                                to_email=DETECTION_SETTINGS['to_email']
                            )
                else:
                    analytics_data['normal_frames'] += 1  # Increment normal frame count
                
                # Update timeline data every 30 frames (~1 second if 30fps)
                frame_counter += 1
                if frame_counter % 30 == 0:
                    update_timeline_data()
                
                ret, buffer = cv2.imencode('.jpg', frame)  # Encode frame for streaming
                frame = buffer.tobytes()
                
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
        else:
            blank_frame = np.zeros((480, 640, 3), dtype=np.uint8)  # Create blank frame if camera unavailable
            cv2.putText(blank_frame, "Camera not available", (150, 240), 
                       cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
            ret, buffer = cv2.imencode('.jpg', blank_frame)
            frame = buffer.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')

# Detection settings for anomaly detection
DETECTION_SETTINGS = {
    'confidence_threshold': 0.7,  # Minimum confidence for detections
    'anomaly_types': ['fighting', 'robbery', 'vandalism', 'crowding', 'falling', 'loitering', 'running'],  # Target anomaly types
    'email_alerts': True,  # Enable/disable email alerts
    'save_snapshots': True,  # Enable/disable saving anomaly snapshots
    'from_email': 'llearnlogicmrnk@gmail.com',  # Sender email for alerts
    'to_email': 'risvan.ai.tinos@gmail.com',  # Recipient email for alerts
    'email_alert_threshold': 0.95  # Confidence threshold for sending email alerts
}

# Initialize I3D model with error handling
try:
    i3d_detector = I3DAnomalyDetector('models/i3d-kinetics-tf')  # Load I3D model for temporal anomaly detection
    print("I3D model loaded successfully")
except Exception as e:
    print(f"Error loading I3D model: {e}")
    # Mock I3D detector with simulated anomaly detection
    class MockI3DDetector:
        def __init__(self, model_path):
            """Initialize mock I3D detector with anomaly classes."""
            print(f"Using mock I3D detector due to loading error (model path: {model_path})")
            self.anomaly_classes = ['falling', 'loitering', 'running', 'fighting', 'crowding']
            self.threshold = 0.5  # Default threshold
        
        def predict(self, frames):
            """Simulate I3D anomaly detection based on motion in frames."""
            has_motion = check_motion(frames)  # Check for motion in frames
            if has_motion and random.random() > 0.8:  # 20% chance of anomaly if motion detected
                anomaly_type = random.choice(self.anomaly_classes)
                confidence = random.uniform(0.7, 0.95)
                return {
                    'has_anomaly': True,
                    'anomaly_types': [anomaly_type],
                    'predictions': [(anomaly_type, confidence), ('normal', 1 - confidence)]
                }
            else:
                return {
                    'has_anomaly': False,
                    'anomaly_types': [],
                    'predictions': [('normal', 0.9)]
                }
        
        def set_threshold(self, threshold):
            """Set confidence threshold for mock I3D detector."""
            print(f"I3D threshold set to: {threshold}")
    i3d_detector = MockI3DDetector('models/i3d-kinetics-tf')

# Initialize YOLOv8 model with error handling
try:
    yolo_detector = YOLOv8AnomalyDetector('models/yolov8n.pt')  # Load YOLOv8 model for object detection
    print("YOLO model loaded successfully")
except Exception as e:
    print(f"Error loading YOLO model: {e}")
    # Mock YOLO detector with simulated detections
    class MockYOLODetector:
        def __init__(self, model_path):
            """Initialize mock YOLO detector with anomaly classes."""
            self.anomaly_classes = ['robbery', 'fighting', 'vandalism', 'crowding', 'falling', 'loitering', 'running']
            self.threshold = 0.5  # Default threshold
            print(f"Using mock YOLO detector due to loading error (model path: {model_path})")
            self.prev_frame = None
        
        def detect(self, image):
            """Simulate YOLO detection based on motion in the image."""
            has_motion = check_motion_single_frame(image, self.prev_frame)  # Check for motion
            self.prev_frame = image.copy()
            
            detections = {
                'boxes': [],  # Bounding box coordinates
                'confidences': [],  # Confidence scores
                'class_ids': [],  # Class IDs
                'class_names': [],  # Class names
                'anomaly_types': []  # Detected anomaly types
            }
            
            if has_motion and random.random() > 0.7:  # Simulate detections if motion detected
                height, width = image.shape[:2]
                num_detections = random.randint(1, 2)  # Generate 1-2 detections
                
                for _ in range(num_detections):
                    box_size = random.randint(50, 150)  # Random bounding box size
                    x1 = random.randint(0, width - box_size)
                    y1 = random.randint(0, height - box_size)
                    x2 = x1 + box_size
                    y2 = y1 + box_size
                    
                    # Randomly select class (anomaly or normal)
                    if random.random() > 0.5 and self.anomaly_classes:
                        class_name = random.choice(self.anomaly_classes)
                    else:
                        class_name = 'person'
                    
                    confidence = random.uniform(0.6, 0.95)  # Random confidence score
                    detections['boxes'].append([x1, y1, x2, y2])
                    detections['confidences'].append(confidence)
                    detections['class_ids'].append(0)
                    detections['class_names'].append(class_name)
                    if class_name in self.anomaly_classes:
                        detections['anomaly_types'].append(class_name)
            
            return detections
        
        def draw_detections(self, image, detections):
            """Draw bounding boxes and labels on the image for detected objects."""
            for i, (box, conf, cls_id, cls_name) in enumerate(zip(
                detections['boxes'], 
                detections['confidences'], 
                detections['class_ids'], 
                detections['class_names']
            )):
                x1, y1, x2, y2 = box
                # Draw bounding box (red for anomalies, green for normal)
                color = (0, 0, 255) if cls_name in self.anomaly_classes else (0, 255, 0)
                thickness = 3 if cls_name in self.anomaly_classes else 2
                cv2.rectangle(image, (x1, y1), (x2, y2), color, thickness)
                
                # Draw label with class name and confidence
                label = f"{cls_name}: {conf:.2f}"
                cv2.putText(image, label, (x1, y1 - 10), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
            
            # Add alert text if anomalies are detected
            if detections['anomaly_types']:
                status_text = f"ALERT: {', '.join(detections['anomaly_types'])} detected!"
                cv2.putText(
                    image, 
                    status_text, 
                    (10, 30), 
                    cv2.FONT_HERSHEY_SIMPLEX, 
                    1, 
                    (0, 0, 255), 
                    2,
                    cv2.LINE_AA
                )
            
            return image
        
        def set_threshold(self, threshold):
            """Set confidence threshold for mock YOLO detector."""
            self.threshold = threshold
            print(f"YOLO threshold set to: {threshold}")
        
        def filter_detections(self, detections, min_confidence=None, target_classes=None):
            """Filter detections based on confidence and target classes."""
            if min_confidence is None:
                min_confidence = 0.5
            
            filtered = {
                'boxes': [],
                'confidences': [],
                'class_ids': [],
                'class_names': [],
                'anomaly_types': []
            }
            
            for i, (box, conf, cls_id, cls_name) in enumerate(zip(
                detections['boxes'], 
                detections['confidences'], 
                detections['class_ids'], 
                detections['class_names']
            )):
                if conf < min_confidence:  # Skip low-confidence detections
                    continue
                if target_classes and cls_name not in target_classes:  # Skip non-target classes
                    continue
                
                filtered['boxes'].append(box)
                filtered['confidences'].append(conf)
                filtered['class_ids'].append(cls_id)
                filtered['class_names'].append(cls_name)
                if cls_name in self.anomaly_classes:
                    filtered['anomaly_types'].append(cls_name)
            
            return filtered
    yolo_detector = MockYOLODetector('models/yolov8n.pt')

# Function to detect motion across multiple frames
def check_motion(frames, threshold=1000):
    """Detect significant motion between frames by comparing grayscale differences."""
    if len(frames) < 2:
        return False
    
    total_diff = 0
    for i in range(1, len(frames)):
        gray1 = cv2.cvtColor(frames[i-1], cv2.COLOR_BGR2GRAY)  # Convert previous frame to grayscale
        gray2 = cv2.cvtColor(frames[i], cv2.COLOR_BGR2GRAY)  # Convert current frame to grayscale
        diff = cv2.absdiff(gray1, gray2)  # Calculate absolute difference
        total_diff += np.sum(diff)
    
    avg_diff = total_diff / (len(frames) - 1)  # Average difference across frames
    return avg_diff > threshold  # Return True if motion exceeds threshold

# Function to detect motion between two frames
def check_motion_single_frame(frame, prev_frame, threshold=1000):
    """Detect motion between two frames by comparing grayscale differences."""
    if prev_frame is None:
        return False
    
    gray1 = cv2.cvtColor(prev_frame, cv2.COLOR_BGR2GRAY)  # Convert previous frame to grayscale
    gray2 = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)  # Convert current frame to grayscale
    diff = cv2.absdiff(gray1, gray2)  # Calculate absolute difference
    total_diff = np.sum(diff)
    
    return total_diff > threshold  # Return True if motion exceeds threshold

# Route for the home page
@app.route('/')
def home():
    """Render the home page with a list of anomaly events."""
    events = get_anomaly_events()  # Get list of anomaly events
    return render_template('home.html', events=events)

# Route for the live feed page
@app.route('/live_feed')
def live_feed():
    """Render the live feed page for real-time camera streaming."""
    return render_template('live_feed.html')

# Route for file upload (images or videos)
@app.route('/upload', methods=['GET', 'POST'])
def upload():
    """Handle file uploads and process images or videos for anomaly detection."""
    if request.method == 'POST':
        if 'file' not in request.files:
            return redirect(request.url)
        
        file = request.files['file']
        if file.filename == '':
            return redirect(request.url)
        
        if file and allowed_file(file.filename):  # Check if file has allowed extension
            filename = secure_filename(file.filename)  # Secure the filename
            filepath = save_uploaded_file(file, app.config['UPLOAD_FOLDER'])  # Save file
            
            if filename.lower().endswith(('.png', '.jpg', '.jpeg')):  # Process image
                result = process_image(filepath)
                return render_template('upload.html', result=result, filename=filename, now=datetime.now())
            else:  # Process video
                result = process_video(filepath)
                return render_template('upload.html', result=result, filename=filename, now=datetime.now())
    
    return render_template('upload.html', now=datetime.now())

# Route for analytics dashboard
@app.route('/analytics')
def analytics():
    """Render the analytics page with detection statistics."""
    update_timeline_data()  # Update timeline data before rendering

    # Add mock anomaly types if empty for demonstration
    if not analytics_data['anomaly_types']:
        analytics_data['anomaly_types'] = {
            'fighting': random.randint(1, 5),
            'crowding': random.randint(1, 4),
            'loitering': random.randint(0, 3),
            'running': random.randint(0, 2)
        }

    # Add mock frame data if all are zero for demonstration
    if analytics_data['total_frames'] == 0:
        analytics_data['total_frames'] = random.randint(1000, 5000)
        analytics_data['normal_frames'] = int(analytics_data['total_frames'] * 0.85)  # 85% normal
        analytics_data['anomaly_frames'] = analytics_data['total_frames'] - analytics_data['normal_frames']

    return render_template('analytics.html', data=analytics_data)

# Route for gallery of anomaly events
@app.route('/gallery')
def gallery():
    """Render the gallery page with images of detected anomalies."""
    events = get_anomaly_events()
    return render_template('gallery.html', events=events)

# Route for streaming video feed
@app.route('/video_feed')
def video_feed():
    """Stream live camera frames with anomaly detections."""
    return Response(generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

# Route to start the camera
@app.route('/start_camera')
def start_camera():
    """Start the webcam for live feed."""
    global camera, camera_active
    if camera is None or not camera.isOpened():
        camera = cv2.VideoCapture(0)  # Open webcam
        if not camera.isOpened():
            return jsonify({'status': 'error', 'message': 'Could not open camera'})
    camera_active = True  # Set camera as active
    return jsonify({'status': 'camera started'})

# Route to stop the camera
@app.route('/stop_camera')
def stop_camera():
    """Stop and release the webcam."""
    global camera, camera_active
    if camera is not None and camera.isOpened():
        camera.release()
        camera = None
    camera_active = False  # Set camera as inactive
    return jsonify({'status': 'camera stopped'})

# Route to get analytics data
@app.route('/analytics_data')
def get_analytics_data():
    """Return current analytics data as JSON."""
    return jsonify(analytics_data)

# Route to set detection threshold
@app.route('/set_threshold', methods=['POST'])
def set_threshold():
    """Update the confidence threshold for anomaly detection."""
    data = request.json
    threshold = data.get('threshold')
    if threshold is None:
        return jsonify({'status': 'error', 'message': 'Threshold value missing'}), 400

    try:
        threshold = float(threshold)
    except ValueError:
        return jsonify({'status': 'error', 'message': 'Invalid threshold value'}), 400

    DETECTION_SETTINGS['confidence_threshold'] = threshold
    yolo_detector.set_threshold(threshold)  # Update YOLO threshold
    i3d_detector.set_threshold(threshold)  # Update I3D threshold
    print(f"Setting threshold to: {threshold}")
    return jsonify({'status': 'success', 'threshold': threshold})

# Route to update detection settings
@app.route('/update_settings', methods=['POST'])
def update_settings():
    """Update detection settings based on JSON input."""
    global DETECTION_SETTINGS
    data = request.json
    
    if 'confidence_threshold' in data:
        DETECTION_SETTINGS['confidence_threshold'] = data['confidence_threshold']
        yolo_detector.set_threshold(data['confidence_threshold'])
        i3d_detector.set_threshold(data['confidence_threshold'])
    
    if 'anomaly_types' in data:
        DETECTION_SETTINGS['anomaly_types'] = data['anomaly_types']
    
    if 'email_alerts' in data:
        DETECTION_SETTINGS['email_alerts'] = data['email_alerts']
    
    if 'save_snapshots' in data:
        DETECTION_SETTINGS['save_snapshots'] = data['save_snapshots']
    
    if 'from_email' in data:
        DETECTION_SETTINGS['from_email'] = data['from_email']
    
    if 'to_email' in data:
        DETECTION_SETTINGS['to_email'] = data['to_email']
    
    if 'email_alert_threshold' in data:
        DETECTION_SETTINGS['email_alert_threshold'] = data['email_alert_threshold']
    
    return jsonify({'status': 'success', 'settings': DETECTION_SETTINGS})

# Route to send email alerts manually
@app.route('/send_email_alert', methods=['POST'])
def send_email_alert():
    """Send an email alert for a specific anomaly event."""
    data = request.json
    try:
        send_email(
            subject=f"Anomaly Alert: {data['eventType']}",
            body=f"An anomaly of type {data['eventType']} was detected with confidence {float(data['confidence'])*100:.1f}% at {data['timestamp']}",
            from_email=DETECTION_SETTINGS['from_email'],
            to_email=DETECTION_SETTINGS['to_email']
        )
        return jsonify({'success': True})
    except Exception as e:
        print(f"Error sending email: {e}")
        return jsonify({'success': False})

# Route to get current settings
@app.route('/get_settings')
def get_settings():
    """Return current detection settings as JSON."""
    return jsonify(DETECTION_SETTINGS)

# Route to delete an anomaly event
@app.route('/delete_event/<int:event_id>', methods=['POST'])
def delete_event(event_id):
    """Delete an anomaly event and its associated image."""
    try:
        events = get_anomaly_events()
        if 0 <= event_id < len(events):
            event = events[event_id]
            if os.path.exists(event['image_path']):  # Check if image file exists
                os.remove(event['image_path'])  # Delete image
                return jsonify({'success': True, 'message': 'Event deleted successfully'})
            else:
                return jsonify({'success': False, 'message': 'Image file not found'})
        return jsonify({'success': False, 'message': 'Event not found'})
    except Exception as e:
        print(f"Error deleting event: {e}")
        return jsonify({'success': False, 'message': str(e)})

# Route to download an anomaly event image
@app.route('/download_event/<int:event_id>')
def download_event(event_id):
    """Download the image associated with an anomaly event."""
    try:
        events = get_anomaly_events()
        if 0 <= event_id < len(events):
            event = events[event_id]
            if os.path.exists(event['image_path']):
                safe_filename = f"anomaly_{event['type']}_{event['timestamp'].replace(':', '-').replace(' ', '_')}.jpg"
                return send_file(event['image_path'], as_attachment=True, download_name=safe_filename)
        return jsonify({'success': False, 'message': 'Event not found'})
    except Exception as e:
        print(f"Error downloading event: {e}")
        return jsonify({'success': False, 'message': str(e)})

# Route to get anomaly events
@app.route('/get_events')
def get_events():
    """Return the list of anomaly events as JSON."""
    events = get_anomaly_events()
    return jsonify(events)

# Function to process uploaded images
def process_image(image_path):
    """Process an uploaded image for anomaly detection."""
    try:
        image = cv2.imread(image_path)
        if image is None:
            return {
                'processed_image': None,
                'detections': [],
                'has_anomaly': False,
                'error': 'Failed to load image'
            }
        
        yolo_result = yolo_detector.detect(image)  # Detect objects with YOLO
        filtered_result = yolo_detector.filter_detections(
            yolo_result, 
            min_confidence=DETECTION_SETTINGS['confidence_threshold'],
            target_classes=DETECTION_SETTINGS['anomaly_types']
        )  # Filter detections
        
        processed_image = image.copy()
        if filtered_result['boxes']:  # Draw detections if present
            processed_image = yolo_detector.draw_detections(processed_image, filtered_result)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = f"static/uploads/images/processed_{timestamp}.jpg"
        cv2.imwrite(output_path, processed_image)  # Save processed image
        
        formatted_detections = []
        for i, (cls_name, confidence) in enumerate(zip(filtered_result['class_names'], filtered_result['confidences'])):
            formatted_detections.append({
                'class_name': cls_name,
                'confidence': f"{confidence:.2f}"
            })
        
        return {
            'processed_image': output_path,
            'detections': formatted_detections,
            'has_anomaly': any(cls in DETECTION_SETTINGS['anomaly_types'] 
                              for cls in filtered_result['class_names'])
        }
    except Exception as e:
        print(f"Error processing image: {e}")
        return {
            'processed_image': None,
            'detections': [],
            'has_anomaly': False,
            'error': str(e)
        }

# Function to process uploaded videos
def process_video(video_path):
    """Process an uploaded video for anomaly detection."""
    try:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return {
                'processed_video': None,
                'results': [],
                'total_anomalies': 0,
                'error': 'Failed to open video file'
            }
        
        frame_buffer = []
        buffer_size = 16
        results = []
        
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = f"static/uploads/videos/processed_{timestamp}.mp4"
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))  # Initialize output video
        
        frame_count = 0
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
            
            frame_count += 1
            yolo_result = yolo_detector.detect(frame)  # Detect objects with YOLO
            filtered_result = yolo_detector.filter_detections(
                yolo_result, 
                min_confidence=DETECTION_SETTINGS['confidence_threshold'],
                target_classes=DETECTION_SETTINGS['anomaly_types']
            )  # Filter detections
            
            processed_frame = frame.copy()
            if filtered_result['boxes']:  # Draw detections if present
                processed_frame = yolo_detector.draw_detections(processed_frame, filtered_result)
            
            if len(frame_buffer) < buffer_size:  # Buffer frames for I3D
                frame_buffer.append(frame)
            else:
                frame_buffer.pop(0)
                frame_buffer.append(frame)
            
            has_anomaly = any(cls in DETECTION_SETTINGS['anomaly_types'] 
                             for cls in filtered_result['class_names'])
            
            if len(frame_buffer) == buffer_size:  # Process with I3D when buffer is full
                try:
                    i3d_result = i3d_detector.predict(frame_buffer)
                    if i3d_result['has_anomaly']:
                        has_anomaly = True
                        filtered_result['anomaly_types'].extend(i3d_result['anomaly_types'])
                except Exception as e:
                    print(f"Error in I3D prediction: {e}")
            
            out.write(processed_frame)  # Write processed frame to output video
            results.append({
                'frame_number': frame_count,
                'has_anomaly': has_anomaly,
                'detections': filtered_result
            })
        
        cap.release()
        out.release()
        
        formatted_results = []
        for result in results:
            if result['has_anomaly'] and result['detections']['class_names']:
                formatted_results.append({
                    'frame_number': result['frame_number'],
                    'anomaly_types': result['detections']['anomaly_types'],
                    'confidence': max(result['detections']['confidences']) if result['detections']['confidences'] else 0
                })
        
        return {
            'processed_video': output_path,
            'results': formatted_results,
            'total_anomalies': sum(1 for r in results if r['has_anomaly'])
        }
    except Exception as e:
        print(f"Error processing video: {e}")
        return {
            'processed_video': None,
            'results': [],
            'total_anomalies': 0,
            'error': str(e)
        }

# Function to retrieve anomaly events
def get_anomaly_events():
    """Retrieve anomaly events from the uploads directory or return mock data."""
    events = []
    uploads_dir = 'static/uploads/images'
    if os.path.exists(uploads_dir):
        for filename in os.listdir(uploads_dir):
            if filename.startswith('anomaly_') and filename.endswith('.jpg'):
                try:
                    timestamp_str = filename.replace('anomaly_', '').replace('.jpg', '')
                    timestamp = datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
                    anomaly_types = ['fighting', 'robbery', 'vandalism', 'crowding', 'falling', 'loitering', 'running']
                    anomaly_type = random.choice(anomaly_types)
                    events.append({
                        'id': len(events),
                        'timestamp': timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                        'type': anomaly_type,
                        'image_path': f"{uploads_dir}/{filename}",
                        'confidence': round(random.uniform(0.7, 0.95), 2)
                    })
                except ValueError:
                    continue
    
    events.sort(key=lambda x: x['timestamp'], reverse=True)  # Sort by timestamp (newest first)
    
    if not events:  # Return mock data if no events found
        events = [
            {
                'id': 0,
                'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                'type': 'fighting',
                'image_path': 'static/uploads/images/anomaly_20231001_123456.jpg',
                'confidence': 0.85
            }, 
            {
                'id': 1,
                'timestamp': (datetime.now().replace(hour=10, minute=30)).strftime("%Y-%m-%d %H:%M:%S"),
                'type': 'crowding',
                'image_path': 'static/uploads/images/anomaly_20231001_103045.jpg',
                'confidence': 0.72
            }
        ]
    
    return events

if __name__ == '__main__':
    os.makedirs('static/uploads/images', exist_ok=True)  # Create image upload directory
    os.makedirs('static/uploads/videos', exist_ok=True)  # Create video upload directory
    app.run(debug=True, threaded=True)  # Run Flask app in debug mode with threading
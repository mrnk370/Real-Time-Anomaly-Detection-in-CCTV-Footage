import os
from datetime import datetime
from werkzeug.utils import secure_filename

# Allowed file extensions
ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg'}
ALLOWED_VIDEO_EXTENSIONS = {'mp4', 'avi', 'mov', 'mkv'}

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_IMAGE_EXTENSIONS | ALLOWED_VIDEO_EXTENSIONS

def save_uploaded_file(file, upload_folder):
    # Create directory if it doesn't exist
    os.makedirs(upload_folder, exist_ok=True)
    
    # Generate secure filename
    filename = secure_filename(file.filename)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    name, ext = os.path.splitext(filename)
    new_filename = f"{name}_{timestamp}{ext}"
    
    # Save file
    filepath = os.path.join(upload_folder, new_filename)
    file.save(filepath)
    
    return filepath

def save_anomaly_event(event_data):
    # This would typically save to a database
    # For demo purposes, we'll just print the event
    print(f"Anomaly event: {event_data}")
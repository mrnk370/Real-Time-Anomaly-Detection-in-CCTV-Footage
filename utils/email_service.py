import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
import os

class EmailService:
    def __init__(self, smtp_server, smtp_port, sender_email, sender_password):
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
        self.sender_email = sender_email
        self.sender_password = sender_password
    
    def send_alert(self, from_email, to_email, subject, message, image_path=None):
        try:
            # Create message
            msg = MIMEMultipart()
            msg['From'] = from_email
            msg['To'] = to_email
            msg['Subject'] = subject
            
            # Add HTML content
            html_content = f"""
            <html>
            <body>
                <h2>Anomaly Detection Alert</h2>
                <p>{message}</p>
                <p><strong>From:</strong> {from_email}</p>
                <p><strong>To:</strong> {to_email}</p>
            """
            
            if image_path and os.path.exists(image_path):
                html_content += f'<p><img src="cid:anomaly_image" alt="Anomaly Detection" style="max-width: 100%;"></p>'
            
            html_content += """
            </body>
            </html>
            """
            
            msg.attach(MIMEText(html_content, 'html'))
            
            # Add image if provided
            if image_path and os.path.exists(image_path):
                with open(image_path, 'rb') as f:
                    img_data = f.read()
                image = MIMEImage(img_data, name=os.path.basename(image_path))
                image.add_header('Content-ID', '<anomaly_image>')
                msg.attach(image)
            
            # Send email
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.sender_email, self.sender_password)
                server.send_message(msg)
            
            print(f"Email alert sent from {from_email} to {to_email}")
            return True
        except Exception as e:
            print(f"Error sending email: {e}")
            return False
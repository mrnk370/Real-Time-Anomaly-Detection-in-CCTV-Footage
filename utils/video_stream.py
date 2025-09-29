import cv2
import collections

class VideoStreamHandler:
    def __init__(self, camera_index):
        self.cap = cv2.VideoCapture(camera_index)
        self.frame_buffer = collections.deque(maxlen=16)

    def get_frame_sequence(self):
        ret, frame = self.cap.read()
        if not ret:
            return None, None

        frame_resized = cv2.resize(frame, (224, 224))
        self.frame_buffer.append(frame_resized)

        if len(self.frame_buffer) < 16:
            return None, None

        frame_seq = list(self.frame_buffer)
        return frame_seq, frame

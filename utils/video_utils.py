import cv2

class VideoStreamHandler:
    def __init__(self, src=0):
        self.stream = cv2.VideoCapture(src)
        self.ret, self.frame = self.stream.read()

    def read(self):
        self.ret, self.frame = self.stream.read()
        return self.frame

    def release(self):
        self.stream.release()

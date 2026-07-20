import cv2
import numpy as np

print("OpenCV version:", cv2.__version__)
try:
    hog = cv2.HOGDescriptor()
    hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
    print("HOG initialized successfully!")
    
    # Create a dummy image
    img = np.zeros((480, 640, 3), dtype=np.uint8)
    boxes, weights = hog.detectMultiScale(img, winStride=(8, 8), padding=(8, 8), scale=1.05)
    print("HOG detection ran successfully, found:", len(boxes))
except Exception as e:
    print("HOG failed:", e)

import cv2
import numpy as np

try:
    subtractor = cv2.createBackgroundSubtractorMOG2()
    print("MOG2 initialized successfully!")
    img = np.zeros((480, 640, 3), dtype=np.uint8)
    mask = subtractor.apply(img)
    print("MOG2 applied successfully, mask shape:", mask.shape)
except Exception as e:
    print("MOG2 failed:", e)

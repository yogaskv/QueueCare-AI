"""
Diagnostic script to test the OpenCV fallback tracker on an uploaded video.
This will show exactly what the tracker sees: how many people are detected per frame,
what the bounding boxes look like, and whether the analytics engine computes any metrics.
"""
import cv2
import numpy as np
import os
import sys

# Add parent directory to path so we can import app modules
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ===== Step 1: Check if YOLO/PyTorch loads =====
print("=" * 60)
print("STEP 1: Checking YOLO/PyTorch availability")
print("=" * 60)
try:
    from ultralytics import YOLO
    model = YOLO('yolov8n.pt')
    print("[OK] YOLO loaded successfully!")
    HAS_YOLO = True
except Exception as e:
    print(f"[FAIL] YOLO/PyTorch failed: {e}")
    HAS_YOLO = False

# ===== Step 2: Find a video file =====
print("\n" + "=" * 60)
print("STEP 2: Finding uploaded video files")
print("=" * 60)
upload_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
videos = [f for f in os.listdir(upload_dir) if f.endswith(('.mp4', '.avi', '.mov'))]
if not videos:
    print("[FAIL] No video files found in uploads/")
    sys.exit(1)
video_path = os.path.join(upload_dir, videos[0])
print(f"[OK] Using video: {video_path}")

# ===== Step 3: Open the video and check properties =====
print("\n" + "=" * 60)
print("STEP 3: Opening video and checking properties")
print("=" * 60)
cap = cv2.VideoCapture(video_path)
if not cap.isOpened():
    print("[FAIL] Cannot open video!")
    sys.exit(1)

fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
print(f"[OK] FPS: {fps}, Resolution: {width}x{height}, Total frames: {total_frames}")

# ===== Step 4: Test OpenCV Background Subtraction =====
print("\n" + "=" * 60)
print("STEP 4: Testing OpenCV Background Subtraction tracker")
print("=" * 60)

subtractor = cv2.createBackgroundSubtractorMOG2(history=300, varThreshold=24, detectShadows=True)

# Process first 100 frames and report detections
detection_counts = []
for i in range(min(100, total_frames)):
    ret, frame = cap.read()
    if not ret:
        break

    fg_mask = subtractor.apply(frame)
    _, thresh = cv2.threshold(fg_mask, 200, 255, cv2.THRESH_BINARY)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel, iterations=2)
    thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel, iterations=1)

    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    valid = 0
    for c in contours:
        area = cv2.contourArea(c)
        if area < 1200:
            continue
        x, y, w, h = cv2.boundingRect(c)
        if w > 2.5 * h or h > 3.0 * w:
            continue
        valid += 1

    detection_counts.append(valid)

    if (i+1) % 10 == 0:
        print(f"  Frame {i+1}: {valid} detections (total contours: {len(contours)}, "
              f"foreground pixels: {np.count_nonzero(thresh)})")

avg_det = sum(detection_counts) / len(detection_counts) if detection_counts else 0
max_det = max(detection_counts) if detection_counts else 0
print(f"\n  Average detections per frame: {avg_det:.1f}")
print(f"  Max detections in a single frame: {max_det}")

if max_det == 0:
    print("\n  [WARNING] MOG2 detected ZERO people in 100 frames!")
    print("  This means your video is likely:")
    print("    a) A static camera with NO moving people (everyone already in frame from start)")
    print("    b) Very low contrast between people and background")
    print("    c) People are very small in the frame")
    print("\n  MOG2 background subtraction requires MOVEMENT to detect people.")
    print("  For a canteen top-view where people are ALREADY STANDING in queue from frame 1,")
    print("  MOG2 will fail because there's no 'background' to subtract from.")

# ===== Step 5: Test YOLO if available =====
if HAS_YOLO:
    print("\n" + "=" * 60)
    print("STEP 5: Testing YOLO detection")
    print("=" * 60)
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    
    yolo_counts = []
    for i in range(min(10, total_frames)):
        ret, frame = cap.read()
        if not ret:
            break
        results = model(frame, classes=0, verbose=False)
        count = len(results[0].boxes)
        yolo_counts.append(count)
        print(f"  Frame {i+1}: YOLO detected {count} people")
    
    avg_yolo = sum(yolo_counts) / len(yolo_counts) if yolo_counts else 0
    print(f"\n  Average YOLO detections per frame: {avg_yolo:.1f}")

cap.release()

# ===== Summary =====
print("\n" + "=" * 60)
print("DIAGNOSIS SUMMARY")
print("=" * 60)
if HAS_YOLO:
    print("[OK] YOLO is available and should be the primary detector.")
    print("     The system should be detecting people correctly via YOLO.")
else:
    print("[INFO] YOLO is NOT available (DLL error). Using OpenCV fallback.")
    if max_det == 0:
        print("[CRITICAL] OpenCV fallback (MOG2) also detects NOTHING.")
        print("")
        print("ROOT CAUSE: MOG2 background subtraction only detects MOVING objects.")
        print("In your canteen top-view video, if students are ALREADY in the queue")
        print("from frame 1 and mostly static/slow-moving, MOG2 sees them as 'background'")
        print("and detects nothing.")
        print("")
        print("SOLUTION: Replace MOG2 with a frame-by-frame person detector that")
        print("does not need motion. Options:")
        print("  1. Use OpenCV DNN with a MobileNet-SSD model (no PyTorch needed)")
        print("  2. Use OpenCV DNN with a YOLO ONNX model (no PyTorch needed)")
        print("  Both run on pure OpenCV with no DLL dependencies.")
    else:
        print(f"[OK] MOG2 detected up to {max_det} people. Tracker should work.")

print("\nDone.")

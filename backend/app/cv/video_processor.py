import cv2
import time
import asyncio
import numpy as np
from app.cv.analytics import AnalyticsEngine

# Try to import YOLO/PyTorch. If it fails due to DLL loading issues, we fallback to OpenCV.
try:
    from ultralytics import YOLO
    HAS_YOLO = True
except Exception as e:
    print(f"Warning: YOLO/PyTorch failed to load ({e}). Using OpenCV Fallback Tracker.")
    HAS_YOLO = False


class OpenCVFallbackTracker:
    def __init__(self):
        # Background subtractor for motion detection
        self.subtractor = cv2.createBackgroundSubtractorMOG2(history=300, varThreshold=24, detectShadows=True)
        # track_id -> { "bbox": [x1, y1, x2, y2], "centroid": (cx, cy), "last_seen": int }
        self.tracks = {}
        self.next_id = 1
        
    def update(self, frame, frame_idx):
        # 1. Background subtraction
        fg_mask = self.subtractor.apply(frame)
        
        # 2. Thresholding and noise removal
        _, thresh = cv2.threshold(fg_mask, 200, 255, cv2.THRESH_BINARY)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel, iterations=2)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel, iterations=1)
        
        # 3. Find contours
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        current_detections = []
        for c in contours:
            area = cv2.contourArea(c)
            if area < 1200: # Filter out small noises
                continue
                
            x, y, w, h = cv2.boundingRect(c)
            # Filter aspect ratio (pedestrians are generally taller than wide)
            if w > 2.5 * h or h > 3.0 * w:
                continue
                
            cx = int(x + w / 2)
            cy = int(y + h / 2)
            current_detections.append(([x, y, x + w, y + h], (cx, cy)))
            
        # 4. Match current detections to existing tracks using Euclidean distance
        updated_tracks = {}
        matched_detections = set()
        
        for track_id, t_info in self.tracks.items():
            best_dist = float('inf')
            best_idx = -1
            best_det = None
            
            for idx, (bbox, (cx, cy)) in enumerate(current_detections):
                if idx in matched_detections:
                    continue
                # Calculate distance betweencentroids
                dist = np.sqrt((cx - t_info["centroid"][0])**2 + (cy - t_info["centroid"][1])**2)
                # Keep matching threshold at 80 pixels
                if dist < 80 and dist < best_dist:
                    best_dist = dist
                    best_idx = idx
                    best_det = (bbox, (cx, cy))
                    
            if best_det is not None:
                updated_tracks[track_id] = {
                    "bbox": best_det[0],
                    "centroid": best_det[1],
                    "last_seen": frame_idx
                }
                matched_detections.add(best_idx)
            else:
                # Keep active for 50 frames (approx 2 seconds) even if static/unmatched
                if frame_idx - t_info["last_seen"] < 50:
                    updated_tracks[track_id] = t_info
                    
        # 5. Initialize new tracks for unmatched detections
        for idx, (bbox, (cx, cy)) in enumerate(current_detections):
            if idx not in matched_detections:
                updated_tracks[self.next_id] = {
                    "bbox": bbox,
                    "centroid": (cx, cy),
                    "last_seen": frame_idx
                }
                self.next_id += 1
                
        self.tracks = updated_tracks
        
        # Return format: [(track_id, bbox)]
        return [(tid, t_info["bbox"]) for tid, t_info in self.tracks.items()]


class VideoProcessor:
    def __init__(self, video_path):
        global HAS_YOLO
        self.video_path = video_path
        self.is_running = True
        self.analytics = AnalyticsEngine()
        
        # Default queue zone: normalized coordinates [nx1, ny1, nx2, ny2]
        self.queue_zone = [0.1, 0.15, 0.9, 0.85]
        
        # Initialize YOLO or Fallback
        self.has_yolo = HAS_YOLO
        if self.has_yolo:
            try:
                self.model = YOLO('yolov8n.pt')
            except Exception as e:
                print(f"Error loading YOLO model: {e}. Falling back to OpenCV.")
                self.has_yolo = False
                
        if not self.has_yolo:
            self.fallback_tracker = OpenCVFallbackTracker()
            
    def set_queue_zone(self, zone):
        if zone and len(zone) == 4:
            self.queue_zone = zone
            print(f"Queue zone updated to: {self.queue_zone}")
            
    def stop(self):
        self.is_running = False

    async def process_video(self):
        cap = cv2.VideoCapture(self.video_path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        frame_idx = 0
        
        while cap.isOpened() and self.is_running:
            ret, frame = cap.read()
            if not ret:
                break
                
            frame_idx += 1
            start_time = time.time()
            height, width = frame.shape[:2]
            
            tracks = []
            
            # Use YOLO tracking if available
            if self.has_yolo:
                try:
                    results = self.model.track(frame, persist=True, classes=0, verbose=False)
                    if results[0].boxes.id is not None:
                        boxes = results[0].boxes.xyxy.cpu().numpy()
                        track_ids = results[0].boxes.id.int().cpu().numpy()
                        confidences = results[0].boxes.conf.cpu().numpy()
                        
                        for box, track_id, conf in zip(boxes, track_ids, confidences):
                            tracks.append((int(track_id), box.tolist()))
                except Exception as e:
                    # If YOLO tracking fails dynamically (e.g. DLL load error on first run), switch to OpenCV fallback
                    print(f"YOLO tracking failed during execution: {e}. Switching to OpenCV Fallback.")
                    self.has_yolo = False
                    self.fallback_tracker = OpenCVFallbackTracker()
            
            # Fallback to OpenCV tracking
            if not self.has_yolo:
                tracks = self.fallback_tracker.update(frame, frame_idx)
            
            # Update analytics with current frame tracks
            self.analytics.update(tracks, frame_idx, fps, width, height, self.queue_zone)
            
            process_time = time.time() - start_time
            current_fps = 1.0 / process_time if process_time > 0 else 0
            
            # Prepare frame data payload
            data = self.analytics.get_json(confidence=0.85, fps=current_fps)
            data["frame_idx"] = frame_idx
            data["queue_zone"] = self.queue_zone
            data["dominant_dir"] = self.analytics.dominant_dir
            
            # Add statuses to tracks so the frontend can color code (green vs gray)
            data["tracks"] = [
                {
                    "id": t[0], 
                    "bbox": t[1], 
                    "status": self.analytics.track_statuses.get(t[0], "ignored")
                } 
                for t in tracks
            ]
            
            yield data
            
        cap.release()

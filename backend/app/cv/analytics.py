import numpy as np
import time

class AnalyticsEngine:
    def __init__(self):
        self.queue_length = 0
        self.waiting_time = 0
        self.queue_speed = 0
        self.queue_health = 100
        self.queue_stability = 100
        self.efficiency_score = 100
        self.abandonment_count = 0
        self.interruption_count = 0
        self.congestion = "Low"
        self.recommendation = "Queue is normal. No action required."
        
        # Track history
        self.person_history = {}      # track_id -> list of (cx, cy, t, w, h)
        self.queue_entry_times = {}   # track_id -> time entered queue zone
        self.queue_exit_times = {}    # track_id -> time exited queue zone
        
        self.direction_history = []   # list of (dx, dy) displacement vectors
        self.dominant_dir = (1.0, 0.0) # default: left to right (horizontal)
        
        self.served_count = 0
        self.served_waits = []
        self.interrupted_ids = set()  # track_id that caused an interruption
        self.abandoned_ids = set()
        
        self.track_statuses = {}      # track_id -> "queue" | "ignored"

    def update(self, tracks, frame_idx, fps, frame_width=640, frame_height=480, queue_zone=None):
        # Default zone: normalized coordinates [nx1, ny1, nx2, ny2]
        if queue_zone is None:
            queue_zone = [0.1, 0.15, 0.9, 0.85]
            
        nx1, ny1, nx2, ny2 = queue_zone
        
        # Denormalize queue zone for intersection checks
        zx1 = nx1 * frame_width
        zy1 = ny1 * frame_height
        zx2 = nx2 * frame_width
        zy2 = ny2 * frame_height
        
        current_time = frame_idx / fps if fps > 0 else 0
        current_ids = set([t[0] for t in tracks])
        
        # 1. Update track histories
        for track_id, bbox in tracks:
            x1, y1, x2, y2 = bbox
            w = x2 - x1
            h = y2 - y1
            cx = (x1 + x2) / 2
            cy = (y1 + y2) / 2
            
            if track_id not in self.person_history:
                self.person_history[track_id] = []
            self.person_history[track_id].append((cx, cy, current_time, w, h))
            
            # Learn dominant direction from movements inside the queue zone
            if zx1 <= cx <= zx2 and zy1 <= cy <= zy2:
                history = self.person_history[track_id]
                if len(history) >= 15:
                    start_cx, start_cy = history[0][0], history[0][1]
                    dx = cx - start_cx
                    dy = cy - start_cy
                    dist = np.sqrt(dx**2 + dy**2)
                    if dist > 30: # significant movement
                        self.direction_history.append((dx, dy))
                        if len(self.direction_history) > 150:
                            self.direction_history.pop(0)

        # 2. Update learned dominant direction
        if len(self.direction_history) >= 5:
            sum_dx = sum(d[0] for d in self.direction_history)
            sum_dy = sum(d[1] for d in self.direction_history)
            mag = np.sqrt(sum_dx**2 + sum_dy**2)
            if mag > 0:
                self.dominant_dir = (sum_dx / mag, sum_dy / mag)
                
        # 3. Classify tracks (Queue vs Ignored)
        self.track_statuses = {}
        active_queue_ids = []
        
        for track_id, bbox in tracks:
            x1, y1, x2, y2 = bbox
            w = x2 - x1
            h = y2 - y1
            cx = (x1 + x2) / 2
            cy = (y1 + y2) / 2
            
            # 3.1 Check if in queue zone
            in_zone = (zx1 <= cx <= zx2 and zy1 <= cy <= zy2)
            if not in_zone:
                self.track_statuses[track_id] = "ignored"
                continue
                
            # 3.2 Check if seated (using aspect ratio: standing is taller than wide, seated is squarer or wider)
            aspect_ratio = h / w if w > 0 else 0
            if aspect_ratio < 1.3:
                # Seated student or other object
                self.track_statuses[track_id] = "ignored"
                continue
                
            # 3.3 Check movement speed and direction
            history = self.person_history[track_id]
            is_queue = True
            
            if len(history) >= 10:
                # Calculate speed over last 10 frames
                prev_cx, prev_cy = history[-10][0], history[-10][1]
                vx = cx - prev_cx
                vy = cy - prev_cy
                speed = np.sqrt(vx**2 + vy**2)
                
                if speed > 3.0: # active movement
                    # Direction dot product
                    dot_prod = vx * self.dominant_dir[0] + vy * self.dominant_dir[1]
                    cos_sim = dot_prod / speed if speed > 0 else 0
                    
                    if cos_sim < -0.3:
                        # Moving in opposite direction (e.g. staff returning, or queue interrupter)
                        is_queue = False
                        self.track_statuses[track_id] = "ignored"
                        
                        # Count as unwanted interruption
                        if track_id not in self.interrupted_ids:
                            self.interrupted_ids.add(track_id)
                            self.interruption_count += 1
                            
                    elif abs(cos_sim) < 0.4:
                        # Moving sideways (e.g. servants/waiters passing by, or line-cutting interruption)
                        is_queue = False
                        self.track_statuses[track_id] = "ignored"
                        
                        # Count as unwanted interruption
                        if track_id not in self.interrupted_ids:
                            self.interrupted_ids.add(track_id)
                            self.interruption_count += 1
            
            if is_queue:
                self.track_statuses[track_id] = "queue"
                active_queue_ids.append(track_id)
                if track_id not in self.queue_entry_times:
                    self.queue_entry_times[track_id] = current_time
                    
        self.queue_length = len(active_queue_ids)
        
        # 4. Handle exits (Served vs Abandoned)
        # Determine serving counter zone edge based on dominant direction
        # E.g. if dominant_dir is rightward, serving counter is at right edge zx2
        dir_x, dir_y = self.dominant_dir
        counter_threshold = 0.15 # 15% distance from boundary
        
        for track_id in list(self.queue_entry_times.keys()):
            if track_id not in current_ids and track_id not in self.queue_exit_times:
                self.queue_exit_times[track_id] = current_time
                wait_time = current_time - self.queue_entry_times[track_id]
                
                # Get last known position
                history = self.person_history[track_id]
                if history:
                    last_cx, last_cy = history[-1][0], history[-1][1]
                    
                    # Check if they exited near the serving counter boundary
                    is_served = False
                    if abs(dir_x) > abs(dir_y):
                        if dir_x > 0: # Right boundary
                            is_served = (zx2 - last_cx < counter_threshold * (zx2 - zx1))
                        else: # Left boundary
                            is_served = (last_cx - zx1 < counter_threshold * (zx2 - zx1))
                    else:
                        if dir_y > 0: # Bottom boundary
                            is_served = (zy2 - last_cy < counter_threshold * (zy2 - zy1))
                        else: # Top boundary
                            is_served = (last_cy - zy1 < counter_threshold * (zy2 - zy1))
                            
                    if is_served:
                        self.served_count += 1
                        self.served_waits.append(wait_time)
                    else:
                        # Exited from other sides - Abandoned
                        if wait_time > 10: # Only count if they actually waited a bit
                            self.abandonment_count += 1
                            self.abandoned_ids.add(track_id)

        # 5. Compute waiting time
        if self.served_waits:
            # Average wait time of served people
            self.waiting_time = sum(self.served_waits) / len(self.served_waits)
        else:
            # Estimate based on current wait times of people in queue
            current_waits = [current_time - self.queue_entry_times[tid] for tid in active_queue_ids if tid in self.queue_entry_times]
            if current_waits:
                self.waiting_time = sum(current_waits) / len(current_waits)
            else:
                self.waiting_time = self.queue_length * 5.0 # Mock default

        # 6. Compute queue speed (ppl/min)
        if current_time > 5:
            self.queue_speed = (self.served_count / current_time) * 60
        else:
            # Initial guess / static representation
            self.queue_speed = self.served_count * 2
            
        # 7. Compute health and efficiency
        self.queue_health = max(0, 100 - (self.abandonment_count * 8) - (self.waiting_time * 0.1))
        self.queue_stability = max(0, 100 - (self.interruption_count * 10))
        # Efficiency is based on speed and wait time
        self.efficiency_score = min(100, max(10, 100 - max(0, self.waiting_time - 30) * 0.5 + min(20, self.queue_speed * 2)))
        
        # 8. Congestion levels
        if self.queue_length >= 8:
            self.congestion = "High"
            self.recommendation = "High Congestion: Please open an additional serving counter immediately!"
        elif self.queue_length >= 4:
            self.congestion = "Medium"
            self.recommendation = "Medium Congestion: Keep queue monitored. Consider preparing plates in advance."
        else:
            self.congestion = "Low"
            self.recommendation = "Low Congestion: Service rate is optimal. Queue is moving smoothly."
            
        # Additional recommendation for line cutting / interruptions
        if self.interruption_count > 3:
            self.recommendation += " High interruptions detected; install physical rope guides or line dividers."

    def get_json(self, confidence=0.85, fps=25):
        return {
            "queue_length": int(self.queue_length),
            "waiting_time": round(self.waiting_time, 2),
            "queue_speed": round(self.queue_speed, 2),
            "queue_health": round(self.queue_health, 2),
            "queue_stability": round(self.queue_stability, 2),
            "efficiency_score": round(self.efficiency_score, 2),
            "abandonment_count": int(self.abandonment_count),
            "interruption_count": int(self.interruption_count),
            "congestion": self.congestion,
            "confidence": round(confidence, 2),
            "fps": round(fps, 2),
            "recommendation": self.recommendation
        }

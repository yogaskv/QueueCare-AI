import os
import uuid
import json
import asyncio
from fastapi import APIRouter, UploadFile, File, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.responses import JSONResponse, FileResponse
from typing import Dict

from app.cv.video_processor import VideoProcessor
from app.services.report_generator import generate_pdf_report

router = APIRouter()

# Store active processors by video id
active_processors: Dict[str, VideoProcessor] = {}

# Global session statistics storage
session_stats: Dict[str, dict] = {}

UPLOAD_DIR = "uploads"
REPORT_DIR = "reports"
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(REPORT_DIR, exist_ok=True)

@router.post("/upload")
async def upload_video(file: UploadFile = File(...)):
    file_id = str(uuid.uuid4())
    extension = file.filename.split(".")[-1]
    file_path = os.path.join(UPLOAD_DIR, f"{file_id}.{extension}")
    
    with open(file_path, "wb") as buffer:
        content = await file.read()
        buffer.write(content)
        
    return {"id": file_id, "filename": file.filename, "path": file_path}

@router.websocket("/live/{video_id}")
async def websocket_endpoint(websocket: WebSocket, video_id: str):
    await websocket.accept()
    
    # Find the video file
    video_path = None
    for ext in ["mp4", "avi", "mov", "MP4", "AVI", "MOV"]:
        potential_path = os.path.join(UPLOAD_DIR, f"{video_id}.{ext}")
        if os.path.exists(potential_path):
            video_path = potential_path
            break
            
    if not video_path:
        await websocket.close(code=1000, reason="Video not found")
        return

    processor = VideoProcessor(video_path)
    active_processors[video_id] = processor
    
    # Initialize stats for this session
    session_stats[video_id] = {
        "video_id": video_id,
        "peak_queue_length": 0,
        "avg_queue_length": 0,
        "total_queue_length": 0,
        "frame_count": 0,
        "average_wait_time": 0,
        "peak_wait_time": 0,
        "total_interruptions": 0,
        "served_count": 0,
        "abandoned_count": 0,
        "congestion_levels": set()
    }
    
    # Task to read manual zone updates from the frontend
    async def read_from_client():
        try:
            while True:
                data = await websocket.receive_text()
                message = json.loads(data)
                if message.get("type") == "set_zone":
                    zone = message.get("zone") # [nx1, ny1, nx2, ny2]
                    processor.set_queue_zone(zone)
        except WebSocketDisconnect:
            pass
        except Exception as e:
            print(f"Error reading client messages: {e}")
            
    client_read_task = asyncio.create_task(read_from_client())
    
    try:
        async for frame_data in processor.process_video():
            await websocket.send_json(frame_data)
            
            # Update stats
            stats = session_stats[video_id]
            stats["frame_count"] += 1
            q_len = frame_data["queue_length"]
            stats["total_queue_length"] += q_len
            stats["avg_queue_length"] = round(stats["total_queue_length"] / stats["frame_count"], 1)
            stats["peak_queue_length"] = max(stats["peak_queue_length"], q_len)
            
            stats["average_wait_time"] = frame_data["waiting_time"]
            stats["peak_wait_time"] = max(stats["peak_wait_time"], frame_data["waiting_time"])
            stats["total_interruptions"] = frame_data["interruption_count"]
            stats["served_count"] = processor.analytics.served_count
            stats["abandoned_count"] = frame_data["abandonment_count"]
            stats["congestion_levels"].add(frame_data["congestion"])
            
            # Control streaming rate
            await asyncio.sleep(0.03) 
    except WebSocketDisconnect:
        print(f"Client disconnected for video {video_id}")
    finally:
        client_read_task.cancel()
        processor.stop()
        if video_id in active_processors:
            del active_processors[video_id]
            
@router.get("/report/{video_id}")
async def get_report_data(video_id: str):
    stats = session_stats.get(video_id)
    if not stats:
        return {
            "video_id": video_id,
            "peak_queue_length": 0,
            "avg_queue_length": 0,
            "average_wait_time": 0,
            "peak_wait_time": 0,
            "total_interruptions": 0,
            "served_count": 0,
            "abandoned_count": 0,
            "congestion": "Low"
        }
        
    stats_copy = stats.copy()
    levels = list(stats_copy.get("congestion_levels", ["Low"]))
    stats_copy["congestion"] = levels[-1] if levels else "Low"
    if "congestion_levels" in stats_copy:
        del stats_copy["congestion_levels"]
    return stats_copy

@router.get("/download-report/{video_id}")
async def download_report(video_id: str):
    report_path = os.path.join(REPORT_DIR, f"{video_id}_report.pdf")
    stats = session_stats.get(video_id)
    
    # Build a clean dictionary to pass to report builder
    cleaned_stats = None
    if stats:
        cleaned_stats = stats.copy()
        levels = list(stats.get("congestion_levels", ["Low"]))
        cleaned_stats["congestion"] = levels[-1] if levels else "Low"
        if "congestion_levels" in cleaned_stats:
            del cleaned_stats["congestion_levels"]
            
    # Generate the actual PDF report using dynamic statistics
    generate_pdf_report(video_id, cleaned_stats, report_path)
    
    return FileResponse(report_path, media_type='application/pdf', filename=f"QueueCare_Report_{video_id}.pdf")

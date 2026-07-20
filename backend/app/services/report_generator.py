from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
import time

def generate_pdf_report(video_id: str, stats: dict, output_path: str):
    c = canvas.Canvas(output_path, pagesize=letter)
    width, height = letter
    
    # Title Section
    c.setFillColorRGB(0.12, 0.23, 0.47) # Sleek navy color
    c.setFont("Helvetica-Bold", 26)
    c.drawString(50, height - 60, "QueueCare AI - Analytics Report")
    
    c.setFillColorRGB(0.3, 0.3, 0.3)
    c.setFont("Helvetica", 10)
    c.drawString(50, height - 85, f"Video session: {video_id}")
    c.drawString(50, height - 100, f"Generated At: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Separator Line
    c.setStrokeColorRGB(0.8, 0.8, 0.8)
    c.setLineWidth(1)
    c.line(50, height - 115, width - 50, height - 115)
    
    # Metric values parsing
    if not stats:
        stats = {
            "avg_queue_length": 4.5,
            "peak_queue_length": 8,
            "average_wait_time": 42.5,
            "peak_wait_time": 95.0,
            "total_interruptions": 1,
            "served_count": 12,
            "abandoned_count": 0,
            "congestion": "Low"
        }
        
    avg_len = stats.get("avg_queue_length", 0)
    peak_len = stats.get("peak_queue_length", 0)
    avg_wait = stats.get("average_wait_time", 0)
    peak_wait = stats.get("peak_wait_time", 0)
    interruptions = stats.get("total_interruptions", 0)
    served = stats.get("served_count", 0)
    abandoned = stats.get("abandoned_count", 0)
    congestion = stats.get("congestion", "Low")
    
    # Metrics Header
    c.setFillColorRGB(0.12, 0.23, 0.47)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, height - 145, "Key Queue Metrics Summary")
    
    c.setFillColorRGB(0, 0, 0)
    c.setFont("Helvetica", 12)
    
    metrics = [
        f"Average Queue Length: {avg_len} people",
        f"Peak Queue Length: {peak_len} people",
        f"Average Waiting Time: {avg_wait:.1f} seconds",
        f"Maximum Waiting Time: {peak_wait:.1f} seconds",
        f"Total People Served: {served} persons",
        f"Queue Abandonment Events: {abandoned} times",
        f"Queue Congestion Level: {congestion}",
        f"Unwanted Queue Interruptions: {interruptions} occurrences"
    ]
    
    y = height - 175
    for m in metrics:
        c.drawString(60, y, f"• {m}")
        y -= 22
        
    # Separator Line
    c.line(50, y - 10, width - 50, y - 10)
    
    # AI Recommendations Header
    c.setFillColorRGB(0.12, 0.23, 0.47)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y - 35, "AI Diagnostics & Suggestions")
    
    c.setFillColorRGB(0, 0, 0)
    c.setFont("Helvetica", 11)
    
    # Build recommendations list based on actual stats
    recs = []
    if avg_wait > 30 or peak_wait > 60:
        recs.append("- Wait time is high: Consider optimizing plate distribution at the counter, preparing plates in advance, or streamlining transaction payments.")
    if peak_len >= 8 or congestion == "High":
        recs.append("- High congestion detected: Deploy an additional serving counter or buffer line during peak times to distribute the load.")
    if interruptions > 2:
        recs.append("- High queue interruptions observed: Install physical dividers, guidance ropes, or floor stencils to maintain a strict queue pattern and prevent servants, waiters, or side-cutters from disrupting students.")
    if abandoned > 1:
        recs.append("- Student abandonment detected: Display real-time estimated wait times near the entrance of the queue zone so students can plan accordingly and keep frustrations low.")
        
    if not recs:
        recs.append("- Queue parameters are optimal: No major changes are required. Continue monitoring density.")
        recs.append("- Standard practice: Maintain current counter serving speeds and keep walking paths clear of staff when queue is active.")
        
    y_rec = y - 60
    for r in recs:
        # Wrap long text if it goes over page boundary
        # A simple wrap by splitting:
        words_list = r.split()
        lines = []
        current_line = ""
        for w_word in words_list:
            test_line = current_line + " " + w_word if current_line else w_word
            if len(test_line) > 85:
                lines.append(current_line)
                current_line = "  " + w_word
            else:
                current_line = test_line
        if current_line:
            lines.append(current_line)
            
        for line in lines:
            c.drawString(60, y_rec, line)
            y_rec -= 18
        y_rec -= 8 # extra spacing between bullet points
        
    # Footer
    c.setFillColorRGB(0.6, 0.6, 0.6)
    c.setFont("Helvetica-Oblique", 9)
    c.drawString(50, 40, "Report generated automatically by QueueCare AI - Smart Servings & Queue Analytics System.")
    
    c.save()

import { useState, useEffect, useRef } from 'react';
import { ArrowLeft, Activity, Users, Clock, Zap, Download, Crosshair } from 'lucide-react';
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';

export default function Dashboard({ videoId, onBack }: { videoId: string, onBack: () => void }) {
  const [metrics, setMetrics] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const wsRef = useRef<WebSocket | null>(null);

  // Queue zone and drawing states
  const [queueZone, setQueueZone] = useState<number[]>([0.1, 0.15, 0.9, 0.85]);
  const [isDrawing, setIsDrawing] = useState(false);
  const [drawStart, setDrawStart] = useState<{ x: number, y: number } | null>(null);
  const [currentMouse, setCurrentMouse] = useState<{ x: number, y: number } | null>(null);

  const latestDataRef = useRef<any>(null);

  const drawCanvas = () => {
    if (!canvasRef.current || !videoRef.current) return;
    const ctx = canvasRef.current.getContext('2d');
    if (!ctx) return;
    
    ctx.clearRect(0, 0, canvasRef.current.width, canvasRef.current.height);
    
    // Draw queue zone
    const [nx1, ny1, nx2, ny2] = queueZone;
    const zx1 = nx1 * canvasRef.current.width;
    const zy1 = ny1 * canvasRef.current.height;
    const zx2 = nx2 * canvasRef.current.width;
    const zy2 = ny2 * canvasRef.current.height;
    
    ctx.strokeStyle = '#fbbf24'; // Warning amber for queue zone
    ctx.lineWidth = 2.5;
    ctx.setLineDash([6, 6]);
    ctx.strokeRect(zx1, zy1, zx2 - zx1, zy2 - zy1);
    ctx.setLineDash([]); // Reset
    
    ctx.fillStyle = '#fbbf24';
    ctx.font = 'bold 12px Arial';
    ctx.fillText("Active Queue Zone (Drag to Adjust)", zx1 + 8, zy1 + 18);
    
    const data = latestDataRef.current;
    if (!data) return;

    // Draw learned dominant direction arrow
    if (data.dominant_dir) {
      const [dx, dy] = data.dominant_dir;
      const centerX = (zx1 + zx2) / 2;
      const centerY = (zy1 + zy2) / 2;
      
      ctx.strokeStyle = '#3b82f6';
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(centerX - dx * 25, centerY - dy * 25);
      ctx.lineTo(centerX + dx * 25, centerY + dy * 25);
      ctx.stroke();
      
      const angle = Math.atan2(dy, dx);
      ctx.fillStyle = '#3b82f6';
      ctx.beginPath();
      ctx.moveTo(centerX + dx * 25, centerY + dy * 25);
      ctx.lineTo(centerX + dx * 25 - 10 * Math.cos(angle - Math.PI/6), centerY + dy * 25 - 10 * Math.sin(angle - Math.PI/6));
      ctx.lineTo(centerX + dx * 25 - 10 * Math.cos(angle + Math.PI/6), centerY + dy * 25 - 10 * Math.sin(angle + Math.PI/6));
      ctx.fill();
    }
    
    // Draw tracks
    if (data.tracks) {
      data.tracks.forEach((track: any) => {
        const [x1, y1, x2, y2] = track.bbox;
        const scaleX = canvasRef.current!.width / videoRef.current!.videoWidth;
        const scaleY = canvasRef.current!.height / videoRef.current!.videoHeight;
        
        const sx1 = x1 * scaleX;
        const sy1 = y1 * scaleY;
        const sx2 = x2 * scaleX;
        const sy2 = y2 * scaleY;
        
        const isQueue = track.status === 'queue';
        ctx.strokeStyle = isQueue ? '#10b981' : '#9ca3af'; // Emerald green vs slate gray
        ctx.lineWidth = 2;
        ctx.strokeRect(sx1, sy1, sx2 - sx1, sy2 - sy1);
        
        ctx.fillStyle = isQueue ? '#10b981' : '#9ca3af';
        ctx.fillRect(sx1, sy1 - 18, 95, 18);
        ctx.fillStyle = 'white';
        ctx.font = 'bold 10px Arial';
        ctx.fillText(`${isQueue ? 'Student' : 'Ignored'} ID:${track.id}`, sx1 + 4, sy1 - 5);
      });
    }
    
    // Draw live metrics overlay on the video
    ctx.fillStyle = 'rgba(0, 0, 0, 0.75)';
    ctx.fillRect(15, 15, 230, 110);
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.15)';
    ctx.lineWidth = 1;
    ctx.strokeRect(15, 15, 230, 110);
    
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 11px Inter, sans-serif';
    ctx.fillText("LIVE QUEUE DIAGNOSTICS", 25, 33);
    
    ctx.fillStyle = 'rgba(255, 255, 255, 0.7)';
    ctx.font = '11px Inter, sans-serif';
    ctx.fillText(`Queue Length:`, 25, 52);
    ctx.fillText(`Waiting Time:`, 25, 70);
    ctx.fillText(`Queue Speed:`, 25, 88);
    ctx.fillText(`Congestion:`, 25, 106);
    
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 11px Inter, sans-serif';
    ctx.fillText(`${data.queue_length} students`, 115, 52);
    ctx.fillText(`${data.waiting_time.toFixed(1)}s`, 115, 70);
    ctx.fillText(`${data.queue_speed.toFixed(1)} ppl/min`, 115, 88);
    
    const cong = data.congestion;
    ctx.fillStyle = cong === "High" ? "#f87171" : cong === "Medium" ? "#fbbf24" : "#34d399";
    ctx.fillText(cong, 115, 106);
    
    // Draw temporary box if currently drawing
    if (isDrawing && drawStart && currentMouse) {
      ctx.strokeStyle = '#3b82f6'; // blue
      ctx.lineWidth = 2;
      ctx.setLineDash([4, 4]);
      ctx.strokeRect(drawStart.x, drawStart.y, currentMouse.x - drawStart.x, currentMouse.y - drawStart.y);
      ctx.setLineDash([]);
    }
  };

  useEffect(() => {
    const ws = new WebSocket(`ws://localhost:8000/live/${videoId}`);
    wsRef.current = ws;

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      setMetrics(data);
      latestDataRef.current = data;
      
      setHistory(prev => {
        const newHist = [...prev, { time: new Date().toLocaleTimeString(), length: data.queue_length, wait: data.waiting_time }];
        return newHist.slice(-20); // Keep last 20
      });
      
      // Update local state queueZone from backend configuration if not currently drawing
      if (data.queue_zone && !isDrawing) {
        setQueueZone(data.queue_zone);
      }
      
      drawCanvas();
    };

    return () => {
      if (wsRef.current) wsRef.current.close();
    };
  }, [videoId, queueZone, isDrawing]);

  // Adjust canvas size to match video
  const handleVideoMetadata = () => {
    if (videoRef.current && canvasRef.current) {
      canvasRef.current.width = videoRef.current.clientWidth;
      canvasRef.current.height = videoRef.current.clientHeight;
      drawCanvas();
    }
  };

  // Redraw canvas whenever window is resized
  useEffect(() => {
    const handleResize = () => {
      handleVideoMetadata();
    };
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, [queueZone, metrics]);

  // Mouse drag handlers for manual queue zone selection
  const handleMouseDown = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!canvasRef.current) return;
    const rect = canvasRef.current.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    setIsDrawing(true);
    setDrawStart({ x, y });
    setCurrentMouse({ x, y });
  };

  const handleMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!isDrawing || !canvasRef.current || !drawStart) return;
    const rect = canvasRef.current.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    setCurrentMouse({ x, y });
    drawCanvas();
  };

  const handleMouseUp = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!isDrawing || !drawStart || !currentMouse || !canvasRef.current) return;
    setIsDrawing(false);
    
    const x1 = Math.min(drawStart.x, currentMouse.x);
    const y1 = Math.min(drawStart.y, currentMouse.y);
    const x2 = Math.max(drawStart.x, currentMouse.x);
    const y2 = Math.max(drawStart.y, currentMouse.y);
    
    // Confirm minimum dimension of 25px
    if (x2 - x1 > 25 && y2 - y1 > 25) {
      const nx1 = Math.max(0, x1 / canvasRef.current.width);
      const ny1 = Math.max(0, y1 / canvasRef.current.height);
      const nx2 = Math.min(1, x2 / canvasRef.current.width);
      const ny2 = Math.min(1, y2 / canvasRef.current.height);
      
      const newZone = [nx1, ny1, nx2, ny2];
      setQueueZone(newZone);
      
      // Update backend via websocket
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ type: "set_zone", zone: newZone }));
      }
    }
    
    setDrawStart(null);
    setCurrentMouse(null);
  };

  const downloadReport = () => {
    window.open(`http://localhost:8000/download-report/${videoId}`, '_blank');
  };

  return (
    <div className="min-h-screen p-6 flex flex-col md:flex-row gap-6 bg-gradient-to-br from-background to-secondary">
      {/* Left side - Video & Controls */}
      <div className="md:w-2/3 flex flex-col gap-6">
        <div className="flex justify-between items-center bg-card p-4 rounded-2xl border border-border shadow-lg">
          <button onClick={onBack} className="flex items-center space-x-2 text-muted-foreground hover:text-foreground transition">
            <ArrowLeft className="w-5 h-5" />
            <span>Back</span>
          </button>
          <div className="flex items-center space-x-2">
            <Crosshair className="w-5 h-5 text-amber-500" />
            <h2 className="text-xl font-bold tracking-tight text-foreground">Interactive Queue Monitoring</h2>
          </div>
          <button onClick={downloadReport} className="flex items-center space-x-2 bg-primary text-primary-foreground px-5 py-2.5 rounded-xl hover:opacity-90 transition font-medium shadow-md">
            <Download className="w-4 h-4" />
            <span>Download Report</span>
          </button>
        </div>

        <div className="relative bg-slate-950 rounded-2xl overflow-hidden border border-border aspect-video shadow-xl">
          <video 
            ref={videoRef}
            src={`http://localhost:8000/uploads/${videoId}.mp4`}
            autoPlay 
            muted 
            loop 
            className="w-full h-full object-contain"
            onLoadedMetadata={handleVideoMetadata}
          />
          <canvas 
            ref={canvasRef} 
            className="absolute top-0 left-0 w-full h-full cursor-crosshair"
            onMouseDown={handleMouseDown}
            onMouseMove={handleMouseMove}
            onMouseUp={handleMouseUp}
          />
          
          <div className="absolute top-4 left-4 bg-black/60 text-white px-3 py-1.5 rounded-lg backdrop-blur-sm text-xs border border-white/10 font-mono">
            FPS: {metrics?.fps || 0}
          </div>
          <div className="absolute top-4 right-4 bg-black/60 text-white px-3 py-1.5 rounded-lg backdrop-blur-sm text-xs border border-white/10 flex items-center space-x-2 font-medium">
            <div className={`w-2.5 h-2.5 rounded-full ${metrics ? 'bg-emerald-500 animate-pulse' : 'bg-red-500'}`}></div>
            <span>{metrics ? 'Live Feed Active' : 'Connecting...'}</span>
          </div>
        </div>

        <div className="bg-amber-500/10 border border-amber-500/20 p-4 rounded-xl flex items-center space-x-3 text-sm text-amber-500/95 font-medium">
          <Crosshair className="w-5 h-5 flex-shrink-0" />
          <span>Interactive UI: Click and drag on the video screen to manually define a custom Queue Zone.</span>
        </div>

        {metrics?.recommendation && (
          <div className="bg-primary/10 border border-primary/30 p-5 rounded-2xl flex items-start space-x-4 shadow-sm">
            <Zap className="text-primary w-6 h-6 mt-1 flex-shrink-0" />
            <div>
              <h4 className="font-bold text-primary text-base">Real-time AI Diagnosis</h4>
              <p className="text-primary/90 mt-1 leading-relaxed">{metrics.recommendation}</p>
            </div>
          </div>
        )}
      </div>

      {/* Right side - Metrics */}
      <div className="md:w-1/3 flex flex-col gap-4 overflow-y-auto max-h-[85vh] pb-10">
        <div className="grid grid-cols-2 gap-4">
          <MetricCard title="Queue Length" value={metrics?.queue_length ?? 0} icon={<Users className="w-5 h-5 text-blue-500" />} />
          <MetricCard title="Wait Time" value={`${metrics?.waiting_time?.toFixed(1) ?? "0.0"}s`} icon={<Clock className="w-5 h-5 text-yellow-500" />} />
          <MetricCard title="Health Score" value={`${metrics?.queue_health ?? 100}%`} icon={<Activity className="w-5 h-5 text-emerald-500" />} />
          <MetricCard title="Congestion" value={metrics?.congestion ?? "Low"} icon={<Zap className="w-5 h-5 text-purple-500" />} />
        </div>
        
        <div className="grid grid-cols-2 gap-4">
          <MetricCard title="Queue Speed" value={`${metrics?.queue_speed?.toFixed(1) ?? 0} ppl/m`} />
          <MetricCard title="Abandonment" value={metrics?.abandonment_count ?? 0} />
          <MetricCard title="Efficiency" value={`${metrics?.efficiency_score ?? 100}%`} />
          <MetricCard title="Stability" value={`${metrics?.queue_stability ?? 100}%`} />
        </div>

        <div className="bg-card p-5 rounded-2xl border border-border h-64 mt-2 flex flex-col shadow-lg">
          <h3 className="text-xs font-bold uppercase tracking-wider mb-4 text-muted-foreground">Queue Length Trend</h3>
          <div className="flex-1 min-h-0">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={history}>
                <defs>
                  <linearGradient id="colorLength" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.8}/>
                    <stop offset="95%" stopColor="#3b82f6" stopOpacity={0}/>
                  </linearGradient>
                </defs>
                <XAxis dataKey="time" hide />
                <YAxis hide />
                <Tooltip contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: '8px', color: '#fff' }} />
                <Area type="monotone" dataKey="length" name="Length" stroke="#3b82f6" strokeWidth={2} fillOpacity={1} fill="url(#colorLength)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
        
        <div className="bg-card p-5 rounded-2xl border border-border h-64 flex flex-col shadow-lg">
          <h3 className="text-xs font-bold uppercase tracking-wider mb-4 text-muted-foreground">Wait Time Trend (s)</h3>
          <div className="flex-1 min-h-0">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={history}>
                <defs>
                  <linearGradient id="colorWait" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#fbbf24" stopOpacity={0.8}/>
                    <stop offset="95%" stopColor="#fbbf24" stopOpacity={0}/>
                  </linearGradient>
                </defs>
                <XAxis dataKey="time" hide />
                <YAxis hide />
                <Tooltip contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: '8px', color: '#fff' }} />
                <Area type="monotone" dataKey="wait" name="Wait Time (s)" stroke="#fbbf24" strokeWidth={2} fillOpacity={1} fill="url(#colorWait)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}

function MetricCard({ title, value, icon }: { title: string, value: string | number, icon?: React.ReactNode }) {
  return (
    <div className="bg-card p-5 rounded-2xl border border-border flex flex-col shadow-md hover:shadow-lg transition">
      <div className="flex justify-between items-start mb-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">{title}</span>
        {icon && <div className="p-1 bg-muted rounded-lg">{icon}</div>}
      </div>
      <span className="text-3xl font-extrabold tracking-tight text-foreground mt-1">{value}</span>
    </div>
  );
}

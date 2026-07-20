import { useState } from 'react';
import { UploadCloud, ArrowLeft, Loader2, Play } from 'lucide-react';
import { motion } from 'framer-motion';

export default function UploadPage({ onUploadSuccess, onBack }: { onUploadSuccess: (id: string) => void, onBack: () => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);

  const handleUpload = async () => {
    if (!file) return;
    setUploading(true);
    
    const formData = new FormData();
    formData.append('file', file);

    try {
      const res = await fetch('http://localhost:8000/upload', {
        method: 'POST',
        body: formData,
      });
      const data = await res.json();
      onUploadSuccess(data.id);
    } catch (err) {
      console.error("Upload failed", err);
      alert("Failed to upload video.");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="min-h-screen p-8 flex flex-col items-center justify-center relative">
      <button onClick={onBack} className="absolute top-8 left-8 flex items-center space-x-2 text-muted-foreground hover:text-foreground transition">
        <ArrowLeft className="w-5 h-5" />
        <span>Back</span>
      </button>

      <motion.div 
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        className="bg-card p-10 rounded-3xl border border-border shadow-2xl max-w-2xl w-full text-center"
      >
        <h2 className="text-3xl font-bold mb-2">Upload Queue Video</h2>
        <p className="text-muted-foreground mb-8">Supported formats: MP4, AVI, MOV</p>
        
        <div 
          className="border-2 border-dashed border-muted-foreground/50 rounded-2xl p-12 hover:border-primary transition-colors cursor-pointer bg-muted/30"
          onClick={() => document.getElementById('file-input')?.click()}
        >
          <input 
            id="file-input" 
            type="file" 
            accept="video/mp4,video/avi,video/quicktime" 
            className="hidden" 
            onChange={(e) => setFile(e.target.files?.[0] || null)}
          />
          <UploadCloud className="w-16 h-16 mx-auto mb-4 text-muted-foreground" />
          <p className="text-lg font-medium">Click or drag video to upload</p>
          {file && <p className="text-primary font-bold mt-4">{file.name} ({(file.size / 1024 / 1024).toFixed(2)} MB)</p>}
        </div>

        <button 
          disabled={!file || uploading}
          onClick={handleUpload}
          className="w-full mt-8 bg-primary text-primary-foreground py-4 rounded-xl font-bold text-lg disabled:opacity-50 flex justify-center items-center space-x-2"
        >
          {uploading ? (
            <>
              <Loader2 className="animate-spin w-6 h-6" />
              <span>Analyzing Video...</span>
            </>
          ) : (
            <>
              <Play className="w-6 h-6" />
              <span>Analyze Video</span>
            </>
          )}
        </button>
      </motion.div>
    </div>
  );
}

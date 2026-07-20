import { motion } from 'framer-motion';
import { ArrowRight, Activity, Users, Zap } from 'lucide-react';

export default function LandingPage({ onNavigate }: { onNavigate: () => void }) {
  return (
    <div className="flex flex-col items-center justify-center min-h-screen p-8 text-center bg-gradient-to-br from-background to-secondary">
      <motion.div 
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.8 }}
      >
        <h1 className="text-6xl font-extrabold tracking-tight mb-6 bg-clip-text text-transparent bg-gradient-to-r from-primary to-blue-400">
          QueueCare AI
        </h1>
        <p className="text-xl text-muted-foreground max-w-2xl mx-auto mb-10">
          Intelligent Queue Monitoring and Wait Time Analytics. Powered by Computer Vision.
        </p>
        
        <button 
          onClick={onNavigate}
          className="bg-primary text-primary-foreground px-8 py-4 rounded-full font-bold text-lg hover:opacity-90 transition flex items-center mx-auto space-x-2 shadow-[0_0_20px_rgba(59,130,246,0.5)]"
        >
          <span>Get Started</span>
          <ArrowRight className="w-5 h-5" />
        </button>
      </motion.div>
      
      <div className="grid grid-cols-1 md:grid-cols-3 gap-8 mt-20 max-w-5xl w-full">
        <FeatureCard icon={<Users className="w-8 h-8 text-blue-500" />} title="Real-time Tracking" desc="ByteTrack-powered multi-object tracking." />
        <FeatureCard icon={<Activity className="w-8 h-8 text-green-500" />} title="Live Analytics" desc="Queue health, wait times, and congestion metrics." />
        <FeatureCard icon={<Zap className="w-8 h-8 text-yellow-500" />} title="AI Insights" desc="Actionable recommendations for service efficiency." />
      </div>
    </div>
  );
}

function FeatureCard({ icon, title, desc }: { icon: React.ReactNode, title: string, desc: string }) {
  return (
    <div className="bg-card p-6 rounded-2xl border border-border shadow-lg flex flex-col items-center text-center hover:scale-105 transition-transform cursor-pointer">
      <div className="mb-4 bg-muted p-4 rounded-full">{icon}</div>
      <h3 className="text-xl font-bold mb-2">{title}</h3>
      <p className="text-muted-foreground">{desc}</p>
    </div>
  );
}

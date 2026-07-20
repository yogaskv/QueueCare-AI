import { useState } from 'react';
import LandingPage from './pages/LandingPage';
import UploadPage from './pages/UploadPage';
import Dashboard from './pages/Dashboard';

function App() {
  const [currentPage, setCurrentPage] = useState<'landing' | 'upload' | 'dashboard'>('landing');
  const [videoId, setVideoId] = useState<string | null>(null);

  const navigateTo = (page: 'landing' | 'upload' | 'dashboard') => setCurrentPage(page);

  return (
    <div className="min-h-screen bg-background text-foreground font-sans">
      {currentPage === 'landing' && <LandingPage onNavigate={() => navigateTo('upload')} />}
      {currentPage === 'upload' && (
        <UploadPage 
          onUploadSuccess={(id) => {
            setVideoId(id);
            navigateTo('dashboard');
          }}
          onBack={() => navigateTo('landing')}
        />
      )}
      {currentPage === 'dashboard' && videoId && (
        <Dashboard 
          videoId={videoId} 
          onBack={() => navigateTo('upload')}
        />
      )}
    </div>
  );
}

export default App;

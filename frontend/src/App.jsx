import { BrowserRouter, Routes, Route, Link, useLocation } from 'react-router-dom';
import Auth from './pages/Auth';
import Fitness from './pages/Fitness';
import MapView from './pages/Map';
import Leaderboard from './pages/Leaderboard';
import Battles from './pages/Battles';

function AppContent() {
  const location = useLocation();
  const isAuthenticated = !!localStorage.getItem('token');

  return (
    <div className="app-container">
      <header className="app-header">
        <div className="logo-container">
          <Link to="/">
            <h1 className="logo-text">Geo<span className="accent">Run</span></h1>
          </Link>
        </div>
        <nav className="main-nav">
          <Link to="/" className={`nav-link ${location.pathname === '/' ? 'active' : ''}`}>Map</Link>
          <Link to="/fitness" className={`nav-link ${location.pathname === '/fitness' ? 'active' : ''}`}>Fitness</Link>
          <Link to="/battles" className={`nav-link ${location.pathname === '/battles' ? 'active' : ''}`}>Battles</Link>
          <Link to="/leaderboard" className={`nav-link ${location.pathname === '/leaderboard' ? 'active' : ''}`}>Leaderboard</Link>
        </nav>
        <div className="user-actions">
          {!isAuthenticated ? (
            <Link to="/auth" className="btn btn-primary" style={{ padding: '0.4rem 1rem', fontSize: '0.85rem' }}>Login</Link>
          ) : (
            <button className="btn" style={{ padding: '0.4rem 1rem', fontSize: '0.85rem' }} onClick={() => {
              localStorage.removeItem('token');
              window.location.href = '/';
            }}>Logout</button>
          )}
        </div>
      </header>
      <main className="app-content" style={location.pathname === '/' ? { padding: 0 } : {}}>
        <Routes>
          <Route path="/" element={<MapView />} />
          <Route path="/auth" element={<Auth />} />
          <Route path="/fitness" element={isAuthenticated ? <Fitness /> : <div className="placeholder-view">Please Login to View Fitness Data</div>} />
          <Route path="/battles" element={<Battles />} />
          <Route path="/leaderboard" element={<Leaderboard />} />
        </Routes>
      </main>
    </div>
  );
}

function App() {
  return (
    <BrowserRouter>
      <AppContent />
    </BrowserRouter>
  );
}

export default App;

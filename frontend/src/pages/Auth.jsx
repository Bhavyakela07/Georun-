import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { LogIn, UserPlus, Mail, Lock, User } from 'lucide-react';
import api from '../api';
import './Auth.css';

export default function Auth() {
  const navigate = useNavigate();
  const [isLogin, setIsLogin] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [formData, setFormData] = useState({
    username: '',
    email: '',
    password: ''
  });

  const handleChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      if (isLogin) {
        // Login Flow (OAuth2 format requires form data)
        const params = new URLSearchParams();
        params.append('username', formData.username);
        params.append('password', formData.password);

        const response = await api.post('/auth/login', params, {
          headers: { 'Content-Type': 'application/x-www-form-urlencoded' }
        });
        
        localStorage.setItem('token', response.data.access_token);
        navigate('/fitness');
      } else {
        // Register Flow
        const response = await api.post('/auth/register', {
          username: formData.username,
          email: formData.email,
          password: formData.password
        });
        
        localStorage.setItem('token', response.data.access_token);
        navigate('/fitness');
      }
    } catch (err) {
      console.error(err);
      setError(
        err.response?.data?.detail || 
        (isLogin ? 'Invalid username or password.' : 'Registration failed. Try a different username/email.')
      );
    } finally {
      setLoading(false);
    }
  };

  // Keep the demo fast-track for convenience
  const handleDemoLogin = async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      params.append('username', 'shadowrunner');
      params.append('password', 'demo1234');
      const response = await api.post('/auth/login', params, {
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' }
      });
      localStorage.setItem('token', response.data.access_token);
      navigate('/fitness');
    } catch (err) {
      setError('Demo login failed. Is the backend running?');
      setLoading(false);
    }
  };

  return (
    <div className="auth-container">
      <div className="auth-bg-animation"></div>
      <div className="glass-panel auth-panel">
        <h2 className="auth-title">GeoRun</h2>
        <p className="auth-subtitle">Conquer your city, one run at a time.</p>
        
        <div className="auth-tabs">
          <button 
            className={`auth-tab ${isLogin ? 'active' : ''}`}
            onClick={() => { setIsLogin(true); setError(null); }}
          >
            Sign In
          </button>
          <button 
            className={`auth-tab ${!isLogin ? 'active' : ''}`}
            onClick={() => { setIsLogin(false); setError(null); }}
          >
            Create Account
          </button>
        </div>

        {error && <div className="auth-error glass-panel">{error}</div>}
        
        <form className="auth-form" onSubmit={handleSubmit}>
          <div className="input-group">
            <User size={18} className="input-icon" />
            <input 
              type="text" 
              name="username"
              placeholder="Username" 
              required 
              value={formData.username}
              onChange={handleChange}
            />
          </div>

          {!isLogin && (
            <div className="input-group slide-down">
              <Mail size={18} className="input-icon" />
              <input 
                type="email" 
                name="email"
                placeholder="Email Address" 
                required={!isLogin}
                value={formData.email}
                onChange={handleChange}
              />
            </div>
          )}

          <div className="input-group">
            <Lock size={18} className="input-icon" />
            <input 
              type="password" 
              name="password"
              placeholder="Password" 
              required 
              value={formData.password}
              onChange={handleChange}
            />
          </div>

          <button type="submit" className="btn btn-primary auth-submit" disabled={loading}>
            {isLogin ? <LogIn size={20} /> : <UserPlus size={20} />}
            {loading ? 'Processing...' : (isLogin ? 'Sign In' : 'Join GeoRun')}
          </button>
        </form>

        <div className="auth-divider">
          <span>OR</span>
        </div>

        <button 
          className="btn btn-secondary demo-btn" 
          onClick={handleDemoLogin}
          type="button"
          disabled={loading}
        >
          Fast-track with Demo Account
        </button>
      </div>
    </div>
  );
}

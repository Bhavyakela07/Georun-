import React, { useState } from 'react';
import { useFitnessData } from '../hooks/useFitnessData';
import { Home, Activity, Utensils, Target, User, MapPin, Clock, Heart, Droplets } from 'lucide-react';
import './Fitness.css';

// ── Glowing Circular Ring Component ──────────────────────────────────────────
function GoalRing({ progress, target, color, label, icon: Icon }) {
  const radius = 55;
  const stroke = 10;
  const normalizedRadius = radius - stroke * 2;
  const circumference = normalizedRadius * 2 * Math.PI;
  const percent = target > 0 ? Math.min(progress / target, 1) : 0;
  const strokeDashoffset = circumference - (percent * circumference);

  return (
    <div className="ring-wrapper" style={{ '--ring-color': color }}>
      <svg height={radius * 2} width={radius * 2}>
        <circle stroke="#f1f5f9" fill="transparent" strokeWidth={stroke} r={normalizedRadius} cx={radius} cy={radius} />
        <circle
          className="glow-circle"
          stroke={color} fill="transparent" strokeWidth={stroke}
          strokeDasharray={circumference + ' ' + circumference}
          style={{ strokeDashoffset }} strokeLinecap="round" r={normalizedRadius} cx={radius} cy={radius}
        />
      </svg>
      <div className="ring-inner">
        {Icon && <Icon size={20} color={color} />}
        <span className="ring-percent" style={{ color }}>{Math.round(percent * 100)}%</span>
      </div>
    </div>
  );
}

// ── Horizontal Progress Bar ───────────────────────────────────────────────
function ProgressBar({ value, max, color }) {
  const percent = max > 0 ? Math.min(value / max, 1) * 100 : 0;
  return (
    <div className="progress-bar-track">
      <div className="progress-bar-fill" style={{ width: `${percent}%`, backgroundColor: color, boxShadow: `0 0 10px ${color}` }}></div>
    </div>
  );
}

// ── Heatmap Calendar ────────────────────────────────────────────────────────
function CalendarHeatmap() {
  const days = Array.from({length: 31}, (_, i) => i + 1);
  const getHeatClass = (day) => {
    const primary = [1, 2, 3, 7, 8, 14, 21, 24, 25];
    const secondary = [4, 5, 6, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19, 20, 23];
    if (primary.includes(day)) return 'heat-primary';
    if (secondary.includes(day)) return 'heat-secondary';
    return 'heat-empty';
  };
  
  const getHeatVal = (day) => {
    if (getHeatClass(day) === 'heat-primary') return `${(Math.random()*8 + 3).toFixed(1)}k`;
    if (getHeatClass(day) === 'heat-secondary') return `${(Math.random()*3 + 1).toFixed(1)}k`;
    return '';
  };

  return (
    <div className="calendar-grid">
      {['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map(d => <div key={d} className="cal-header">{d}</div>)}
      <div className="cal-cell empty"></div>
      {days.map(d => {
        const heat = getHeatClass(d);
        const isCurrent = d === 25;
        return (
          <div key={d} className={`cal-cell ${heat} ${isCurrent ? 'current-day' : ''}`}>
            <span className="day-num">{d}</span>
            <span className="day-val">{getHeatVal(d)}</span>
          </div>
        );
      })}
    </div>
  );
}

export default function Fitness() {
  const { summary, loading } = useFitnessData();

  if (loading) {
    return <div className="fitness-loading"><div className="spinner"></div><p>Syncing neural uplink...</p></div>;
  }

  // Map real data to aesthetic values
  const distance = summary?.total_distance_km || 10.2;
  const steps = Math.round(distance * 1250); 
  const calories = Math.round(summary?.total_calories || 1890);
  const heartRate = summary?.avg_heart_rate || 78;

  return (
    <div className="fitness-dashboard minimal-theme">
      {/* Top Header */}
      <header className="dash-top-bar">
        <div className="profile-card panel">
          <img src="https://ui-avatars.com/api/?name=Lexi+Chen&background=0ea5e9&color=fff&rounded=true" alt="Profile" className="avatar" />
          <div className="profile-info">
            <h2>LEXI CHEN</h2>
            <span>ATHLETE | LEVEL 18</span>
          </div>
        </div>
        
        <div className="nav-bar panel">
          <div className="nav-breadcrumb">
            <strong>DASHBOARD</strong> <span className="dim">| WED, OCT 25, 2023</span>
          </div>
          <div className="nav-icons">
            <Home className="active" />
            <Activity />
            <Utensils />
            <Target />
            <User />
          </div>
        </div>
      </header>

      {/* Rings Section */}
      <section className="rings-section">
        <div className="ring-block">
          <GoalRing progress={steps} target={15000} color="#0ea5e9" label="Steps" icon={Activity} />
          <div className="ring-stats">
            <div className="stat-main">
              <span className="val">{steps.toLocaleString()}</span> <span className="dim">/ 15,000</span>
            </div>
            <div className="stat-title blue-primary">STEPS</div>
            <div className="stat-sub">TARGET: 15K</div>
          </div>
        </div>

        <div className="ring-block">
          <GoalRing progress={1.8} target={3.0} color="#0ea5e9" label="Hydration" icon={Droplets} />
          <div className="ring-stats">
            <div className="stat-main">
              <span className="val">1.8</span> <span className="dim">/ 3.0 L</span>
            </div>
            <div className="stat-title blue-primary">HYDRATION</div>
            <div className="stat-sub">DAILY TARGET</div>
          </div>
        </div>
        
        <div className="ring-block">
          <GoalRing progress={calories} target={2500} color="#3b82f6" label="Calories" icon={Utensils} />
          <div className="ring-stats">
            <div className="stat-main">
              <span className="val">{calories.toLocaleString()}</span> <span className="dim">/ 2,500</span>
            </div>
            <div className="stat-title blue-secondary">CALORIES</div>
            <div className="stat-sub">BURNED</div>
          </div>
        </div>
      </section>

      {/* Main Grid */}
      <div className="dash-grid">
        
        {/* Left Column */}
        <div className="dash-col-left">
          <div className="heatmap-card panel">
            <div className="card-header">
              <h3>ACTIVITY HEATMAP</h3>
              <span className="dim">Oct 2023</span>
            </div>
            <CalendarHeatmap />
            <div className="card-footer space-between">
              <span className="dim">ACTIVITY LOG (OCT)</span>
              <span className="dim">CURRENT DAY: <strong className="blue-primary">25 OCT</strong></span>
            </div>
          </div>

          <div className="workout-card panel">
            <h3>WORKOUT SESSION</h3>
            <div className="workout-inner">
              <div className="workout-details">
                <h4>EVENING RUN <span className="dim">(25 OCT)</span></h4>
                <p className="dim">Time: <span className="text-dark">58:32</span></p>
                <p className="dim">Pace: <span className="text-dark">5:45/km</span></p>
              </div>
              <div className="workout-map">
                <svg viewBox="0 0 100 40" className="route-svg">
                  <path d="M5,35 L25,15 L40,25 L60,5 L85,25 L95,15" stroke="url(#gradient)" strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" />
                  <defs>
                    <linearGradient id="gradient" x1="0%" y1="0%" x2="100%" y2="0%">
                      <stop offset="0%" stopColor="#0ea5e9" />
                      <stop offset="100%" stopColor="#3b82f6" />
                    </linearGradient>
                  </defs>
                </svg>
                <div className="completed-badge">COMPLETED</div>
              </div>
            </div>
          </div>
        </div>

        {/* Right Column */}
        <div className="dash-col-right">
          <div className="daily-stats-card panel">
            <h3>DAILY STATS</h3>
            
            <div className="stat-row">
              <div className="icon-box blue-primary"><MapPin size={20} /></div>
              <div className="stat-details">
                <span className="stat-label">Distance</span>
                <span className="stat-val blue-primary">{distance.toFixed(1)} km</span>
                <ProgressBar value={distance} max={15} color="#0ea5e9" />
              </div>
            </div>

            <div className="stat-row mt-3">
              <div className="icon-box blue-secondary"><Clock size={20} /></div>
              <div className="stat-details">
                <span className="stat-label">Active Time</span>
                <span className="stat-val blue-secondary">1h 38m</span>
                <ProgressBar value={98} max={120} color="#3b82f6" />
              </div>
            </div>

            <div className="stat-row mt-3">
              <div className="icon-box text-dark"><Heart size={20} /></div>
              <div className="stat-details">
                <span className="stat-label">Heart Rate</span>
                <span className="stat-val text-dark">{heartRate} BPM</span>
                <ProgressBar value={heartRate} max={180} color="#0f172a" />
              </div>
            </div>
          </div>

          <div className="goals-card panel">
            <h3>GOALS</h3>
            
            <div className="goal-row">
              <div className="goal-label-row">
                <span>Weight:</span>
                <span className="text-dark">68.2/67 kg</span>
              </div>
              <ProgressBar value={68.2} max={100} color="#3b82f6" />
            </div>

            <h3 className="mt-4" style={{ paddingTop: '1.5rem', borderTop: '1px solid rgba(0,0,0,0.05)' }}>RECOVERY & SLEEP</h3>
            
            <div className="goal-row">
              <div className="goal-label-row">
                <span>Sleep:</span>
                <span className="text-dark">7h 15m / 8h</span>
              </div>
              <ProgressBar value={7.25} max={8} color="#0ea5e9" />
            </div>

            <div className="goal-row mt-3">
              <div className="goal-label-row">
                <span>Recovery Score:</span>
                <span className="text-dark">82 / 100</span>
              </div>
              <ProgressBar value={82} max={100} color="#10b981" />
            </div>
          </div>
        </div>
        
      </div>
    </div>
  );
}

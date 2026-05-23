import React from 'react';
import { useLeaderboard } from '../hooks/useLeaderboard';
import { Trophy, Activity, Map as MapIcon, Swords } from 'lucide-react';
import './Leaderboard.css';

export default function Leaderboard() {
  const { data, loading, error, category, setCategory } = useLeaderboard();

  // Helper to get formatted value based on current category
  const getValue = (entry) => {
    switch (category) {
      case 'xp': return `${entry.value.toLocaleString()} XP`;
      case 'territories': return `${entry.value} Cells`;
      case 'distance': return `${entry.value.toFixed(1)} km`;
      case 'battles': return `${entry.value} Wins`;
      default: return entry.value;
    }
  };

  const topThree = data.slice(0, 3);
  const rest = data.slice(3);

  // Reorder top 3 for podium (2, 1, 3)
  const podiumData = [];
  if (topThree[1]) podiumData.push({ ...topThree[1], rank: 2 });
  if (topThree[0]) podiumData.push({ ...topThree[0], rank: 1 });
  if (topThree[2]) podiumData.push({ ...topThree[2], rank: 3 });

  return (
    <div className="leaderboard-page page-container">
      <div className="page-header text-center">
        <h1>Global Rankings</h1>
        <p className="text-secondary">Who rules the grid?</p>
      </div>

      <div className="category-tabs glass-panel">
        <button className={`tab-btn ${category === 'xp' ? 'active' : ''}`} onClick={() => setCategory('xp')}>
          <Trophy size={18} /> Overall
        </button>
        <button className={`tab-btn ${category === 'territories' ? 'active' : ''}`} onClick={() => setCategory('territories')}>
          <MapIcon size={18} /> Territories
        </button>
        <button className={`tab-btn ${category === 'distance' ? 'active' : ''}`} onClick={() => setCategory('distance')}>
          <Activity size={18} /> Distance
        </button>
        <button className={`tab-btn ${category === 'battles' ? 'active' : ''}`} onClick={() => setCategory('battles')}>
          <Swords size={18} /> Battles
        </button>
      </div>

      {loading ? (
        <div className="loading-spinner">Loading rankings...</div>
      ) : error ? (
        <div className="error-message">{error}</div>
      ) : (
        <div className="leaderboard-content">
          {/* Podium */}
          <div className="podium-container">
            {podiumData.map((entry) => (
              <div key={entry.user.id} className={`podium-spot rank-${entry.rank}`}>
                <div 
                  className="podium-avatar" 
                  style={{ 
                    backgroundColor: entry.user.avatar_color + '20', // 20 hex opacity
                    borderColor: entry.user.avatar_color,
                    boxShadow: `0 0 20px ${entry.user.avatar_color}40`
                  }}
                >
                  <span className="rank-badge" style={{ backgroundColor: entry.user.avatar_color }}>
                    #{entry.rank}
                  </span>
                  <div className="avatar-initial" style={{ color: entry.user.avatar_color }}>
                    {entry.user.username.substring(0, 2).toUpperCase()}
                  </div>
                </div>
                <div className="podium-info">
                  <h3 className="podium-name">{entry.user.username}</h3>
                  <p className="podium-value text-accent">{getValue(entry)}</p>
                </div>
                <div className="podium-pillar" style={{ 
                  height: entry.rank === 1 ? '120px' : entry.rank === 2 ? '90px' : '70px',
                  background: `linear-gradient(to top, var(--bg-tertiary), ${entry.user.avatar_color}30)`
                }}></div>
              </div>
            ))}
          </div>

          {/* List for the rest */}
          {rest.length > 0 && (
            <div className="leaderboard-list glass-panel">
              <table className="leaderboard-table">
                <thead>
                  <tr>
                    <th>Rank</th>
                    <th>Runner</th>
                    <th className="text-right">Score</th>
                  </tr>
                </thead>
                <tbody>
                  {rest.map((entry, index) => (
                    <tr key={entry.user.id}>
                      <td className="rank-col">#{index + 4}</td>
                      <td className="runner-col">
                        <div className="runner-cell-info">
                          <div className="mini-avatar" style={{ backgroundColor: entry.user.avatar_color }}>
                            {entry.user.username.charAt(0).toUpperCase()}
                          </div>
                          <span>{entry.user.username}</span>
                        </div>
                      </td>
                      <td className="score-col text-right text-accent">{getValue(entry)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

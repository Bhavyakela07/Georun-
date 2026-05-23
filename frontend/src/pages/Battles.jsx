import React, { useState } from 'react';
import { useBattles } from '../hooks/useBattles';
import { Swords, Map as MapIcon, History, AlertTriangle, Trophy } from 'lucide-react';
import './Battles.css';

export default function Battles() {
  const { activeBattles, battleHistory, loading, error, resolveBattle } = useBattles();
  const [resolvingId, setResolvingId] = useState(null);

  // Parse current user from JWT token
  const token = localStorage.getItem('token');
  let currentUserId = null;
  if (token) {
    try {
      const payload = JSON.parse(atob(token.split('.')[1]));
      currentUserId = payload.sub ? parseInt(payload.sub, 10) : null;
    } catch (e) {
      console.error("Failed to parse token", e);
    }
  }

  const handleMockResolve = async (battle) => {
    setResolvingId(battle.id);
    try {
      // If user is challenger, give them 5km, defender 2km. Vice versa.
      const isChallenger = battle.challenger_id === currentUserId;
      const challengerDist = isChallenger ? 5.0 : 2.0;
      const defenderDist = isChallenger ? 2.0 : 5.0;
      
      await resolveBattle(battle.id, challengerDist, defenderDist);
      alert('Battle resolved successfully! You won the territory.');
    } catch (err) {
      alert(`Failed to resolve: ${err}`);
    } finally {
      setResolvingId(null);
    }
  };

  if (!token) {
    return (
      <div className="page-container text-center">
        <h2>Authentication Required</h2>
        <p>Please log in to view your battles.</p>
      </div>
    );
  }

  return (
    <div className="battles-page page-container">
      <div className="page-header text-center">
        <h1>War Room</h1>
        <p className="text-secondary">Defend your turf. Conquer the grid.</p>
      </div>

      {error && <div className="error-message">{error}</div>}

      <div className="battles-layout">
        {/* Active Battles Section */}
        <section className="battles-section glass-panel">
          <div className="section-header">
            <Swords className="text-accent" size={24} />
            <h2>Active Conflicts</h2>
          </div>

          {loading && !activeBattles.length ? (
            <div className="loading-spinner">Loading battles...</div>
          ) : activeBattles.length === 0 ? (
            <div className="empty-state">
              <p>No active battles right now.</p>
              <p className="text-secondary text-sm mt-2">Head to the map and tap an enemy territory to challenge them!</p>
            </div>
          ) : (
            <div className="battle-cards">
              {activeBattles.map(battle => {
                const isChallenger = battle.challenger_id === currentUserId;
                const roleText = isChallenger ? 'You Challenged' : 'Defending Against';
                
                return (
                  <div key={battle.id} className={`battle-card ${isChallenger ? 'attacking' : 'defending'}`}>
                    <div className="battle-card-header">
                      <span className="battle-role badge">{roleText}</span>
                      <span className="battle-time text-sm">Started {new Date(battle.started_at).toLocaleDateString()}</span>
                    </div>
                    
                    <div className="battle-card-body">
                      <div className="battle-territory">
                        <MapIcon size={20} />
                        <code>{battle.territory_h3.substring(0, 8)}...</code>
                      </div>
                      <div className="battle-stats">
                        <div className="stat-block">
                          <span className="stat-label">Your Dist.</span>
                          <span className="stat-value">{isChallenger ? battle.challenger_distance : battle.defender_distance} km</span>
                        </div>
                        <div className="vs-badge">VS</div>
                        <div className="stat-block right">
                          <span className="stat-label">Enemy Dist.</span>
                          <span className="stat-value">{isChallenger ? battle.defender_distance : battle.challenger_distance} km</span>
                        </div>
                      </div>
                    </div>
                    
                    <div className="battle-card-footer">
                      <div className="alert-mock text-sm text-secondary">
                        <AlertTriangle size={14} className="icon-inline" /> 
                        <span>Demo: Use Mock Resolve to finish</span>
                      </div>
                      <button 
                        className="btn btn-primary btn-sm"
                        onClick={() => handleMockResolve(battle)}
                        disabled={resolvingId === battle.id}
                      >
                        {resolvingId === battle.id ? 'Resolving...' : 'Mock Resolve'}
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>

        {/* Battle History Section */}
        <section className="battles-section glass-panel">
          <div className="section-header">
            <History className="text-secondary" size={24} />
            <h2>History</h2>
          </div>

          {!battleHistory ? (
            <div className="loading-spinner">Loading history...</div>
          ) : battleHistory.battles.length === 0 ? (
            <div className="empty-state">No battle history.</div>
          ) : (
            <div className="history-list">
              <div className="history-summary mb-4 flex justify-around">
                <div className="stat-pill win">
                  <span className="text-xl font-bold">{battleHistory.wins}</span>
                  <span className="text-xs uppercase">Wins</span>
                </div>
                <div className="stat-pill loss">
                  <span className="text-xl font-bold">{battleHistory.losses}</span>
                  <span className="text-xs uppercase">Losses</span>
                </div>
              </div>
              
              {battleHistory.battles.map(battle => {
                const won = battle.winner_id === currentUserId;
                return (
                  <div key={battle.id} className={`history-item ${won ? 'win' : 'loss'}`}>
                    <div className="history-icon">
                      {won ? <Trophy size={18} /> : <Swords size={18} />}
                    </div>
                    <div className="history-details">
                      <div className="font-bold">{won ? 'Victory' : 'Defeat'}</div>
                      <div className="text-sm text-secondary text-mono">{battle.territory_h3.substring(0, 10)}</div>
                    </div>
                    <div className="history-date text-xs text-secondary">
                      {new Date(battle.resolved_at).toLocaleDateString()}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

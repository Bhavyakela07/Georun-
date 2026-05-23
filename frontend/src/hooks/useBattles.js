import { useState, useEffect, useCallback } from 'react';
import api from '../api';

export function useBattles() {
  const [activeBattles, setActiveBattles] = useState([]);
  const [battleHistory, setBattleHistory] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const fetchActiveBattles = useCallback(async () => {
    setLoading(true);
    try {
      const response = await api.get('/battles/active');
      setActiveBattles(response.data);
      setError(null);
    } catch (err) {
      console.error('Failed to fetch active battles', err);
      setError('Could not load active battles.');
    } finally {
      setLoading(false);
    }
  }, []);

  const fetchBattleHistory = useCallback(async () => {
    try {
      const response = await api.get('/battles/history?limit=10');
      setBattleHistory(response.data);
    } catch (err) {
      console.error('Failed to fetch battle history', err);
    }
  }, []);

  const challengeTerritory = async (territoryH3) => {
    try {
      const response = await api.post('/battles/challenge', { territory_h3: territoryH3 });
      await fetchActiveBattles();
      return response.data;
    } catch (err) {
      console.error('Failed to challenge territory', err);
      throw err.response?.data?.detail || 'Challenge failed';
    }
  };

  const resolveBattle = async (battleId, challengerDistance, defenderDistance) => {
    try {
      const response = await api.post(`/battles/${battleId}/resolve`, {
        challenger_distance: challengerDistance,
        defender_distance: defenderDistance
      });
      await fetchActiveBattles();
      await fetchBattleHistory();
      return response.data;
    } catch (err) {
      console.error('Failed to resolve battle', err);
      throw err.response?.data?.detail || 'Resolution failed';
    }
  };

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (token) {
      fetchActiveBattles();
      fetchBattleHistory();
    }
  }, [fetchActiveBattles, fetchBattleHistory]);

  return {
    activeBattles,
    battleHistory,
    loading,
    error,
    challengeTerritory,
    resolveBattle,
    refresh: () => {
      fetchActiveBattles();
      fetchBattleHistory();
    }
  };
}

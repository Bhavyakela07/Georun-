import { useState, useEffect, useCallback } from 'react';
import api from '../api';

export function useLeaderboard() {
  const [data, setData] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [category, setCategory] = useState('xp'); // 'xp', 'territories', 'distance', 'battles'

  const fetchLeaderboard = useCallback(async (cat) => {
    setLoading(true);
    setError(null);
    try {
      let endpoint = '';
      if (cat === 'xp') endpoint = '/leaderboard/overall';
      else if (cat === 'territories') endpoint = '/leaderboard/territories';
      else if (cat === 'distance') endpoint = '/leaderboard/distance';
      else if (cat === 'battles') endpoint = '/leaderboard/battles';
      
      const response = await api.get(endpoint);
      setData(response.data);
    } catch (err) {
      console.error('Failed to fetch leaderboard:', err);
      setError('Could not load leaderboard data.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchLeaderboard(category);
  }, [category, fetchLeaderboard]);

  return {
    data,
    loading,
    error,
    category,
    setCategory,
    refresh: () => fetchLeaderboard(category)
  };
}

import { useState, useCallback, useEffect } from 'react';
import api from '../api';

export function useTerritories() {
  const [territories, setTerritories] = useState({ type: 'FeatureCollection', features: [] });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const fetchTerritories = useCallback(async (bounds) => {
    if (!bounds) return;
    
    setLoading(true);
    setError(null);
    try {
      const response = await api.get('/territories', {
        params: {
          north: bounds.getNorth(),
          south: bounds.getSouth(),
          east: bounds.getEast(),
          west: bounds.getWest()
        }
      });
      setTerritories(response.data);
    } catch (err) {
      console.error(err);
      setError(err.message || 'Failed to load territories');
    } finally {
      setLoading(false);
    }
  }, []);

  return { territories, loading, error, fetchTerritories };
}

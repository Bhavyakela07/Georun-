import { useState, useEffect, useRef, useCallback } from 'react';
import api from '../api';

export function useGhostTracking() {
  const [ghostActive, setGhostActive] = useState(false);
  const [ghostData, setGhostData] = useState(null);
  const [ghostSessionId, setGhostSessionId] = useState(null);
  const [ghostError, setGhostError] = useState(null);
  const wsRef = useRef(null);

  // Listen for WebSocket ghost updates
  useEffect(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws`;
    
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);

        if (msg.type === 'ghost_location_update') {
          setGhostData(msg.data);
        }

        if (msg.type === 'ghost_finished') {
          setGhostData(msg.data);
          setGhostActive(false);
        }
      } catch (err) {
        console.error('Ghost WS parse error:', err);
      }
    };

    ws.onerror = () => {
      console.warn('Ghost WebSocket error');
    };

    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, []);

  // Check for existing active ghost on mount
  useEffect(() => {
    const checkExisting = async () => {
      try {
        const res = await api.get('/runs/ghost/active');
        if (res.data.active && res.data.ghost) {
          setGhostActive(true);
          setGhostSessionId(res.data.ghost.session_id);
          setGhostData(res.data.ghost);
        }
      } catch (err) {
        // Not logged in or no active ghost — that's fine
      }
    };
    checkExisting();
  }, []);

  const startGhostBattle = useCallback(async (latitude, longitude, difficulty = 'medium') => {
    setGhostError(null);
    try {
      const res = await api.post('/runs/ghost/start', {
        latitude,
        longitude,
        difficulty,
      });
      setGhostActive(true);
      setGhostSessionId(res.data.session_id);
      setGhostData({
        session_id: res.data.session_id,
        ghost_name: res.data.ghost_name,
        ghost_color: res.data.ghost_color,
        total_distance_km: 0,
        territories_captured: 0,
        breadcrumbs: [],
        current_position: { latitude, longitude },
        is_active: true,
      });
      return res.data;
    } catch (err) {
      const detail = err.response?.data?.detail || 'Failed to start ghost battle';
      setGhostError(detail);
      throw detail;
    }
  }, []);

  const stopGhostBattle = useCallback(async () => {
    if (!ghostSessionId) return;
    try {
      const res = await api.post(`/runs/ghost/${ghostSessionId}/stop`);
      setGhostActive(false);
      setGhostData(res.data);
      return res.data;
    } catch (err) {
      setGhostError('Failed to stop ghost');
      throw err;
    }
  }, [ghostSessionId]);

  return {
    ghostActive,
    ghostData,
    ghostSessionId,
    ghostError,
    startGhostBattle,
    stopGhostBattle,
  };
}

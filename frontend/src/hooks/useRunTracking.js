import { useState, useRef, useCallback } from 'react';
import api from '../api';

export function useRunTracking() {
  const [runStatus, setRunStatus] = useState('idle'); // 'idle', 'active'
  const [activeRunId, setActiveRunId] = useState(null);
  const [distanceKm, setDistanceKm] = useState(0);
  const [capturedTerritories, setCapturedTerritories] = useState(0);
  const [xpGained, setXpGained] = useState(0);
  const [routeCoordinates, setRouteCoordinates] = useState([]); // Array of [lng, lat]
  const [error, setError] = useState(null);
  
  const watcherRef = useRef(null);

  const startRun = useCallback(async () => {
    if (!navigator.geolocation) {
      setError("Geolocation is not supported by your browser");
      return;
    }

    setRunStatus('starting');
    setError(null);

    // Get initial position to start the run
    const startRunAPI = async (latitude, longitude) => {
      try {
        const response = await api.post('/runs/start', { latitude, longitude });
        
        setActiveRunId(response.data.id);
        setDistanceKm(0);
        setRouteCoordinates([[longitude, latitude]]);
        setRunStatus('active');
        
        // Start watching position
        watcherRef.current = navigator.geolocation.watchPosition(
          async (updatePos) => {
            const { latitude: lat, longitude: lng, accuracy, speed, altitude } = updatePos.coords;
            
            // Only log points with decent accuracy to avoid wild GPS jumps
            if (accuracy > 50) return;

            try {
              const pointRes = await api.post(`/runs/${response.data.id}/point`, {
                latitude: lat,
                longitude: lng,
                accuracy,
                speed,
                altitude
              });
              
              setDistanceKm(pointRes.data.distance_km);
              setRouteCoordinates(prev => [...prev, [lng, lat]]);

              // Track territory captures
              if (pointRes.data.territory_captured) {
                setCapturedTerritories(prev => prev + 1);
                setXpGained(prev => prev + (pointRes.data.xp_gained || 0));
              }
            } catch (err) {
              console.error("Failed to log GPS point", err);
            }
          },
          (err) => {
            console.error('GPS Watch Error:', err);
          },
          { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
        );
      } catch (err) {
        console.error("Failed to start run", err);
        setError("Could not start run. Check backend connection.");
        setRunStatus('idle');
      }
    };

    // Try to get actual position
    navigator.geolocation.getCurrentPosition((pos) => {
      startRunAPI(pos.coords.latitude, pos.coords.longitude);
    }, (err) => {
      console.warn("Location access denied or unavailable, using fallback coordinates.");
      // Fallback to Parul University demo center for testing
      startRunAPI(22.2887, 73.3634);
    }, { enableHighAccuracy: true, timeout: 5000 });
  }, []);

  const endRun = useCallback(async () => {
    if (!activeRunId) return;

    // Stop GPS watcher
    if (watcherRef.current !== null) {
      navigator.geolocation.clearWatch(watcherRef.current);
      watcherRef.current = null;
    }

    setRunStatus('ending');
    try {
      // Get final position
      navigator.geolocation.getCurrentPosition(async (pos) => {
        const { latitude, longitude } = pos.coords;
        await api.post(`/runs/${activeRunId}/end`, { latitude, longitude });
        resetRunState();
        window.location.href = '/fitness'; // Redirect to dashboard
      }, async () => {
        // Fallback if no final position
        await api.post(`/runs/${activeRunId}/end`, {});
        resetRunState();
        window.location.href = '/fitness';
      });
    } catch (err) {
      console.error("Failed to end run", err);
      setError("Could not end run. Check backend connection.");
      setRunStatus('active');
    }
  }, [activeRunId]);

  const resetRunState = () => {
    setActiveRunId(null);
    setRunStatus('idle');
    setDistanceKm(0);
    setCapturedTerritories(0);
    setXpGained(0);
    setRouteCoordinates([]);
  };

  return {
    runStatus,
    distanceKm,
    capturedTerritories,
    xpGained,
    routeCoordinates,
    error,
    startRun,
    endRun
  };
}

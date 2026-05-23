import React, { useEffect, useRef, useState } from 'react';
import maplibregl from 'maplibre-gl';
import { useTerritories } from '../hooks/useTerritories';
import { useRunTracking } from '../hooks/useRunTracking';
import { Play, Square, Navigation, Activity, Swords, MapPin, Footprints, Heart } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import './Map.css';

// Default to Parul University Vadodara (demo data center)
const DEFAULT_CENTER = [73.3634, 22.2887];

export default function MapView() {
  const mapContainer = useRef(null);
  const mapRef = useRef(null);
  const wsRef = useRef(null);
  const playerMarkerRef = useRef(null);
  const [mapLoaded, setMapLoaded] = useState(false);
  const [selectedTerritory, setSelectedTerritory] = useState(null);
  const [challenging, setChallenging] = useState(false);
  const { territories, fetchTerritories, loading: territoriesLoading } = useTerritories();
  const { runStatus, distanceKm, capturedTerritories, xpGained, routeCoordinates, error: runError, startRun, endRun } = useRunTracking();
  const navigate = useNavigate();

  // Parse current user
  const token = localStorage.getItem('token');
  let currentUserId = null;
  if (token) {
    try {
      const payload = JSON.parse(atob(token.split('.')[1]));
      currentUserId = payload.sub ? parseInt(payload.sub, 10) : null;
    } catch (e) { }
  }

  const handleStartRun = () => {
    const token = localStorage.getItem('token');
    if (!token) {
      navigate('/auth');
      return;
    }
    startRun();
  };

  // Initialize Map
  useEffect(() => {
    if (mapRef.current) return;

    const map = new maplibregl.Map({
      container: mapContainer.current,
      style: 'https://basemaps.cartocdn.com/gl/positron-gl-style/style.json',
      center: DEFAULT_CENTER,
      zoom: 14,
      pitch: 45,
      bearing: -17.6,
    });

    mapRef.current = map;
    map.addControl(new maplibregl.NavigationControl(), 'bottom-right');

    map.on('load', () => {
      setMapLoaded(true);

      // Territories source
      map.addSource('territories', {
        type: 'geojson',
        data: { type: 'FeatureCollection', features: [] }
      });

      // Territories fill
      map.addLayer({
        id: 'territories-fill',
        type: 'fill',
        source: 'territories',
        paint: {
          'fill-color': ['coalesce', ['get', 'owner_avatar_color'], 'rgba(148, 163, 184, 0.1)'],
          'fill-opacity': 0.4,
        }
      });

      // Territories outline
      map.addLayer({
        id: 'territories-line',
        type: 'line',
        source: 'territories',
        paint: {
          'line-color': ['coalesce', ['get', 'owner_avatar_color'], 'rgba(148, 163, 184, 0.5)'],
          'line-width': 2,
          'line-opacity': 0.8
        }
      });

      // 3D extrusion for claimed territories
      map.addLayer({
        id: 'territories-extrusion',
        type: 'fill-extrusion',
        source: 'territories',
        filter: ['has', 'owner_id'],
        paint: {
          'fill-extrusion-color': ['get', 'owner_avatar_color'],
          'fill-extrusion-height': ['*', ['get', 'defense_points'], 2],
          'fill-extrusion-base': 0,
          'fill-extrusion-opacity': 0.6
        }
      });

      // Territory clicks
      map.on('click', 'territories-extrusion', (e) => {
        if (e.features.length > 0) {
          setSelectedTerritory(e.features[0].properties);
        }
      });
      map.on('mouseenter', 'territories-extrusion', () => {
        map.getCanvas().style.cursor = 'pointer';
      });
      map.on('mouseleave', 'territories-extrusion', () => {
        map.getCanvas().style.cursor = '';
      });

      // ── Player Run Route (glowing trail) ──────────────────────────
      map.addSource('active-run-route', {
        type: 'geojson',
        data: {
          type: 'Feature',
          properties: {},
          geometry: { type: 'LineString', coordinates: [] }
        }
      });

      // Glow layer (outer)
      map.addLayer({
        id: 'run-line-glow',
        type: 'line',
        source: 'active-run-route',
        layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: {
          'line-color': '#00bfff',
          'line-width': 14,
          'line-opacity': 0.2,
          'line-blur': 8
        }
      });

      // Main trail
      map.addLayer({
        id: 'active-run-line',
        type: 'line',
        source: 'active-run-route',
        layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: {
          'line-color': '#00bfff',
          'line-width': 5,
          'line-opacity': 0.9,
          'line-blur': 0
        }
      });

      fetchTerritories(map.getBounds());
    });

    // Update territories when map moves
    map.on('moveend', () => {
      fetchTerritories(map.getBounds());
    });

    // WebSocket for real-time territory updates
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws`;
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === 'territory_captured') {
          fetchTerritories(map.getBounds());
        }
      } catch (err) {
        console.error('WebSocket message parsing error:', err);
      }
    };

    return () => {
      if (wsRef.current) wsRef.current.close();
      map.remove();
      mapRef.current = null;
    };
  }, [fetchTerritories]);

  // Update territory GeoJSON
  useEffect(() => {
    if (mapLoaded && mapRef.current) {
      const source = mapRef.current.getSource('territories');
      if (source) {
        source.setData(territories);
      }
    }
  }, [territories, mapLoaded]);

  // ── Update Player Run Trail + Animated Avatar ─────────────────────
  useEffect(() => {
    if (mapLoaded && mapRef.current) {
      const source = mapRef.current.getSource('active-run-route');
      if (source && routeCoordinates.length > 0) {
        source.setData({
          type: 'Feature',
          properties: {},
          geometry: {
            type: 'LineString',
            coordinates: routeCoordinates
          }
        });

        // Get the latest point
        const latestPoint = routeCoordinates[routeCoordinates.length - 1];

        // Create or update the animated player marker
        if (!playerMarkerRef.current) {
          const el = document.createElement('div');
          el.className = 'player-avatar-marker';
          el.innerHTML = `
            <div class="player-ring"></div>
            <div class="player-body">
              <div class="player-head"></div>
              <div class="player-torso"></div>
              <div class="player-legs">
                <div class="leg left"></div>
                <div class="leg right"></div>
              </div>
            </div>
            <div class="player-shadow"></div>
          `;
          playerMarkerRef.current = new maplibregl.Marker({ element: el })
            .setLngLat(latestPoint)
            .addTo(mapRef.current);
        } else {
          playerMarkerRef.current.setLngLat(latestPoint);
        }

        // Follow user
        mapRef.current.easeTo({ center: latestPoint });
      }
    }

    // Remove marker when run ends
    if (runStatus === 'idle' && playerMarkerRef.current) {
      playerMarkerRef.current.remove();
      playerMarkerRef.current = null;
    }
  }, [routeCoordinates, mapLoaded, runStatus]);

  const handleCenterUser = () => {
    if (navigator.geolocation && mapRef.current) {
      navigator.geolocation.getCurrentPosition(
        (position) => {
          mapRef.current.flyTo({
            center: [position.coords.longitude, position.coords.latitude],
            zoom: 14,
            duration: 2000
          });
        },
        (err) => {
          console.warn('Geolocation blocked or unavailable:', err);
          mapRef.current.flyTo({ center: DEFAULT_CENTER, zoom: 14 });
        }
      );
    }
  };

  const handleChallenge = async () => {
    if (!token) return navigate('/auth');
    setChallenging(true);
    try {
      const response = await fetch('/api/battles/challenge', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({ territory_h3: selectedTerritory.h3_index })
      });
      if (!response.ok) throw new Error('Challenge Failed');
      
      alert('Challenge Issued! Check the Battles tab.');
      setSelectedTerritory(null);
    } catch (err) {
      alert('Could not challenge this territory.');
    } finally {
      setChallenging(false);
    }
  };

  return (
    <div className="map-view-container">
      <div className="map-wrapper" ref={mapContainer}></div>

      {/* HUD Overlay */}
      <div className="map-hud">
        <div className="hud-top">
          {territoriesLoading && <div className="hud-loading badge">Syncing Grid...</div>}
          {runError && <div className="hud-error badge bg-red text-white">{runError}</div>}
        </div>
        
        {runStatus === 'active' ? (
          <div className="hud-active-run glass-panel">
            <div className="run-stats">
              <div className="stat">
                <span className="stat-label"><Footprints size={16} className="icon-inline" /> Distance</span>
                <span className="stat-value text-accent">{distanceKm.toFixed(2)} <small>km</small></span>
              </div>
              <div className="stat">
                <span className="stat-label"><MapPin size={16} className="icon-inline" /> Captured</span>
                <span className="stat-value">{capturedTerritories}</span>
              </div>
              <div className="stat">
                <span className="stat-label"><Activity size={16} className="icon-inline" /> Status</span>
                <span className="stat-value live-pulse">LIVE</span>
              </div>
            </div>
            <button className="btn btn-primary stop-run-btn" onClick={endRun}>
              <Square size={20} fill="currentColor" />
              <span>END RUN</span>
            </button>
          </div>
        ) : (
          <div className="hud-bottom-stack">
            {selectedTerritory && (
              <div className="selected-territory-card glass-panel">
                <div className="st-header">
                  <h3>Territory Info</h3>
                  <button className="close-btn" onClick={() => setSelectedTerritory(null)}>×</button>
                </div>
                <div className="st-body">
                  <div className="st-stat">
                    <span className="st-label">Owner</span>
                    <span className="st-value" style={{ color: selectedTerritory.owner_avatar_color }}>
                      {selectedTerritory.owner_username || 'Unclaimed'}
                    </span>
                  </div>
                  <div className="st-stat">
                    <span className="st-label">Defense Points</span>
                    <span className="st-value">{selectedTerritory.defense_points}</span>
                  </div>
                </div>
                {selectedTerritory.owner_id && selectedTerritory.owner_id !== currentUserId && (
                  <button 
                    className="btn btn-primary challenge-btn" 
                    onClick={handleChallenge}
                    disabled={challenging}
                  >
                    <Swords size={18} />
                    {challenging ? 'Challenging...' : 'CHALLENGE OWNER'}
                  </button>
                )}
              </div>
            )}
            
            <div className="hud-bottom">
              <button className="btn btn-secondary action-btn" onClick={handleCenterUser} title="Center on Me">
                <Navigation size={24} />
              </button>
              <button className="btn btn-primary start-run-btn" onClick={handleStartRun} disabled={runStatus === 'starting'}>
                <Play size={24} fill="currentColor" />
                <span>{runStatus === 'starting' ? 'STARTING...' : 'START RUN'}</span>
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

import { useState, useEffect, useCallback } from 'react';
import api from '../api';

export function useFitnessData() {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [summary, setSummary] = useState(null);
  const [paceTrend, setPaceTrend] = useState(null);
  const [trainingPlan, setTrainingPlan] = useState(null);
  const [runHistory, setRunHistory] = useState(null);
  const [territoryStats, setTerritoryStats] = useState(null);

  const fetchFitnessData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [summaryRes, paceRes, planRes, historyRes, territoryRes] = await Promise.allSettled([
        api.get('/fitness/summary'),
        api.get('/fitness/pace-trend'),
        api.get('/fitness/training-plan'),
        api.get('/runs/history'),
        api.get('/territories/stats'),
      ]);

      if (summaryRes.status === 'fulfilled') {
        setSummary(summaryRes.value.data);
      } else {
        throw new Error('Failed to fetch fitness summary');
      }

      if (paceRes.status === 'fulfilled') {
        setPaceTrend(paceRes.value.data);
      } else {
        // Safe fallback if user has no runs yet
        console.warn('Could not load pace trend:', paceRes.reason);
        setPaceTrend(null);
      }

      if (planRes.status === 'fulfilled') {
        setTrainingPlan(planRes.value.data);
      } else {
        console.warn('Could not load training plan:', planRes.reason);
        setTrainingPlan(null);
      }

      if (historyRes.status === 'fulfilled') {
        setRunHistory(historyRes.value.data.runs);
      } else {
        console.warn('Could not load run history:', historyRes.reason);
        setRunHistory([]);
      }

      if (territoryRes.status === 'fulfilled') {
        setTerritoryStats(territoryRes.value.data);
      } else {
        console.warn('Could not load territory stats:', territoryRes.reason);
        setTerritoryStats(null);
      }
    } catch (err) {
      console.error(err);
      setError(err.message || 'Error loading fitness data');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchFitnessData();
  }, [fetchFitnessData]);

  return { summary, paceTrend, trainingPlan, runHistory, territoryStats, loading, error, refetch: fetchFitnessData };
}

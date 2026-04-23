import { useState, useEffect, useCallback } from "react";
import type { TeamScore, TeamSolve } from "../types";

interface CTFdDataResult {
  scores: TeamScore[];
  solves: TeamSolve[];
  error: boolean;        // true only after 3 consecutive failures
  loading: boolean;
  lastUpdated: string;   // ISO timestamp of last successful fetch
}

async function fetchJson<T>(url: string, token: string): Promise<T> {
  const resp = await fetch(url, {
    headers: { "X-SAGE-Token": token },
  });
  if (!resp.ok) {
    throw new Error(`HTTP ${resp.status}: ${resp.statusText}`);
  }
  return resp.json() as Promise<T>;
}

/**
 * Polls the CTFd SAGE API for scoreboard and optional team solves.
 */
export function useCTFdData(
  ctfdUrl: string,
  apiToken: string,
  refreshInterval: number,
  teamId?: number,
): CTFdDataResult {
  const [scores, setScores] = useState<TeamScore[]>([]);
  const [solves, setSolves] = useState<TeamSolve[]>([]);
  const [consecutiveFailures, setConsecutiveFailures] = useState(0);
  const [loading, setLoading] = useState(true);
  const [lastUpdated, setLastUpdated] = useState('');

  const baseUrl = ctfdUrl.replace(/\/+$/, "");

  const fetchData = useCallback(async () => {
    try {
      const scoreData = await fetchJson<TeamScore[]>(
        `${baseUrl}/api/sage/scoreboard`,
        apiToken,
      );
      setScores(scoreData);

      if (teamId !== undefined) {
        const solveData = await fetchJson<TeamSolve[]>(
          `${baseUrl}/api/sage/teams/${teamId}/solves`,
          apiToken,
        );
        setSolves(solveData);
      }

      setConsecutiveFailures(0);
      setLastUpdated(new Date().toISOString());
    } catch {
      setConsecutiveFailures(prev => prev + 1);
    } finally {
      setLoading(false);
    }
  }, [baseUrl, apiToken, teamId]);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, Math.max(refreshInterval, 5) * 1000);
    return () => clearInterval(interval);
  }, [fetchData, refreshInterval]);

  return { scores, solves, error: consecutiveFailures >= 3, loading, lastUpdated };
}

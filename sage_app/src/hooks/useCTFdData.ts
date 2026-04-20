import { useState, useEffect, useCallback } from "react";
import type { TeamScore, TeamSolve } from "../types";

interface CTFdDataResult {
  scores: TeamScore[];
  solves: TeamSolve[];
  error: string | null;
  loading: boolean;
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
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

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

      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  }, [baseUrl, apiToken, teamId]);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, refreshInterval * 1000);
    return () => clearInterval(interval);
  }, [fetchData, refreshInterval]);

  return { scores, solves, error, loading };
}

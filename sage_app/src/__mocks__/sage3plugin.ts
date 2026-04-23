/**
 * Mock for @sage3/sageplugin — provides a stub SAGE3Plugin class
 * for development and testing outside the SAGE-3 runtime.
 */

import { useEffect, useState, useCallback } from "react";
import type { ScoreboardState } from "../types";

const DEFAULT_STATE: ScoreboardState = {
  ctfd_url: "http://localhost:8000",
  api_token: "dev-token",
  refresh_interval: 10,
  last_updated: "",
  mode: "global",
};

type StateListener = (state: ScoreboardState) => void;

let _state: ScoreboardState = { ...DEFAULT_STATE };
const _listeners: Set<StateListener> = new Set();

export function SAGE3Plugin() {
  return {
    getState: (): ScoreboardState => ({ ..._state }),
    setState: (partial: Partial<ScoreboardState>) => {
      _state = { ..._state, ...partial };
      _listeners.forEach((fn) => fn({ ..._state }));
    },
    subscribe: (fn: StateListener) => {
      _listeners.add(fn);
      return () => {
        _listeners.delete(fn);
      };
    },
  };
}

export function resetMockState() {
  _state = { ...DEFAULT_STATE };
  _listeners.clear();
}

export function useSAGE3State(): ScoreboardState {
  const [state, setState] = useState<ScoreboardState>(() => ({ ..._state }));

  useEffect(() => {
    const unsub = SAGE3Plugin().subscribe(setState);
    return unsub;
  }, []);

  return state;
}

export function useSAGE3Update(): (partial: Partial<ScoreboardState>) => void {
  return useCallback((partial: Partial<ScoreboardState>) => {
    SAGE3Plugin().setState(partial);
  }, []);
}

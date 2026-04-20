import { useSAGE3State } from "@sage3/sageplugin";
import type { ScoreboardState } from "../types";

/**
 * Hook wrapping SAGE3Plugin state subscription.
 * Returns the current ScoreboardState from the SAGE-3 runtime.
 */
export function useSagePlugin(): ScoreboardState {
  return useSAGE3State();
}

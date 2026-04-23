import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { useCTFdData } from "./useCTFdData";

describe("useCTFdData", () => {
  beforeEach(() => { vi.stubGlobal("fetch", vi.fn()); });
  afterEach(() => { vi.restoreAllMocks(); });

  it("fetches scoreboard on mount", async () => {
    const mockScores = [{ rank: 1, team_id: 1, name: "Team A", score: 100, solves: 2 }];
    vi.mocked(fetch).mockResolvedValueOnce({
      ok: true, json: async () => mockScores,
    } as Response);

    const { result } = renderHook(() => useCTFdData("http://ctfd.test", "token", 60));
    await waitFor(() => expect(result.current.loading).toBe(false));
    expect(result.current.scores).toEqual(mockScores);
    expect(result.current.error).toBeNull();
  });

  it("sends X-SAGE-Token header", async () => {
    vi.mocked(fetch).mockResolvedValue({ ok: true, json: async () => [] } as Response);
    renderHook(() => useCTFdData("http://ctfd.test", "my-token", 60));
    await waitFor(() => expect(fetch).toHaveBeenCalled());
    const [url, opts] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit];
    expect(url).toContain("/api/sage/scoreboard");
    expect((opts.headers as Record<string, string>)["X-SAGE-Token"]).toBe("my-token");
  });

  it("sets error on fetch failure", async () => {
    vi.mocked(fetch).mockRejectedValue(new Error("network error"));
    const { result } = renderHook(() => useCTFdData("http://ctfd.test", "token", 60));
    await waitFor(() => expect(result.current.loading).toBe(false));
    expect(result.current.error).toBeTruthy();
  });

  it("fetches team solves when teamId provided", async () => {
    const mockSolves = [{ challenge: "Web 100", category: "web", value: 100, user: "alice", date: null }];
    vi.mocked(fetch)
      .mockResolvedValueOnce({ ok: true, json: async () => [] } as Response)         // scoreboard
      .mockResolvedValueOnce({ ok: true, json: async () => mockSolves } as Response); // solves
    const { result } = renderHook(() => useCTFdData("http://ctfd.test", "token", 60, 5));
    await waitFor(() => expect(result.current.loading).toBe(false));
    expect(result.current.solves).toEqual(mockSolves);
  });
});

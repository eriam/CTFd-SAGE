import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { act } from "@testing-library/react";
import { App } from "./App";
import { SAGE3Plugin, resetMockState } from "@sage3/sageplugin";

describe("App", () => {
  beforeEach(() => {
    resetMockState();
    SAGE3Plugin().setState({ ctfd_url: "http://ctfd.test", api_token: "tok", refresh_interval: 60, mode: "global" });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => [] }));
  });
  afterEach(() => { vi.restoreAllMocks(); });

  it("renders scoreboard title", async () => {
    await act(async () => { render(<App />); });
    expect(screen.getByText(/scoreboard/i)).toBeDefined();
  });

  it("shows error banner after 3 consecutive failures", async () => {
    vi.useFakeTimers();
    SAGE3Plugin().setState({
      ctfd_url: "http://ctfd.test", api_token: "tok",
      refresh_interval: 5, mode: "global"
    });
    vi.mocked(fetch).mockRejectedValue(new Error("network"));

    render(<App />);

    // First fetch fires on mount
    await vi.waitFor(() => expect(fetch).toHaveBeenCalled());
    // Advance timer to trigger 2nd and 3rd fetch failures
    await vi.advanceTimersByTimeAsync(5000);
    await vi.advanceTimersByTimeAsync(5000);

    await vi.waitFor(() => {
      const banner = screen.queryByText(/unavailable/i);
      expect(banner).not.toBeNull();
    });
    vi.useRealTimers();
  });

  it("shows loading initially", () => {
    vi.mocked(fetch).mockImplementation(() => new Promise(() => {})); // never resolves
    render(<App />);
    expect(screen.getByText(/loading/i)).toBeDefined();
  });
});

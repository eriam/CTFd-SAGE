import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { act } from "@testing-library/react";
import { App } from "./App";
import { SAGE3Plugin } from "@sage3/sageplugin";

describe("App", () => {
  beforeEach(() => {
    SAGE3Plugin().setState({ ctfd_url: "http://ctfd.test", api_token: "tok", refresh_interval: 60, mode: "global" });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => [] }));
  });
  afterEach(() => { vi.restoreAllMocks(); });

  it("renders scoreboard title", async () => {
    await act(async () => { render(<App />); });
    expect(screen.getByText(/scoreboard/i)).toBeDefined();
  });

  it("shows error banner after 3 consecutive failures", async () => {
    // Set very fast refresh to trigger failures quickly
    SAGE3Plugin().setState({
      ctfd_url: "http://ctfd.test", api_token: "tok",
      refresh_interval: 0.01, mode: "global"
    });
    vi.mocked(fetch).mockRejectedValue(new Error("network"));

    render(<App />);

    await waitFor(
      () => {
        const banner = screen.queryByText(/indisponible/i);
        expect(banner).not.toBeNull();
      },
      { timeout: 5000 }
    );
  });

  it("shows loading initially", () => {
    vi.mocked(fetch).mockImplementation(() => new Promise(() => {})); // never resolves
    render(<App />);
    expect(screen.getByText(/loading/i)).toBeDefined();
  });
});

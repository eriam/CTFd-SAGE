import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { act } from "@testing-library/react";
import { App } from "./App";
import { SAGE3Plugin } from "@sage3/sageplugin";

describe("App", () => {
  beforeEach(() => {
    SAGE3Plugin().setState({ ctfd_url: "http://ctfd.test", api_token: "tok", refresh_interval: 60, mode: "scoreboard" });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => [] }));
  });
  afterEach(() => { vi.restoreAllMocks(); });

  it("renders scoreboard title", async () => {
    await act(async () => { render(<App />); });
    expect(screen.getByText(/scoreboard/i)).toBeDefined();
  });

  it("shows error message on fetch failure", async () => {
    vi.mocked(fetch).mockRejectedValue(new Error("network"));
    await act(async () => { render(<App />); });
    await waitFor(() => expect(screen.queryByText(/network/i)).toBeDefined());
  });

  it("shows loading initially", () => {
    vi.mocked(fetch).mockImplementation(() => new Promise(() => {})); // never resolves
    render(<App />);
    expect(screen.getByText(/loading/i)).toBeDefined();
  });
});

import { describe, it, expect, beforeEach } from "vitest";
import { renderHook, act } from "@testing-library/react";
import { useSagePlugin } from "./useSagePlugin";
import { SAGE3Plugin } from "@sage3/sageplugin";

describe("useSagePlugin", () => {
  beforeEach(() => {
    // Reset to default state
    SAGE3Plugin().setState({ ctfd_url: "http://localhost:8000", api_token: "dev-token", refresh_interval: 10, mode: "scoreboard" });
  });

  it("returns default state", () => {
    const { result } = renderHook(() => useSagePlugin());
    expect(result.current.ctfd_url).toBe("http://localhost:8000");
    expect(result.current.mode).toBe("scoreboard");
  });

  it("reflects state updates", async () => {
    const { result } = renderHook(() => useSagePlugin());
    act(() => {
      SAGE3Plugin().setState({ ctfd_url: "https://ctf.example.com" });
    });
    expect(result.current.ctfd_url).toBe("https://ctf.example.com");
  });
});

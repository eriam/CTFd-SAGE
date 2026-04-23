import { describe, it, expect, beforeEach } from "vitest";
import { renderHook, act } from "@testing-library/react";
import { useSagePlugin } from "./useSagePlugin";
import { SAGE3Plugin, resetMockState } from "@sage3/sageplugin";

describe("useSagePlugin", () => {
  beforeEach(() => {
    resetMockState();
  });

  it("returns default state", () => {
    const { result } = renderHook(() => useSagePlugin());
    expect(result.current.ctfd_url).toBe("http://localhost:8000");
    expect(result.current.mode).toBe("global");
  });

  it("reflects state updates", async () => {
    const { result } = renderHook(() => useSagePlugin());
    act(() => {
      SAGE3Plugin().setState({ ctfd_url: "https://ctf.example.com" });
    });
    expect(result.current.ctfd_url).toBe("https://ctf.example.com");
  });
});

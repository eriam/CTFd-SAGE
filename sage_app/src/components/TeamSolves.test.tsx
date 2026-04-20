import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { TeamSolves } from "./TeamSolves";
import type { TeamSolve } from "../types";

describe("TeamSolves", () => {
  const mockSolves: TeamSolve[] = [
    {
      challenge: "Web Shell",
      category: "forensics",
      value: 200,
      user: "alice",
      date: "2026-04-18T10:00:00",
    },
    {
      challenge: "Buffer Overflow",
      category: "pwn",
      value: 500,
      user: "bob",
      date: "2026-04-18T11:30:00",
    },
  ];

  it("renders solve items", () => {
    render(<TeamSolves solves={mockSolves} />);
    expect(screen.getByText("Web Shell")).toBeDefined();
    expect(screen.getByText("Buffer Overflow")).toBeDefined();
  });

  it("shows points", () => {
    render(<TeamSolves solves={mockSolves} />);
    expect(screen.getByText("200pts")).toBeDefined();
    expect(screen.getByText("500pts")).toBeDefined();
  });

  it("shows solver names", () => {
    render(<TeamSolves solves={mockSolves} />);
    expect(screen.getByText(/alice/)).toBeDefined();
    expect(screen.getByText(/bob/)).toBeDefined();
  });

  it("shows empty message when no solves", () => {
    render(<TeamSolves solves={[]} />);
    expect(screen.getByText("No solves yet")).toBeDefined();
  });

  it("renders container element", () => {
    render(<TeamSolves solves={mockSolves} />);
    expect(screen.getByTestId("team-solves")).toBeDefined();
  });
});

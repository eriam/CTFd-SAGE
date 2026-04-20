import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { Scoreboard } from "./Scoreboard";
import type { TeamScore } from "../types";

describe("Scoreboard", () => {
  const mockScores: TeamScore[] = [
    { rank: 1, team_id: 1, name: "Alpha", score: 500, solves: 5 },
    { rank: 2, team_id: 2, name: "Beta", score: 300, solves: 3 },
  ];

  it("renders team rows", () => {
    render(<Scoreboard scores={mockScores} />);
    expect(screen.getByText("Alpha")).toBeDefined();
    expect(screen.getByText("Beta")).toBeDefined();
    expect(screen.getByText("500")).toBeDefined();
    expect(screen.getByText("300")).toBeDefined();
  });

  it("shows rank numbers", () => {
    render(<Scoreboard scores={mockScores} />);
    expect(screen.getByText("1")).toBeDefined();
    expect(screen.getByText("2")).toBeDefined();
  });

  it("shows empty message when no teams", () => {
    render(<Scoreboard scores={[]} />);
    expect(screen.getByText("No teams yet")).toBeDefined();
  });

  it("renders a table element", () => {
    render(<Scoreboard scores={mockScores} />);
    expect(screen.getByTestId("scoreboard-table")).toBeDefined();
  });
});

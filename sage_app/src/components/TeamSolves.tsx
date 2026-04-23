import type { TeamSolve } from "../types";

interface TeamSolvesProps {
  solves: TeamSolve[];
}

const styles = {
  container: {
    fontFamily: "'Courier New', monospace",
    color: "#00ff41",
    backgroundColor: "#0a0a0a",
    padding: "16px",
  },
  title: {
    fontSize: "18px",
    marginBottom: "12px",
    borderBottom: "1px solid #1a3a1a",
    paddingBottom: "8px",
  },
  item: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    padding: "8px 0",
    borderBottom: "1px solid #0d1a0d",
  },
  check: {
    color: "#00ff41",
    marginRight: "8px",
  },
  points: {
    color: "#ff6600",
    fontWeight: "bold" as const,
    minWidth: "60px",
    textAlign: "right" as const,
  },
  category: {
    color: "#666",
    fontSize: "12px",
  },
  solver: {
    color: "#66ccff",
    fontSize: "12px",
  },
};

export function TeamSolves({ solves }: TeamSolvesProps) {
  if (solves.length === 0) {
    return <div style={{ color: "#666", textAlign: "center", padding: "20px" }}>No solves yet</div>;
  }

  return (
    <div style={styles.container} data-testid="team-solves">
      <div style={styles.title}>Recent Solves</div>
      {solves.map((solve, i) => (
        <div key={`${solve.challenge}-${solve.date ?? i}`} style={styles.item}>
          <div>
            <span style={styles.check}>&#10003;</span>
            <span>{solve.challenge}</span>
            <span style={styles.category}> [{solve.category}]</span>
            <span style={styles.solver}> — {solve.user}</span>
          </div>
          <div style={styles.points}>{solve.value}pts</div>
        </div>
      ))}
    </div>
  );
}

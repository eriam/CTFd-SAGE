import type { TeamScore } from "../types";

interface ScoreboardProps {
  scores: TeamScore[];
}

const styles = {
  table: {
    width: "100%",
    borderCollapse: "collapse" as const,
    fontFamily: "'Courier New', monospace",
    color: "#00ff41",
    backgroundColor: "#0a0a0a",
  },
  th: {
    padding: "12px 16px",
    borderBottom: "2px solid #00ff41",
    textAlign: "left" as const,
    fontSize: "14px",
    textTransform: "uppercase" as const,
    letterSpacing: "1px",
  },
  td: {
    padding: "10px 16px",
    borderBottom: "1px solid #1a3a1a",
    fontSize: "16px",
  },
  rank: {
    fontWeight: "bold" as const,
    color: "#ffcc00",
    width: "60px",
  },
  score: {
    fontWeight: "bold" as const,
    color: "#ff6600",
    textAlign: "right" as const,
  },
  solves: {
    textAlign: "right" as const,
    color: "#66ccff",
  },
};

export function Scoreboard({ scores }: ScoreboardProps) {
  if (scores.length === 0) {
    return <div style={{ color: "#666", textAlign: "center", padding: "20px" }}>No teams yet</div>;
  }

  return (
    <table style={styles.table} data-testid="scoreboard-table">
      <thead>
        <tr>
          <th style={styles.th}>#</th>
          <th style={styles.th}>Team</th>
          <th style={{ ...styles.th, textAlign: "right" }}>Score</th>
          <th style={{ ...styles.th, textAlign: "right" }}>Solves</th>
        </tr>
      </thead>
      <tbody>
        {scores.map((team) => (
          <tr key={team.team_id}>
            <td style={{ ...styles.td, ...styles.rank }}>{team.rank}</td>
            <td style={styles.td}>{team.name}</td>
            <td style={{ ...styles.td, ...styles.score }}>{team.score}</td>
            <td style={{ ...styles.td, ...styles.solves }}>{team.solves}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

import { useEffect } from "react";
import { useSAGE3Update } from "@sage3/sageplugin";
import { useSagePlugin } from "./hooks/useSagePlugin";
import { useCTFdData } from "./hooks/useCTFdData";
import { Scoreboard } from "./components/Scoreboard";
import { TeamSolves } from "./components/TeamSolves";

const containerStyle = {
  backgroundColor: "#0a0a0a",
  minHeight: "100vh",
  padding: "20px",
  fontFamily: "'Courier New', monospace",
};

const headerStyle = {
  color: "#00ff41",
  fontSize: "24px",
  marginBottom: "20px",
  textAlign: "center" as const,
  letterSpacing: "2px",
};

const errorStyle = {
  backgroundColor: "#3a0000",
  color: "#ff4444",
  padding: "12px",
  borderRadius: "4px",
  marginBottom: "16px",
  textAlign: "center" as const,
};

export function App() {
  const state = useSagePlugin();
  const updateState = useSAGE3Update();
  const { scores, solves, error, loading, lastUpdated } = useCTFdData(
    state.ctfd_url,
    state.api_token,
    state.refresh_interval,
    state.mode === "team" ? state.team_id : undefined,
  );

  useEffect(() => {
    if (lastUpdated) {
      updateState({ last_updated: lastUpdated });
    }
  }, [lastUpdated]);

  return (
    <div style={containerStyle}>
      <div style={headerStyle}>CTF SCOREBOARD</div>

      {error && (
        <div style={errorStyle}>Connexion CTFd indisponible — tentative de reconnexion...</div>
      )}

      {loading ? (
        <div style={{ color: "#666", textAlign: "center" }}>Loading...</div>
      ) : (
        <>
          <Scoreboard scores={scores} />
          {state.mode === "team" && state.team_id && (
            <div style={{ marginTop: "20px" }}>
              <TeamSolves solves={solves} />
            </div>
          )}
        </>
      )}
    </div>
  );
}

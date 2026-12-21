import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

import { fetchHealth, healthLabel, type Health } from "./health";

function App() {
  const [health, setHealth] = useState<Health | null | undefined>(undefined);

  useEffect(() => {
    fetchHealth().then(setHealth);
  }, []);

  return (
    <main style={{ fontFamily: "system-ui, sans-serif", maxWidth: 640, margin: "4rem auto" }}>
      <h1>
        Flamme <span style={{ color: "#d81e05" }}>Rouge</span>
      </h1>
      <p>Run, publish and follow bicycle races.</p>
      <p role="status">{health === undefined ? "Checking…" : healthLabel(health)}</p>
      <p>
        <a href="/api/docs">API docs</a>
      </p>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);

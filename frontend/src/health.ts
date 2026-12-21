export type Health = { api: string; database: string };

/** One line for the start page: what is up and what is not. */
export function healthLabel(health: Health | null): string {
  if (health === null) return "API unreachable";
  const database = health.database === "ok" ? "database ok" : "database unavailable";
  return `API ${health.api} · ${database}`;
}

export async function fetchHealth(): Promise<Health | null> {
  try {
    const response = await fetch("/api/v1/health");
    return (await response.json()) as Health;
  } catch {
    return null;
  }
}

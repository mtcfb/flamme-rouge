/** Race times are integer milliseconds; pages show whole seconds, as results do. */

function hms(totalSeconds: number): string {
  const h = Math.floor(totalSeconds / 3600);
  const m = Math.floor((totalSeconds % 3600) / 60);
  const s = totalSeconds % 60;
  const mm = String(m).padStart(2, "0");
  const ss = String(s).padStart(2, "0");
  return h > 0 ? `${h}:${mm}:${ss}` : `${m}:${ss}`;
}

/** 15_127_310 → "4:12:07". Always with hours, as on a result sheet. */
export function formatTime(ms: number | null | undefined): string {
  if (ms === null || ms === undefined) return "–";
  const total = Math.floor(ms / 1000);
  const h = Math.floor(total / 3600);
  const rest = hms(total % 3600).padStart(5, "0");
  return `${h}:${rest}`;
}

/** 0 → "s.t." (same time); 2_000 → "+0:02"; 3_723_000 → "+1:02:03". */
export function formatGap(ms: number | null | undefined): string {
  if (ms === null || ms === undefined) return "";
  const total = Math.floor(ms / 1000);
  if (total === 0) return "s.t.";
  return `+${hms(total)}`;
}

/** Elapsed time with milliseconds, the way the desk enters it: "4:12:07.310". */
export function formatClock(ms: number | null | undefined): string {
  if (ms === null || ms === undefined) return "";
  const rest = ms % 1000;
  return rest ? `${formatTime(ms)}.${String(rest).padStart(3, "0")}` : formatTime(ms);
}

export function formatDate(iso: string): string {
  return new Date(`${iso}T12:00:00`).toLocaleDateString("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
}

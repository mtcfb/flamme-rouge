import type { EditionStatus, StageStatus } from "../api/types";

const LABELS: Record<StageStatus | EditionStatus, string> = {
  SCHEDULED: "Scheduled",
  LIVE: "Live",
  PROVISIONAL: "Provisional",
  OFFICIAL: "Official",
  UNDER_REVIEW: "Under review",
  CANCELLED: "Cancelled",
  DRAFT: "Draft",
  READY: "Upcoming",
  ACTIVE: "Racing",
  COMPLETED: "Completed",
};

/** Status in words, never by colour alone. */
export function StatusBadge({ status }: { status: StageStatus | EditionStatus }) {
  return (
    <span className={`badge badge-${status.toLowerCase()}`}>
      {status === "LIVE" && <span className="dot" aria-hidden="true" />}
      {LABELS[status] ?? status}
    </span>
  );
}

export function statusLabel(status: StageStatus | EditionStatus): string {
  return LABELS[status] ?? status;
}

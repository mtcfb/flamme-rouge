import type { Change, Checkpoint, Decision, Outcome, StageStatus, StageType } from "../../api/types";

export type DeskEvent = {
  seq: number;
  kind: string;
  bibs: number[];
  payload: Record<string, unknown>;
  reason: string | null;
  correction_id: string | null;
  author_name: string | null;
  author_role: string | null;
  created_at: string | null;
  voided: boolean;
};

export type DeskCheck = {
  key: string;
  kind: "TIME_LIMIT" | "FINAL_KM" | "UNACCOUNTED" | "DECISION_STALE";
  entry_ids: number[];
  bibs: number[];
  facts: Record<string, unknown>;
  open: boolean;
  suggestion: string | null;
};

export type Allowed = {
  start: boolean;
  record: boolean;
  correct: boolean;
  decide: boolean;
  close: boolean;
  publish: boolean;
  cancel: boolean;
};

export type Console = {
  stage: {
    id: number;
    number: number;
    date: string;
    start_place: string;
    finish_place: string;
    stage_type: StageType;
    distance_km: number;
    summit_finish: boolean;
    protected_km: number;
    checkpoints: (Checkpoint & { bonus: boolean })[];
    status: StageStatus;
    cancel_reason: string | null;
  };
  edition_id: number;
  status: StageStatus;
  version: number | null;
  last_event_seq: number;
  public_version: number | null;
  public_status: StageStatus;
  events: DeskEvent[];
  checks: DeskCheck[];
  starters: number[];
  outcome: Outcome | null;
  allowed: Allowed;
  simulation: { running: boolean; steps?: number; done?: number };
};

export type PublishPreview = {
  stage_id: number;
  status: StageStatus;
  version: number | null;
  open_checks: DeskCheck[];
  decisions: Decision[];
  out: { bib: number; status: string }[];
  changes: Change[];
  later_stages: { stage_id: number; number: number; effect: "REISSUE" | "RECALCULATE" }[];
};

/** An event as the API takes it: riders by bib, times as text. */
export type EventBody = {
  kind: string;
  bibs: number[];
  place?: number;
  time?: string;
  checkpoint_id?: number;
  status?: string;
  incident?: string;
  km?: number;
  check_key?: string;
  answer?: string;
  facts?: Record<string, unknown>;
  group_of_bib?: number;
  penalty?: string;
  amount?: number;
};

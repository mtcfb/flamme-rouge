/** The shapes the API returns (backend/app/services/public.py, api/*.py). */

export type StageType = "FLAT" | "HILLY" | "MOUNTAIN" | "ITT";
export type StageStatus =
  | "SCHEDULED"
  | "LIVE"
  | "PROVISIONAL"
  | "OFFICIAL"
  | "UNDER_REVIEW"
  | "CANCELLED";
export type EditionStatus = "DRAFT" | "READY" | "ACTIVE" | "COMPLETED";
export type RaceKind = "STAGE_RACE" | "ONE_DAY";
export type Role = "ORGANISER" | "TIMEKEEPER" | "JURY";

export type Who = { bib: number | null; name: string | null; team: string | null };

export type CalendarEntry = {
  id: number;
  year: number;
  status: EditionStatus;
  race: { name: string; country: string; kind: RaceKind };
  first_date: string | null;
  last_date: string | null;
  stages: number;
  live: boolean;
};

export type StageHeader = {
  stage_id: number;
  number: number;
  date: string;
  start_place: string;
  finish_place: string;
  stage_type: StageType;
  distance_km: number;
  status: StageStatus;
  version: number | null;
  official: boolean;
  cancel_reason: string | null;
};

export type EditionPage = {
  id: number;
  year: number;
  status: EditionStatus;
  race: { name: string; country: string; kind: RaceKind };
  stages: (StageHeader & { winner: Who | null })[];
  jerseys: Record<string, Who>;
  start_list: { bib: number; name: string; nationality: string; birth_year: number; team: string }[];
};

export type Checkpoint = {
  id: number;
  kind: "SPRINT" | "CLIMB";
  name: string;
  km: number;
  category: string | null;
};

export type StagePage = StageHeader & {
  edition_id: number;
  race: { name: string; kind: RaceKind; year: number };
  edition_stages: { stage_id: number; number: number; status: StageStatus }[];
  checkpoints: Checkpoint[];
  notice: { under_review_stage_numbers: number[] };
  bulletins: number[];
  live?: {
    finishers: (Who & { raw_place: number | null; time_ms: number | null })[];
    out: (Who & { status: string })[];
    passages: Record<string, Who[]>;
  };
};

export type ResultRow = Who & {
  place: number | null;
  status: string;
  time_ms: number | null;
  gap_ms: number | null;
  bonus_s: number;
  points: number;
  mountain_points: number;
};

export type Standing = Who & { rank: number; value: number; gap: number };
export type TeamStanding = { rank: number; team: string | null; value: number; gap: number };

export type Outcome = {
  result: ResultRow[];
  gc: Standing[];
  points: Standing[];
  mountains: Standing[];
  youth: Standing[];
  team_day: TeamStanding[];
  team_gc: TeamStanding[];
  jerseys: Record<string, Who>;
};

export type Standings = StageHeader & Outcome & { latest_public_version: number };

export type Change = {
  correction_id: string;
  stage_number: number;
  reason: string | null;
  role: string | null;
  at: string | null;
  voided: number[];
  added: { seq: number; kind: string; bibs: number[]; payload: Record<string, unknown> }[];
};

export type ChangesPage = StageHeader & {
  bulletins: { number: number; version: number; published_at: string; changes: Change[] }[];
};

export type Decision = {
  seq: number;
  kind: string;
  bibs: number[];
  payload: Record<string, unknown>;
  reason: string | null;
};

export type BulletinPage = StageHeader &
  Outcome & {
    /** The bulletin's number; the stage's is stage_number. */
    number: number;
    stage_number: number;
    published_by: string;
    published_at: string;
    decisions: Decision[];
    changes: Change[];
  };

export type Membership = { organisation_id: number; organisation_name: string; role: Role };
export type User = { id: number; display_name: string; memberships: Membership[] };

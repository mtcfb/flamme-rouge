import type { EditionStatus, StageStatus, StageType } from "../../api/types";

export type CheckpointSpec = {
  kind: "SPRINT" | "CLIMB";
  name: string;
  km: number;
  category: string | null;
  bonus: boolean;
};

export type StageSpec = {
  number: number;
  date: string;
  start_place: string;
  finish_place: string;
  stage_type: StageType;
  distance_km: number;
  summit_finish: boolean;
  protected_km: number;
  protected_approval_ref: string | null;
  checkpoints: CheckpointSpec[];
};

export type SetupPage = {
  id: number;
  year: number;
  status: EditionStatus;
  next_step: string | null;
  race: { id: number; name: string; country: string; kind: "STAGE_RACE" | "ONE_DAY" };
  settings: Record<string, unknown>;
  missing_for_ready: string[];
  stages: (StageSpec & { id: number; status: StageStatus })[];
  entries: { entry_id: number; bib: number; name: string; nationality: string; birth_date: string; team: string }[];
};

export type PreviewRow = {
  row: number;
  bib: number | null;
  name: string | null;
  nationality: string | null;
  birth_date: string | null;
  team: string | null;
  error: string | null;
};

export type StartListPreview = { rows: PreviewRow[]; valid: boolean };

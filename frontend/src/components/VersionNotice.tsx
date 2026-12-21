import { Link } from "react-router-dom";

/** Tells the public that a result they read is being reviewed, and what they see meanwhile. */
export function VersionNotice({
  stageNumbers,
  thisStage,
  version,
  stageIds,
}: {
  stageNumbers: number[];
  thisStage: number;
  version: number | null;
  stageIds: Record<number, number>;
}) {
  if (stageNumbers.length === 0) return null;
  const self = stageNumbers.includes(thisStage);
  const earlier = stageNumbers.filter((n) => n !== thisStage);
  return (
    <div className="notice" role="status">
      <strong>Under review.</strong>{" "}
      {self && (
        <>
          The jury is reviewing a correction to this stage. You see the last published result
          {version ? ` (version ${version})` : ""} until the new one is published.{" "}
        </>
      )}
      {earlier.length > 0 && (
        <>
          A correction to{" "}
          {earlier.map((n, i) => (
            <span key={n}>
              {i > 0 && ", "}
              <Link to={`/stages/${stageIds[n]}`}>stage {n}</Link>
            </span>
          ))}{" "}
          is under review; the standings here may change when it is published.
        </>
      )}
    </div>
  );
}

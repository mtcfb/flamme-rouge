import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { apiGet } from "../api/client";
import type { CalendarEntry, EditionPage, StageHeader, Who } from "../api/types";
import { ErrorBox, Loading } from "../components/Layout";
import { StatusBadge } from "../components/StatusBadge";
import { formatDate } from "../lib/time";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function dayMonth(iso: string | null): { day: string; month: string } {
  if (!iso) return { day: "–", month: "" };
  const [, m, d] = iso.split("-");
  return { day: String(Number(d)), month: MONTHS[Number(m) - 1] };
}

/** The red kite that hangs over the last kilometre of every race, drawn once. */
function Flamme() {
  return (
    <svg className="flamme" viewBox="0 0 64 80" aria-hidden="true">
      <path d="M32 4 L58 70 L6 70 Z" fill="none" stroke="currentColor" strokeWidth="5" strokeLinejoin="round" />
      <path d="M32 24 L46 62 L18 62 Z" fill="currentColor" opacity="0.35" />
    </svg>
  );
}

/** Ridges, a road and a small peloton of dots riding along it. Decoration only. */
function HeroArt() {
  return (
    <svg className="hero-art" viewBox="0 0 1200 420" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
      <defs>
        <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#0b1220" />
          <stop offset="0.7" stopColor="#3b1018" />
          <stop offset="1" stopColor="#7f1d1d" />
        </linearGradient>
        <path id="road" d="M-20 400 C 200 330, 330 380, 520 300 S 820 250, 1000 170 S 1160 120, 1240 90" />
        {/* A racing cyclist on a bike, about 24 units wide, drawn once and reused. */}
        <symbol id="bike" overflow="visible">
          <g fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
            <circle cx="-9" cy="3" r="5.5" />
            <circle cx="9" cy="3" r="5.5" />
            <path d="M-9 3 L-3 3 L1 -3 L7 -3 L9 3 M-3 3 L-4.5 -4 M1 -3 L3 -6" />
            <path d="M-4.5 -4 L-3 -4 M2 -6 L5 -6" />
            <path d="M-3 -5 L2 -10 L5 -6" strokeWidth="2.2" />
            <path d="M2 -10 L5 -5" />
            <circle cx="4" cy="-12.5" r="2.4" fill="currentColor" />
          </g>
        </symbol>
      </defs>
      <rect width="1200" height="420" fill="url(#sky)" />
      <circle cx="930" cy="120" r="64" fill="#dc2626" opacity="0.9" />
      <path d="M0 300 L120 210 L220 270 L340 150 L470 260 L560 200 L700 290 L820 190 L960 270 L1080 180 L1200 250 V420 H0 Z" fill="#1b1330" opacity="0.85" />
      <path d="M0 340 L110 280 L240 330 L380 240 L520 320 L660 260 L800 330 L940 250 L1080 320 L1200 270 V420 H0 Z" fill="#0f172a" />
      <use href="#road" fill="none" stroke="#e2e8f0" strokeWidth="14" opacity="0.14" />
      <use href="#road" className="road-dash" fill="none" stroke="#f8fafc" strokeWidth="3" strokeDasharray="14 18" />
      {[0, 1, 2, 3, 4].map((i) => (
        <g key={i} className={i === 0 ? "rider-dot bike lead" : "rider-dot bike"}>
          <use href="#bike" transform="scale(1.9) translate(0 -6)" />
          <animateMotion dur="16s" begin={`${-i * 0.9}s`} repeatCount="indefinite" rotate="auto">
            <mpath href="#road" />
          </animateMotion>
        </g>
      ))}
    </svg>
  );
}

function leaderOf(jerseys: Record<string, Who> | undefined): Who | null {
  return jerseys?.GC?.name ? jerseys.GC : null;
}

/** The race on the road now: where it is, who leads, and the one click that matters. */
function RaceNow({ entry }: { entry: CalendarEntry }) {
  const { data } = useQuery({
    queryKey: ["edition", String(entry.id)],
    queryFn: () => apiGet<EditionPage>(`/editions/${entry.id}`),
  });
  const stages = data?.stages ?? [];
  const current: StageHeader | undefined =
    stages.find((s) => s.status === "LIVE") ??
    [...stages].reverse().find((s) => s.status === "OFFICIAL" || s.status === "PROVISIONAL" || s.status === "UNDER_REVIEW") ??
    stages[0];
  const leader = leaderOf(data?.jerseys);
  const live = current?.status === "LIVE";

  return (
    <aside className="now" aria-label="Race on the road">
      <p className="eyebrow">
        {live ? (
          <>
            <span className="dot" aria-hidden="true" /> On the road now
          </>
        ) : (
          "Racing"
        )}
      </p>
      <h2>
        {entry.race.name} <span>{entry.year}</span>
      </h2>
      {stages.length > 1 && (
        <ol className="pips" aria-label="Stages">
          {stages.map((s) => (
            <li key={s.stage_id}>
              <Link
                to={`/stages/${s.stage_id}`}
                className={`pip pip-${s.status.toLowerCase()}${current?.stage_id === s.stage_id ? " here" : ""}`}
                title={`Stage ${s.number}: ${s.start_place} – ${s.finish_place}`}
                aria-label={`Stage ${s.number}, ${s.status.toLowerCase().replace("_", " ")}`}
              >
                {s.number}
              </Link>
            </li>
          ))}
        </ol>
      )}
      {current && (
        <p className="now-stage">
          <strong>
            Stage {current.number}: {current.start_place} – {current.finish_place}
          </strong>
          <span>
            {current.distance_km} km · {current.stage_type.toLowerCase()} · {formatDate(current.date)}
          </span>
        </p>
      )}
      {leader && (
        <p className="now-leader">
          <span className="swatch swatch-gc" aria-hidden="true" />
          <span>
            <span className="muted-on-dark">Race leader</span>
            <strong>{leader.name}</strong> <span className="muted-on-dark">{leader.team}</span>
          </span>
        </p>
      )}
      {current && (
        <Link to={`/stages/${current.stage_id}`} className="cta">
          {live ? "Follow stage " + current.number + " live" : "See stage " + current.number}
          <svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true">
            <path d="M4 10h11m-4-5 5 5-5 5" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </Link>
      )}
    </aside>
  );
}

export function RaceCard({ e }: { e: CalendarEntry }) {
  const from = dayMonth(e.first_date);
  const range =
    e.last_date && e.last_date !== e.first_date ? `${formatDate(e.first_date ?? "")} – ${formatDate(e.last_date)}` : formatDate(e.first_date ?? "");
  return (
    <li>
      <Link to={`/editions/${e.id}`} className={`race-card kind-${e.race.kind.toLowerCase()}`}>
        <span className="date-tile" aria-hidden="true">
          <b>{from.day}</b>
          <i>{from.month}</i>
        </span>
        <span className="race-card-body">
          <span className="race-card-title">
            {e.race.name} <span className="year">{e.year}</span>
          </span>
          <span className="race-card-meta">
            {e.race.kind === "ONE_DAY" ? "One-day classic" : `${e.stages}-stage race`} · {e.race.country}
          </span>
          <span className="race-card-meta">{range}</span>
        </span>
        <span className="race-card-side">
          {e.live ? <StatusBadge status="LIVE" /> : <StatusBadge status={e.status} />}
        </span>
      </Link>
    </li>
  );
}

function Section({ title, hint, items }: { title: string; hint: string; items: CalendarEntry[] }) {
  if (items.length === 0) return null;
  return (
    <section className="home-section">
      <div className="home-section-head">
        <h2>{title}</h2>
        <p className="muted">{hint}</p>
      </div>
      <ul className="race-grid">
        {items.map((e) => (
          <RaceCard key={e.id} e={e} />
        ))}
      </ul>
    </section>
  );
}

const PROMISES = [
  ["Provisional, then official", "Every result says which one it is, and which version you are reading."],
  ["Changes come with reasons", "When the jury corrects a result, the bulletin says what changed and why."],
  ["No half-finished tables", "While riders are still finishing you see the finish line, not a wrong standings table."],
];

export function Calendar() {
  const { data, error, isLoading } = useQuery({
    queryKey: ["editions"],
    queryFn: () => apiGet<CalendarEntry[]>("/editions"),
  });
  if (isLoading) return <Loading what="Loading the calendar" />;
  if (error) return <ErrorBox error={error} />;
  const editions = data ?? [];
  const racing = editions.filter((e) => e.live || e.status === "ACTIVE");
  const upcoming = editions.filter((e) => e.status === "READY" && !racing.includes(e));
  const results = editions.filter((e) => e.status === "COMPLETED");
  const featured = racing[0];
  const stageCount = editions.reduce((n, e) => n + e.stages, 0);

  return (
    <div className="home">
      <section className="hero">
        <HeroArt />
        <div className="hero-inner">
          <div className="hero-copy">
            <Flamme />
            <p className="eyebrow">Flamme Rouge · the last kilometre</p>
            <h1>
              Every second counts.
              <br />
              <span>Every result is official.</span>
            </h1>
            <p className="hero-lede">
              Follow stage races and classics as they happen: live finishes, jerseys, classifications and the jury's
              bulletins, all in one place.
            </p>
            <div className="hero-actions">
              <a className="cta" href="#calendar">
                Browse the races
              </a>
              <Link className="cta ghost" to="/login">
                Race officials sign in
              </Link>
            </div>
          </div>
          {featured && <RaceNow entry={featured} />}
        </div>
      </section>

      <nav className="stats" aria-label="Browse by number">
        <Link to="/races?show=all">
          <b>{editions.length}</b>
          <span>races</span>
        </Link>
        <Link to="/races?show=stages">
          <b>{stageCount}</b>
          <span>stages</span>
        </Link>
        <Link to="/races?show=racing">
          <b>{racing.length}</b>
          <span>on the road</span>
        </Link>
        <Link to="/races?show=completed">
          <b>{results.length}</b>
          <span>completed</span>
        </Link>
      </nav>

      <div id="calendar" className="home-body">
        {editions.length === 0 && <p className="muted">No races yet.</p>}
        <Section title="On the road" hint="Racing now, results appear as the jury publishes them." items={racing} />
        <Section title="Coming up" hint="Open for the start line." items={upcoming} />
        <Section title="Results" hint="Complete, with every bulletin." items={results} />

        <section className="promises" aria-label="How results are published">
          {PROMISES.map(([title, text]) => (
            <div key={title}>
              <h3>{title}</h3>
              <p>{text}</p>
            </div>
          ))}
        </section>
      </div>
    </div>
  );
}

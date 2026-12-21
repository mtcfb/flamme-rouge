import { useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { useAuth } from "../../api/auth";
import { apiSend, errorText } from "../../api/client";

/** A new race and its first edition; the rules come from the template for its kind. */
export function NewRace() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const client = useQueryClient();
  const organisations = (user?.memberships ?? []).filter((m) => m.role === "ORGANISER");
  const [organisation, setOrganisation] = useState(String(organisations[0]?.organisation_id ?? ""));
  const [name, setName] = useState("");
  const [country, setCountry] = useState("TUR");
  const [kind, setKind] = useState("STAGE_RACE");
  const [year, setYear] = useState(String(new Date().getFullYear() + 1));
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      const race = await apiSend<{ id: number }>("POST", "/races", {
        organisation_id: Number(organisation),
        name,
        country,
        kind,
      });
      const edition = await apiSend<{ id: number }>("POST", `/races/${race.id}/editions`, { year: Number(year) });
      await client.invalidateQueries({ queryKey: ["my-races"] });
      navigate(`/staff/editions/${edition.id}/setup/race`);
    } catch (e) {
      setError(errorText(e));
    }
  }

  if (organisations.length === 0) return <p className="muted">Only an organiser can create a race.</p>;
  return (
    <section className="narrow">
      <h1>New race</h1>
      <form className="form" onSubmit={submit}>
        {organisations.length > 1 && (
          <label>
            Organisation
            <select value={organisation} onChange={(e) => setOrganisation(e.target.value)}>
              {organisations.map((m) => (
                <option key={m.organisation_id} value={m.organisation_id}>
                  {m.organisation_name}
                </option>
              ))}
            </select>
          </label>
        )}
        <label>
          Name
          <input value={name} onChange={(e) => setName(e.target.value)} required maxLength={200} />
        </label>
        <div className="row">
          <label>
            Country (3 letters)
            <input value={country} onChange={(e) => setCountry(e.target.value.toUpperCase())} maxLength={3} required />
          </label>
          <label>
            First edition
            <input value={year} onChange={(e) => setYear(e.target.value)} inputMode="numeric" required />
          </label>
        </div>
        <fieldset className="field" style={{ border: 0, padding: 0 }}>
          <legend>Kind</legend>
          <label>
            <input type="radio" name="kind" checked={kind === "STAGE_RACE"} onChange={() => setKind("STAGE_RACE")} />{" "}
            Stage race
          </label>
          <label>
            <input type="radio" name="kind" checked={kind === "ONE_DAY"} onChange={() => setKind("ONE_DAY")} /> One-day
            race
          </label>
        </fieldset>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <button type="submit" className="primary">
          Create the race
        </button>
      </form>
    </section>
  );
}

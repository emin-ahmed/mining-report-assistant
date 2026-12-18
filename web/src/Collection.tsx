import type { Report } from "./api";

type Props = { reports: Report[]; chosen: string | null; onMine: (mine: string | null) => void };

/** Every mine that can be asked about. Choosing one sets the filter. */
export function Collection({ reports, chosen, onMine }: Props) {
  const countries = [...new Set(reports.map((r) => r.country))].sort((a, b) => a.localeCompare(b));
  const pages = reports.reduce((sum, r) => sum + r.pages, 0);
  if (!reports.length) return null;
  return (
    <div className="collection">
      <h2>{reports.length} public technical reports, {new Intl.NumberFormat("en-GB").format(pages)} pages</h2>
      <p>Choose a mine to ask only about it. The year is that of the report.</p>
      <div className="countries">
        {countries.map((country) => {
          const here = reports.filter((r) => r.country === country);
          const mines = [...new Set(here.map((r) => r.mine))].sort((a, b) => a.localeCompare(b));
          return (
            <section key={country}>
              <h3>{country}</h3>
              <ul>
                {mines.map((mine) => {
                  const own = here.filter((r) => r.mine === mine);
                  const target = own[0]?.superseded_by ?? mine; // a mine that joined another is asked about under its new name
                  const years = [...new Set(own.map((r) => r.year))].sort((a, b) => b - a).join(", ");
                  return (
                    <li key={mine}>
                      <button type="button" aria-pressed={chosen === target} onClick={() => onMine(chosen === target ? null : target)}>
                        <span translate="no">{mine}</span> <small>{years}</small>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </section>
          );
        })}
      </div>
    </div>
  );
}

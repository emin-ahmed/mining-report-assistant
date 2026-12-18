import type { Report } from "./api";

/** What can be asked about. Nothing to choose: the search finds the report. */
export function Collection({ reports }: { reports: Report[] }) {
  if (!reports.length) return null;
  const sorted = (values: string[]) => [...new Set(values)].sort((a, b) => a.localeCompare(b));
  const pages = new Intl.NumberFormat("en-GB").format(reports.reduce((sum, r) => sum + r.pages, 0));
  return (
    <div className="collection">
      <h2>You don’t need to know which report holds the answer.</h2>
      <p>The search covers {pages} pages of {reports.length} public technical reports, on {sorted(reports.map((r) => r.mine)).length} mines and projects.</p>
      <ol className="how">
        <li>Your question is compared with every passage of these reports.</li>
        <li>A language model writes an answer from the best passages only.</li>
        <li>Code checks that every figure and every quote is in the report. What fails is removed.</li>
        <li>The page of the report opens beside the answer, with the quoted words marked.</li>
      </ol>
      <dl>
        {sorted(reports.map((r) => r.country)).map((country) => (
          <div key={country}>
            <dt>{country}</dt>
            <dd translate="no">{sorted(reports.filter((r) => r.country === country).map((r) => r.mine)).join(", ")}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

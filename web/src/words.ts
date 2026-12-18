import type { Claim, Filters, Language, Report, Source } from "./api";

/** What each filter can offer, given the two others. Same rule as Filters.allow in src/mra/understand.py. */
export function choices(reports: Report[], { mine, country, year }: Filters) {
  const left = (f: Filters) => reports.filter((r) =>
    (!f.mine || r.mine === f.mine || r.superseded_by === f.mine) && (!f.country || r.country === f.country) && (!f.year || r.year === f.year));
  const names = (values: string[]) => [...new Set(values)].sort((a, b) => a.localeCompare(b));
  return {
    mines: names(left({ mine: null, country, year }).map((r) => r.superseded_by ?? r.mine)),
    countries: names(left({ mine, country: null, year }).map((r) => r.country)),
    years: [...new Set(left({ mine, country, year: null }).map((r) => r.year))].sort((a, b) => b - a),
  };
}

export const day = (date: string, language: Language) =>
  new Intl.DateTimeFormat(language === "fr" ? "fr-FR" : "en-GB", { dateStyle: "long", timeZone: "UTC" }).format(new Date(`${date}T00:00:00Z`));

export function place({ table, page, page_end }: Source, language: Language) {
  const several = page !== page_end;
  if (language === "fr") return `${table ? `Tableau ${table}, p` : "P"}${several ? `ages ${page} à ${page_end}` : `age ${page}`} du PDF`;
  return `${table ? `Table ${table}, ` : ""}PDF ${several ? `pages ${page} to ${page_end}` : `page ${page}`}`;
}

/** A table or a paragraph can run over several pages. When every quote was located, the source names only their pages. */
export function precise({ source, quotes, marks }: Claim): Source {
  const pages = marks.map((m) => m.page);
  return pages.length && quotes.every((_, n) => marks.some((m) => m.quote === n)) ? { ...source, page: Math.min(...pages), page_end: Math.max(...pages) } : source;
}

/** The sentence with its source, ready to paste into a report. */
export function citation(claim: Claim, language: Language) {
  const { text, note } = claim, source = precise(claim);
  const report = language === "fr" ? "rapport technique en date du" : "technical report effective";
  return `${text} (${source.mine}, ${report} ${day(source.effective_date, language)}, ${place(source, language)}${note ? `. ${note}.` : ""})`;
}

export const firstPage = (claim: Claim) => claim.marks[0]?.page ?? claim.source.page;

type State = { question: string; filters: Filters };

export function toAddress({ question, filters }: State) {
  const given = Object.entries({ q: question, ...filters }).filter(([, value]) => value) as [string, string | number][];
  return given.length ? `?${new URLSearchParams(given.map(([name, value]) => [name, String(value)]))}` : "";
}

export function fromAddress(address: string): State {
  const given = new URLSearchParams(address);
  return { question: given.get("q") ?? "", filters: { mine: given.get("mine"), country: given.get("country"), year: Number(given.get("year")) || null } };
}

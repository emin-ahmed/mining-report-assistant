import type { Answer, Claim, Language, Searched, Source } from "./api";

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

/** One source, written in full, ready to paste into a report. */
export function sourceText(claim: Claim, language: Language) {
  const { note } = claim, source = precise(claim);
  const report = language === "fr" ? "rapport technique en date du" : "technical report effective";
  return `${source.mine}, ${report} ${day(source.effective_date, language)}, ${place(source, language)}.${note ? ` ${note}.` : ""}`;
}

/** The whole answer as text: the sentences, then the sources. Several sources are numbered. */
export function answerText({ claims, notes }: Answer, language: Language) {
  const several = claims.length > 1;
  const sentences = claims.map((c, n) => (several ? `${c.text} [${n + 1}]` : c.text));
  const sources = claims.map((c, n) => `${several ? `[${n + 1}] ` : language === "fr" ? "Source : " : "Source: "}${sourceText(c, language)}`);
  return [[...sentences, ...(claims.length ? [] : notes)].join(" "), ...sources].join("\n");
}

/** The earlier questions of this browser: the newest first, a question asked again kept once, ten at most. */
export type Remembered = { question: string; asked: string; answer: Answer };
export const remember = (history: Remembered[], item: Remembered, keep = 10) =>
  [item, ...history.filter((h) => h.question !== item.question)].slice(0, keep);

/** How much of the screen the desk takes, between a fifth and three fifths. */
export const clampPane = (fraction: number) => Math.min(0.6, Math.max(0.22, fraction));

export const firstPage = (claim: Claim) => claim.marks[0]?.page ?? claim.source.page;

/** What was searched, in one or two sentences. `newest` is how many reports are the newest of their mine. */
export function searchedText({ reports, passages, all_reports }: Searched, newest: number, used: number, language: Language) {
  const many = new Intl.NumberFormat(language === "fr" ? "fr-FR" : "en-GB").format(passages), n = reports.length;
  if (!n) return "";
  if (language === "fr") {
    return n === newest
      ? `Recherche dans ${many} passages, dans le rapport le plus récent de chaque mine.${used ? ` La réponse vient de ${used} rapport${used > 1 ? "s" : ""}. D’autres mines peuvent aussi correspondre.` : ""}`
      : `Votre question désigne ${n} rapport${n > 1 ? "s" : ""} sur ${all_reports}. Recherche dans ${n > 1 ? "leurs" : "ses"} ${many} passages.`;
  }
  return n === newest
    ? `Searched ${many} passages, in the newest report of every mine.${used ? ` The answer comes from ${used} report${used > 1 ? "s" : ""}. Other mines may also match.` : ""}`
    : `Your question pointed to ${n} of ${all_reports} reports. Searched ${n > 1 ? "their" : "its"} ${many} passages.`;
}

export const toAddress = (question: string) => (question ? `?${new URLSearchParams({ q: question })}` : "");
export const fromAddress = (address: string) => new URLSearchParams(address).get("q") ?? "";

import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import type { Answer, Claim } from "./api";
import { AnswerView } from "./AnswerView";

const source = { report: "demo-2024", mine: "Demo", effective_date: "2024-12-31", table: "15-1", page: 169, page_end: 169, section: 15, section_title: "Mineral reserve estimates" };
const claim = (text: string, more: Partial<Claim> = {}): Claim => ({ text, quotes: ["Total 102,831 4,705"], note: null, source, marks: [], ...more });
const answer = (more: Partial<Answer>): Answer => ({ status: "answered", language: "en", claims: [], notes: [], look_at: [], searched: { reports: ["demo-2024"], passages: 812, all_reports: 39, all_passages: 24893 }, model: "m", seconds: 1, ...more });
const draw = (a: Answer) => renderToStaticMarkup(<AnswerView answer={a} newest={31} opened={null} onOpen={() => {}} onOpenSource={() => {}} />);

test("one answer: the sentence, then its source and the copied words folded away", () => {
  const html = draw(answer({ claims: [claim("Reserves are 4,705 koz.", { note: "Figures are a 90% share" })] }));
  for (const part of ["Reserves are 4,705 koz.", "Demo, report of 31 December 2024", "Table 15-1, PDF page 169", "Figures are a 90% share.", "<details", "Copied words", "Total 102,831 4,705", "Your question pointed to 1 of 39 reports."]) expect(html).toContain(part);
  expect(html).not.toContain("<mark");
  expect(html).not.toContain("Source 1");
});

test("several sentences are numbered, and so are their sources", () => {
  const html = draw(answer({ claims: [claim("Demo has 4,705 koz."), claim("Else has 900 koz.", { source: { ...source, report: "else-2020", mine: "Else" } })] }));
  expect(html).toContain("Source 1");
  expect(html).toContain("Source 2");
  expect(html.indexOf("Demo has 4,705 koz.")).toBeLessThan(html.indexOf("Else has 900 koz."));
});

test("an answer that failed the checks shows the pages to read instead", () => {
  const html = draw(answer({ status: "unchecked", notes: ["The answer could not be checked."], look_at: [source] }));
  expect(html).toContain("The answer could not be checked.");
  expect(html).toContain("Demo, report of 31 December 2024, Table 15-1, PDF page 169");
});

test("a French answer has French labels", () => {
  const html = draw(answer({ language: "fr", claims: [claim("Oui.")] }));
  expect(html).toContain("Tableau 15-1, page 169 du PDF");
  expect(html).toContain("Mots copiés");
});

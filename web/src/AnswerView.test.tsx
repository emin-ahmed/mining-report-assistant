import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import type { Answer } from "./api";
import { AnswerView } from "./AnswerView";

const source = { report: "demo-2024", mine: "Demo", effective_date: "2024-12-31", table: "15-1", page: 169, page_end: 169, section: 15, section_title: "Mineral reserve estimates" };
const answer = (more: Partial<Answer>): Answer => ({ status: "answered", language: "en", claims: [], notes: [], look_at: [], searched: { reports: ["demo-2024"], passages: 812, all_reports: 39, all_passages: 24893 }, model: "m", seconds: 1, ...more });
const draw = (a: Answer) => renderToStaticMarkup(<AnswerView answer={a} newest={31} opened={null} onOpen={() => {}} onOpenSource={() => {}} />);

test("a claim is never shown without its source and the copied words", () => {
  const html = draw(answer({ claims: [{ text: "Reserves are 4,705 koz.", quotes: ["Total 102,831 4,705"], note: "Figures are a 90% share", source, marks: [] }] }));
  for (const part of ["Reserves are 4,705 koz.", "Demo, report of 31 December 2024", "Table 15-1, PDF page 169", "<mark>Total 102,831 4,705</mark>", "Figures are a 90% share.", "Your question pointed to 1 of 39 reports."]) expect(html).toContain(part);
});

test("an answer that failed the checks shows the pages to read instead", () => {
  const html = draw(answer({ status: "unchecked", notes: ["The answer could not be checked."], look_at: [source] }));
  expect(html).toContain("The answer could not be checked.");
  expect(html).toContain("Demo, report of 31 December 2024, Table 15-1, PDF page 169");
});

test("a French answer has French labels", () => {
  expect(draw(answer({ language: "fr", claims: [{ text: "Oui.", quotes: ["Yes"], note: null, source, marks: [] }] }))).toContain("Tableau 15-1, page 169 du PDF");
});

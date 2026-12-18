import { describe, expect, test } from "vitest";
import type { Claim, Report, Source } from "./api";
import { choices, citation, day, firstPage, fromAddress, place, precise, toAddress } from "./words";

const report = (mine: string, country: string, year: number, superseded_by: string | null = null): Report => ({
  id: `${mine}-${year}`, mine, country, operator: "Operator", effective_date: `${year}-12-31`, year, pages: 100, url: "", latest: true, superseded_by,
});
const REPORTS = [report("Demo", "Mali", 2019), report("Demo", "Mali", 2024), report("Else", "Ghana", 2024), report("Old", "Mali", 2017, "Demo")];
const NONE = { mine: null, country: null, year: null };
const SOURCE: Source = { report: "Demo-2024", mine: "Demo", effective_date: "2024-12-31", table: "15-1", page: 169, page_end: 169, section: 15, section_title: "Mineral reserve estimates" };

describe("choices", () => {
  test("offer every mine, without those that another mine replaced", () => {
    expect(choices(REPORTS, NONE)).toEqual({ mines: ["Demo", "Else"], countries: ["Ghana", "Mali"], years: [2024, 2019, 2017] });
  });
  test("leave out what the other choices exclude", () => {
    expect(choices(REPORTS, { ...NONE, country: "Ghana" }).mines).toEqual(["Else"]);
    expect(choices(REPORTS, { ...NONE, mine: "Demo" }).years).toEqual([2024, 2019, 2017]);
    expect(choices(REPORTS, { ...NONE, year: 2017 }).mines).toEqual(["Demo"]);
  });
});

describe("source", () => {
  test("is written in the language of the answer", () => {
    expect(place(SOURCE, "en")).toBe("Table 15-1, PDF page 169");
    expect(place({ ...SOURCE, page_end: 170, table: null }, "en")).toBe("PDF pages 169 to 170");
    expect(place(SOURCE, "fr")).toBe("Tableau 15-1, page 169 du PDF");
    expect(place({ ...SOURCE, table: null }, "fr")).toBe("Page 169 du PDF");
  });
  test("gives the day as printed, whatever the time zone", () => {
    expect(day("2024-12-31", "en")).toBe("31 December 2024");
    expect(day("2024-12-31", "fr")).toBe("31 décembre 2024");
  });
  test("can be copied with the sentence", () => {
    const claim: Claim = { text: "Reserves are 4,705 koz.", quotes: [], note: "Figures are a 90% share", source: SOURCE, marks: [] };
    expect(citation(claim, "en")).toBe("Reserves are 4,705 koz. (Demo, technical report effective 31 December 2024, Table 15-1, PDF page 169. Figures are a 90% share.)");
  });
});

test("the page shown first is the one with the quoted words", () => {
  const claim: Claim = { text: "", quotes: [], note: null, source: { ...SOURCE, page_end: 170 }, marks: [{ quote: 0, page: 170, x: 0, y: 0, width: 1, height: 1 }] };
  expect(firstPage(claim)).toBe(170);
  expect(firstPage({ ...claim, marks: [] })).toBe(169);
});

test("the source names only the pages where the words are printed", () => {
  const mark = (quote: number, page: number) => ({ quote, page, x: 0, y: 0, width: 1, height: 1 });
  const claim: Claim = { text: "", quotes: ["a", "b"], note: null, source: { ...SOURCE, page_end: 171 }, marks: [mark(0, 171), mark(1, 170)] };
  expect(precise(claim)).toMatchObject({ page: 170, page_end: 171 });
  expect(precise({ ...claim, marks: [mark(0, 170), mark(0, 170)] })).toMatchObject({ page: 169, page_end: 171 }); // "b" was not located
  expect(precise({ ...claim, quotes: ["a"], marks: [mark(0, 170), mark(0, 170)] })).toMatchObject({ page: 170, page_end: 170 });
});

describe("address", () => {
  test("keeps the question and the filters", () => {
    const state = { question: "Réserves & or ?", filters: { mine: "Séguéla", country: null, year: 2020 } };
    expect(fromAddress(toAddress(state))).toEqual(state);
  });
  test("ignores a year that is not one", () => {
    expect(fromAddress("?year=soon")).toEqual({ question: "", filters: NONE });
  });
});

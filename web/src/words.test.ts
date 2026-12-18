import { describe, expect, test } from "vitest";
import type { Claim, Searched, Source } from "./api";
import { citation, day, firstPage, fromAddress, place, precise, searchedText, toAddress } from "./words";

const SOURCE: Source = { report: "Demo-2024", mine: "Demo", effective_date: "2024-12-31", table: "15-1", page: 169, page_end: 169, section: 15, section_title: "Mineral reserve estimates" };

describe("what was searched", () => {
  const searched = (reports: number, passages: number): Searched => ({ reports: Array.from({ length: reports }, (_, n) => `r${n}`), passages, all_reports: 39, all_passages: 24893 });
  test("every mine, when the question names none", () => {
    expect(searchedText(searched(31, 20000), 31, 2, "en")).toBe("Searched 20,000 passages, in the newest report of every mine. The answer comes from 2 reports. Other mines may also match.");
    expect(searchedText(searched(31, 20000), 31, 1, "en")).toBe("Searched 20,000 passages, in the newest report of every mine. The answer comes from 1 report. Other mines may also match.");
  });
  test("only some reports, when the question is about them", () => {
    expect(searchedText(searched(1, 812), 31, 1, "en")).toBe("Your question pointed to 1 of 39 reports. Searched its 812 passages.");
    expect(searchedText(searched(2, 1500), 31, 2, "en")).toBe("Your question pointed to 2 of 39 reports. Searched their 1,500 passages.");
  });
  test("in French", () => {
    expect(searchedText(searched(1, 1812), 31, 1, "fr").replace(/\s/g, " ")).toBe("Votre question désigne 1 rapport sur 39. Recherche dans ses 1 812 passages.");
    expect(searchedText(searched(31, 20000), 31, 0, "fr").replace(/\s/g, " ")).toBe("Recherche dans 20 000 passages, dans le rapport le plus récent de chaque mine.");
  });
  test("nothing", () => expect(searchedText(searched(0, 0), 31, 0, "en")).toBe(""));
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

test("the address keeps the question", () => {
  expect(fromAddress(toAddress("Réserves & or ?"))).toBe("Réserves & or ?");
  expect(toAddress("")).toBe("");
  expect(fromAddress("")).toBe("");
});

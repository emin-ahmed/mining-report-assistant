import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import type { Answer } from "./api";
import { History } from "./History";

const items = (n: number) => Array.from({ length: n }, (_, i) => ({ question: `Question ${i}`, asked: "2026-12-18T10:00:00Z", answer: {} as Answer }));
const draw = (n: number) => renderToStaticMarkup(<History history={items(n)} current={null} onRecall={() => {}} onForget={() => {}} />);

test("five questions are shown, and the rest can be unfolded", () => {
  const html = draw(8);
  expect(html).toContain("Question 4");
  expect(html).not.toContain("Question 5");
  expect(html).toContain("Show all 8");
});

test("five or fewer are all shown, with nothing to unfold", () => {
  const html = draw(5);
  expect(html).toContain("Question 4");
  expect(html).not.toContain("Show all");
});

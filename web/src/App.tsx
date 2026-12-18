import { useEffect, useRef, useState } from "react";
import { ask, getReports, type Answer, type Claim, type Filters, type Mark, type Report } from "./api";
import { AnswerView } from "./AnswerView";
import { Collection } from "./Collection";
import { PageViewer } from "./PageViewer";
import { QuestionForm } from "./QuestionForm";
import { firstPage, fromAddress, toAddress } from "./words";

/** The page on the right: which report, which page, and the words to mark on it. */
export type Opened = { report: string; page: number; marks: Mark[] };
type Result = { state: "none" } | { state: "waiting" } | { state: "failed"; message: string } | { state: "done"; answer: Answer };

export function App() {
  const start = useRef(fromAddress(window.location.search)).current;
  const [reports, setReports] = useState<Report[]>([]);
  const [question, setQuestion] = useState(start.question);
  const [filters, setFilters] = useState<Filters>(start.filters);
  const [result, setResult] = useState<Result>({ state: "none" });
  const [opened, setOpened] = useState<Opened | null>(null);
  const ground = useRef<HTMLElement>(null);
  const request = useRef<AbortController | null>(null);

  useEffect(() => {
    getReports().then(setReports, (error: Error) => setResult({ state: "failed", message: error.message }));
  }, []);

  useEffect(() => window.history.replaceState(null, "", window.location.pathname + toAddress({ question, filters })), [question, filters]);

  const open = (claim: Claim) => setOpened({ report: claim.source.report, page: firstPage(claim), marks: claim.marks });

  /** On a narrow screen the page of the report is below the answer, so a click on it goes there. */
  const goToPage = () => requestAnimationFrame(() => ground.current?.scrollIntoView());

  async function submit(text: string) {
    request.current?.abort();
    const mine = (request.current = new AbortController());
    setQuestion(text);
    setOpened(null);
    setResult({ state: "waiting" });
    try {
      const answer = await ask(text, filters, mine.signal);
      setResult({ state: "done", answer });
      if (answer.claims[0]) open(answer.claims[0]);
    } catch (error) {
      if (!mine.signal.aborted) setResult({ state: "failed", message: (error as Error).message });
    }
  }

  const report = reports.find((r) => r.id === opened?.report);
  return (
    <div className="layout">
      <main className="desk">
        <h1>Mining report assistant</h1>
        <QuestionForm reports={reports} question={question} filters={filters} waiting={result.state === "waiting"}
          showExamples={result.state === "none"} onQuestion={setQuestion} onFilters={setFilters} onAsk={submit} />
        <div aria-live="polite" className="result">
          {result.state === "waiting" && <p className="waiting">Searching the reports and checking the answer…</p>}
          {result.state === "failed" && <p className="failed">{result.message}</p>}
          {result.state === "done" && <AnswerView answer={result.answer} opened={opened} onOpen={(claim) => { open(claim); goToPage(); }}
            onOpenSource={(source) => { setOpened({ report: source.report, page: source.page, marks: [] }); goToPage(); }} />}
        </div>
      </main>
      <section className="ground" ref={ground} aria-label={report ? "Page of the report" : "Reports"}>
        {opened && report
          ? <PageViewer key={report.id} report={report} opened={opened} onPage={(page) => setOpened({ ...opened, page })} onClose={() => setOpened(null)} />
          : <Collection reports={reports} chosen={filters.mine} onMine={(mine) => setFilters({ mine, country: null, year: null })} />}
      </section>
    </div>
  );
}

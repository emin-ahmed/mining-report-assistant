import { useEffect, useRef, useState } from "react";
import { ask, getReports, type Answer, type Claim, type Mark, type Report } from "./api";
import { AnswerView } from "./AnswerView";
import { Collection } from "./Collection";
import { DEFAULT_PANE, Divider } from "./Divider";
import { History } from "./History";
import { PageViewer } from "./PageViewer";
import { QuestionForm } from "./QuestionForm";
import { firstPage, fromAddress, remember, toAddress, type Remembered } from "./words";

/** The page on the right: which report, which page, and the words to mark on it. */
export type Opened = { report: string; page: number; marks: Mark[] };
type Result = { state: "none" } | { state: "waiting" } | { state: "failed"; message: string } | { state: "done"; question: string; answer: Answer };

const KEPT = { history: "mra-history", pane: "mra-pane" };

function stored<T>(key: string, fallback: T): T {
  try { return JSON.parse(localStorage.getItem(key) ?? "") as T; } catch { return fallback; }
}

export function App() {
  const start = useRef(fromAddress(window.location.search)).current;
  const [reports, setReports] = useState<Report[]>([]);
  const [question, setQuestion] = useState(start);
  const [result, setResult] = useState<Result>({ state: "none" });
  const [opened, setOpened] = useState<Opened | null>(null);
  const [history, setHistory] = useState<Remembered[]>(() => stored(KEPT.history, []));
  const [pane, setPane] = useState<number>(() => stored(KEPT.pane, DEFAULT_PANE));
  const ground = useRef<HTMLElement>(null);
  const request = useRef<AbortController | null>(null);

  useEffect(() => {
    getReports().then(setReports, (error: Error) => setResult({ state: "failed", message: error.message }));
  }, []);
  useEffect(() => window.history.replaceState(null, "", window.location.pathname + toAddress(question)), [question]);
  useEffect(() => localStorage.setItem(KEPT.history, JSON.stringify(history)), [history]);

  const open = (claim: Claim) => setOpened({ report: claim.source.report, page: firstPage(claim), marks: claim.marks });
  /** On a narrow screen the page of the report is below the answer, so a click on it goes there. */
  const goToPage = () => requestAnimationFrame(() => ground.current?.scrollIntoView());

  function show(text: string, answer: Answer) {
    setQuestion(text);
    setResult({ state: "done", question: text, answer });
    setOpened(null);
    if (answer.claims[0]) open(answer.claims[0]);
  }

  async function submit(text: string) {
    request.current?.abort();
    const mine = (request.current = new AbortController());
    setQuestion(text);
    setOpened(null);
    setResult({ state: "waiting" });
    try {
      const answer = await ask(text, mine.signal);
      show(text, answer);
      setHistory((h) => remember(h, { question: text, asked: new Date().toISOString(), answer }));
    } catch (error) {
      if (!mine.signal.aborted) setResult({ state: "failed", message: (error as Error).message });
    }
  }

  function resize(next: number, done: boolean) {
    setPane(next);
    if (done) localStorage.setItem(KEPT.pane, JSON.stringify(next));
  }

  const report = reports.find((r) => r.id === opened?.report);
  return (
    <div className="layout" style={{ "--desk": pane } as React.CSSProperties}>
      <main className="desk">
        <h1>Mining report assistant</h1>
        <QuestionForm question={question} waiting={result.state === "waiting"} showExamples={result.state === "none" && !history.length}
          onQuestion={setQuestion} onAsk={submit} />
        <div aria-live="polite" className="result">
          {result.state === "waiting" && <p className="waiting">Searching the reports and checking the answer…</p>}
          {result.state === "failed" && <p className="failed">{result.message}</p>}
          {result.state === "done" && <AnswerView answer={result.answer} newest={reports.filter((r) => r.latest).length} opened={opened}
            onOpen={(claim) => { open(claim); goToPage(); }}
            onOpenSource={(source) => { setOpened({ report: source.report, page: source.page, marks: [] }); goToPage(); }} />}
        </div>
        <History history={history} current={result.state === "done" ? result.question : null} onRecall={(item) => show(item.question, item.answer)}
          onForget={() => setHistory([])} />
      </main>
      <Divider pane={pane} onChange={resize} />
      <section className="ground" ref={ground} aria-label={report ? "Page of the report" : "Reports"}>
        {opened && report
          ? <PageViewer key={report.id} report={report} opened={opened} onPage={(page) => setOpened({ ...opened, page })} onClose={() => setOpened(null)} />
          : <Collection reports={reports} />}
      </section>
    </div>
  );
}

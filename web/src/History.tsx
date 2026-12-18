import { useState } from "react";
import type { Remembered } from "./words";

const SHOWN = 5;

type Props = { history: Remembered[]; current: string | null; onRecall: (item: Remembered) => void; onForget: () => void };

const when = (iso: string) => new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }).format(new Date(iso));

/** The questions asked before in this browser, with their answers kept, so that looking again costs nothing. */
export function History({ history, current, onRecall, onForget }: Props) {
  const [all, setAll] = useState(false);
  if (!history.length) return null;
  const shown = all ? history : history.slice(0, SHOWN);
  return (
    <section className="history" aria-label="Earlier questions">
      <h2>Earlier questions</h2>
      <ul>
        {shown.map((item) => (
          <li key={item.question}>
            <button type="button" aria-current={item.question === current ? "true" : undefined} onClick={() => onRecall(item)}>
              <span>{item.question}</span>
              <time dateTime={item.asked}>{when(item.asked)}</time>
            </button>
          </li>
        ))}
      </ul>
      {history.length > SHOWN && !all && <button type="button" className="more" onClick={() => setAll(true)}>Show all {history.length}</button>}
      <button type="button" className="forget" onClick={() => { if (confirm("Forget the earlier questions kept in this browser?")) onForget(); }}>Forget these questions</button>
    </section>
  );
}

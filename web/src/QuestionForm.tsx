import { useRef, type FormEvent } from "react";
import type { Filters, Report } from "./api";
import { choices } from "./words";

const EXAMPLES = [
  "What are the mineral reserves at Chirano?",
  "Compare the reserves of Fekola and Loulo-Gounkoto",
  "D’où vient l’électricité de la mine d’Essakane ?",
];

type Props = {
  reports: Report[]; question: string; filters: Filters; waiting: boolean; showExamples: boolean;
  onQuestion: (text: string) => void; onFilters: (filters: Filters) => void; onAsk: (text: string) => void;
};

export function QuestionForm({ reports, question, filters, waiting, showExamples, onQuestion, onFilters, onAsk }: Props) {
  const field = useRef<HTMLTextAreaElement>(null);
  const { mines, countries, years } = choices(reports, filters);

  function submit(event?: FormEvent) {
    event?.preventDefault();
    if (question.trim()) onAsk(question.trim());
    else field.current?.focus();
  }

  return (
    <form onSubmit={submit} className="question">
      <label htmlFor="question">Ask about an African mine, in English or French</label>
      <textarea id="question" name="question" ref={field} rows={2} maxLength={500} autoComplete="off" value={question}
        placeholder="What grade does the plant at Wassa process?" onChange={(e) => onQuestion(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); submit(); } }} />
      <div className="controls">
        <Choice label="Mine" all="Any mine" values={mines} value={filters.mine} onChange={(mine) => onFilters({ ...filters, mine })} />
        <Choice label="Country" all="Any country" values={countries} value={filters.country} onChange={(country) => onFilters({ ...filters, country })} />
        <Choice label="Report year" all="Newest" values={years.map(String)} value={filters.year ? String(filters.year) : null}
          onChange={(year) => onFilters({ ...filters, year: year ? Number(year) : null })} />
        <button type="submit" className="ask" disabled={waiting}>{waiting ? "Asking…" : "Ask"}</button>
      </div>
      {showExamples && (
        <ul className="examples" aria-label="Examples">
          {EXAMPLES.map((text) => <li key={text}><button type="button" onClick={() => onAsk(text)}>{text}</button></li>)}
        </ul>
      )}
    </form>
  );
}

type ChoiceProps = { label: string; all: string; values: string[]; value: string | null; onChange: (value: string | null) => void };

function Choice({ label, all, values, value, onChange }: ChoiceProps) {
  const shown = value && !values.includes(value) ? [value, ...values] : values; // a choice from the address, before the list has arrived
  return (
    <label className="choice">
      <span>{label}</span>
      <select name={label} autoComplete="off" value={value ?? ""} data-set={value ? "" : undefined} onChange={(e) => onChange(e.target.value || null)}>
        <option value="">{all}</option>
        {shown.map((v) => <option key={v}>{v}</option>)}
      </select>
    </label>
  );
}

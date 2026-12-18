import { useRef, type FormEvent } from "react";

const EXAMPLES = [
  "Which mine gets most of its electricity from hydropower stations?",
  "Which mine uses bacteria to treat refractory ore?",
  "Compare the reserves of Fekola and Loulo-Gounkoto",
  "D’où vient l’électricité de la mine d’Essakane ?",
];

type Props = {
  question: string; waiting: boolean; showExamples: boolean; onQuestion: (text: string) => void; onAsk: (text: string) => void;
};

export function QuestionForm({ question, waiting, showExamples, onQuestion, onAsk }: Props) {
  const field = useRef<HTMLTextAreaElement>(null);

  function submit(event?: FormEvent) {
    event?.preventDefault();
    if (question.trim()) onAsk(question.trim());
    else field.current?.focus();
  }

  return (
    <form onSubmit={submit} className="question">
      <label htmlFor="question">Ask about Africa’s mines, in English or French</label>
      <textarea id="question" name="question" ref={field} rows={2} maxLength={500} autoComplete="off" value={question}
        placeholder="What do you want to know?" onChange={(e) => onQuestion(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); submit(); } }} />
      <button type="submit" className="ask" disabled={waiting}>{waiting ? "Searching…" : "Ask"}</button>
      {showExamples && (
        <ul className="examples" aria-label="Examples">
          {EXAMPLES.map((text) => <li key={text}><button type="button" onClick={() => onAsk(text)}>{text}</button></li>)}
        </ul>
      )}
    </form>
  );
}

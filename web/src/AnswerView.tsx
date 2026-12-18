import { useState } from "react";
import type { Answer, Claim, Language, Source } from "./api";
import type { Opened } from "./App";
import { answerText, day, place, precise, searchedText } from "./words";

const WORDS = {
  en: { report: "report of", source: "Source", copied: "Copied words", copy: "Copy the answer with its sources", done: "Copied" },
  fr: { report: "rapport du", source: "Source", copied: "Mots copiés", copy: "Copier la réponse avec ses sources", done: "Copié" },
};

type Props = { answer: Answer; newest: number; opened: Opened | null; onOpen: (claim: Claim) => void; onOpenSource: (source: Source) => void };

/** One answer: the sentences, then their sources. The copied words are folded; the page carries the marks. */
export function AnswerView({ answer, newest, opened, onOpen, onOpenSource }: Props) {
  const { language, claims, notes, look_at } = answer;
  const words = WORDS[language], several = claims.length > 1;
  const searched = searchedText(answer.searched, newest, new Set(claims.map((c) => c.source.report)).size, language);
  const [copied, setCopied] = useState(false);

  async function copy() {
    await navigator.clipboard.writeText(answerText(answer, language));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div lang={language} className="answer">
      <div className="said">
        {claims.map((claim, n) => (
          <p key={claim.text} className="lead" data-shown={opened?.marks === claim.marks ? "" : undefined}>
            {claim.text}
            {several && <button type="button" className="ref" aria-label={`${words.source} ${n + 1}`} onClick={() => onOpen(claim)}>{n + 1}</button>}
          </p>
        ))}
        {notes.map((note, n) => <p key={note} className={claims.length || n ? "note" : "lead"}>{note}</p>)}
      </div>
      {look_at.length > 0 && (
        <ul className="look-at">
          {look_at.map((source) => (
            <li key={`${source.report}-${source.page}-${source.table}`}>
              <button type="button" onClick={() => onOpenSource(source)}>{where(source, language)}</button>
            </li>
          ))}
        </ul>
      )}
      {claims.length > 0 && (
        <div className="sources">
          <ol>
            {claims.map((claim, n) => <SourceItem key={claim.text} claim={claim} n={several ? n + 1 : null} language={language}
              shown={opened?.marks === claim.marks} onOpen={() => onOpen(claim)} />)}
          </ol>
          <button type="button" className="copy" onClick={copy}>{copied ? words.done : words.copy}</button>
        </div>
      )}
      {searched && <p className="searched">{searched}</p>}
    </div>
  );
}

const where = (source: Source, language: Language) => `${source.mine}, ${WORDS[language].report} ${day(source.effective_date, language)}, ${place(source, language)}`;

type ItemProps = { claim: Claim; n: number | null; language: Language; shown: boolean; onOpen: () => void };

function SourceItem({ claim, n, language, shown, onOpen }: ItemProps) {
  const words = WORDS[language];
  return (
    <li data-shown={shown ? "" : undefined}>
      {n !== null && <span className="ref" aria-hidden="true">{n}</span>}
      <div>
        <button type="button" onClick={onOpen} aria-pressed={shown} aria-label={n !== null ? `${words.source} ${n}` : undefined}>{where(precise(claim), language)}</button>
        {claim.note && <span className="note"> {claim.note}.</span>}
        <details>
          <summary>{words.copied} ({claim.quotes.length})</summary>
          {claim.quotes.map((quote) => <p key={quote} lang="en">“{quote}”</p>)}
        </details>
      </div>
    </li>
  );
}

import { useState } from "react";
import type { Answer, Claim, Language, Source } from "./api";
import type { Opened } from "./App";
import { citation, day, place, precise, searchedText } from "./words";

const WORDS = {
  en: { report: "report of", show: "Show on the page", shown: "Shown on the page", copy: "Copy with source", copied: "Copied" },
  fr: { report: "rapport du", show: "Voir sur la page", shown: "Affiché sur la page", copy: "Copier avec la source", copied: "Copié" },
};

type Props = { answer: Answer; newest: number; opened: Opened | null; onOpen: (claim: Claim) => void; onOpenSource: (source: Source) => void };

export function AnswerView({ answer, newest, opened, onOpen, onOpenSource }: Props) {
  const { language, claims, notes, look_at } = answer;
  const searched = searchedText(answer.searched, newest, new Set(claims.map((c) => c.source.report)).size, language);
  return (
    <div lang={language}>
      {claims.map((claim) => (
        <ClaimView key={claim.text} claim={claim} language={language} onOpen={() => onOpen(claim)}
          shown={opened?.marks === claim.marks} />
      ))}
      {notes.map((note, n) => <p key={note} className={claims.length || n ? "note" : "lead"}>{note}</p>)}
      {look_at.length > 0 && (
        <ul className="look-at">
          {look_at.map((source) => (
            <li key={`${source.report}-${source.page}-${source.table}`}>
              <button type="button" onClick={() => onOpenSource(source)}>{source.mine}, {WORDS[language].report} {day(source.effective_date, language)}, {place(source, language)}</button>
            </li>
          ))}
        </ul>
      )}
      {searched && <p className="searched">{searched}</p>}
    </div>
  );
}

type ClaimProps = { claim: Claim; language: Language; shown: boolean; onOpen: () => void };

function ClaimView({ claim, language, shown, onOpen }: ClaimProps) {
  const [copied, setCopied] = useState(false);
  const { source, quotes, note, text } = claim;
  const words = WORDS[language];

  async function copy() {
    await navigator.clipboard.writeText(citation(claim, language));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <article className="claim" data-shown={shown ? "" : undefined}>
      <p className="lead">{text}</p>
      <p className="source">{source.mine}, {words.report} {day(source.effective_date, language)}<br />{place(precise(claim), language)}</p>
      {note && <p className="note">{note}.</p>}
      {quotes.map((quote) => <blockquote key={quote} lang="en"><mark>{quote}</mark></blockquote>)}
      <div className="actions">
        <button type="button" onClick={onOpen} aria-pressed={shown}>{shown ? words.shown : words.show}</button>
        <button type="button" onClick={copy}>{copied ? words.copied : words.copy}</button>
      </div>
    </article>
  );
}

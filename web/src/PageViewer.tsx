import { useEffect, useRef, useState } from "react";
import { pageImage, type Report } from "./api";
import type { Opened } from "./App";
import { day } from "./words";

type Props = { report: Report; opened: Opened; onPage: (page: number) => void; onClose: () => void };

/** A page of the report, with the quoted words marked. */
export function PageViewer({ report, opened, onPage, onClose }: Props) {
  const { page } = opened;
  const [drawn, setDrawn] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const [large, setLarge] = useState(false);
  const area = useRef<HTMLDivElement>(null);
  const first = useRef<HTMLSpanElement>(null);
  const image = pageImage(report.id, page);
  const marks = opened.marks.filter((m) => m.page === page);
  const ready = drawn === image;

  useEffect(() => setFailed(false), [image]);
  useEffect(() => {
    // Only the paper moves. scrollIntoView would also move the window, and on a phone hide the answer.
    const box = area.current, mark = first.current;
    if (ready && box) box.scrollTo({ top: mark ? mark.offsetTop - box.clientHeight / 3 : 0, left: mark ? mark.offsetLeft - 40 : 0 });
  }, [ready, opened.marks, large]);

  return (
    <div className="viewer">
      <header>
        <div>
          <h2>{report.mine}, {day(report.effective_date, "en")}</h2>
          <p>{report.operator}. <a href={`${report.url}#page=${page}`} target="_blank" rel="noreferrer">Open the original PDF</a></p>
        </div>
        <button type="button" onClick={onClose}>All reports</button>
      </header>
      <div className="paper-area" ref={area} tabIndex={0} role="group" aria-label={`Page ${page}`}>
        {failed
          ? <p className="failed">This page cannot be drawn. Download the reports with “uv run mra fetch”, or open the original PDF.</p>
          : (
            <div className="paper" data-large={large ? "" : undefined}>
              <img src={image} width={1400} height={1812} alt={`Page ${page} of the report on ${report.mine}`} onLoad={() => setDrawn(image)} onError={() => setFailed(true)} />
              {ready && marks.map((m, n) => (
                <span key={`${page}-${m.x}-${m.y}`} ref={n ? undefined : first} className="marker" aria-hidden="true"
                  style={{ left: `${m.x * 100}%`, top: `${m.y * 100}%`, width: `${m.width * 100}%`, height: `${m.height * 100}%`, animationDelay: `${n * 180}ms` }} />
              ))}
            </div>
          )}
      </div>
      <footer>
        <button type="button" onClick={() => onPage(page - 1)} disabled={page <= 1} aria-label="Previous page">Previous</button>
        <span>Page {page} of {report.pages}</span>
        <button type="button" onClick={() => onPage(page + 1)} disabled={page >= report.pages} aria-label="Next page">Next</button>
        <button type="button" onClick={() => setLarge(!large)} aria-pressed={large}>{large ? "Fit to width" : "Enlarge"}</button>
      </footer>
    </div>
  );
}

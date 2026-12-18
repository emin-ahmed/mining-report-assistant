import { useRef, type KeyboardEvent, type PointerEvent } from "react";
import { clampPane } from "./words";

export const DEFAULT_PANE = 1 / 3;
const STEP = 0.02;

type Props = { pane: number; onChange: (pane: number, done: boolean) => void };

/** The fold between the desk and the page of the report. Drag it, or move it with the arrow keys. */
export function Divider({ pane, onChange }: Props) {
  const dragging = useRef(false);

  function fraction(event: PointerEvent) {
    const layout = (event.currentTarget as HTMLElement).parentElement!.getBoundingClientRect();
    return clampPane((event.clientX - layout.left) / layout.width);
  }

  function keys(event: KeyboardEvent) {
    const next = { ArrowLeft: pane - STEP, ArrowRight: pane + STEP, Home: DEFAULT_PANE }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    onChange(clampPane(next), true);
  }

  return (
    <div className="divider" role="separator" aria-orientation="vertical" aria-label="Resize the panels" aria-valuemin={22} aria-valuemax={60}
      aria-valuenow={Math.round(pane * 100)} tabIndex={0} title="Drag to resize. Double-click to reset"
      onPointerDown={(e) => { dragging.current = true; e.currentTarget.setPointerCapture(e.pointerId); }}
      onPointerMove={(e) => { if (dragging.current) onChange(fraction(e), false); }}
      onPointerUp={(e) => { dragging.current = false; onChange(fraction(e), true); }}
      onPointerCancel={() => { dragging.current = false; }}
      onDoubleClick={() => onChange(DEFAULT_PANE, true)} onKeyDown={keys} />
  );
}

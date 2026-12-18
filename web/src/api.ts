/** The data of the Python server, and the three requests this page makes. The same shapes are in src/mra/api.py. */

export type Report = {
  id: string; mine: string; country: string; operator: string; effective_date: string; year: number;
  pages: number; url: string; latest: boolean; superseded_by: string | null;
};
export type Source = {
  report: string; mine: string; effective_date: string; table: string | null;
  page: number; page_end: number; section: number; section_title: string;
};
/** Where quoted words are printed. Places are parts of the page, from 0 at the top left to 1. */
export type Mark = { quote: number; page: number; x: number; y: number; width: number; height: number };
export type Claim = { text: string; quotes: string[]; note: string | null; source: Source; marks: Mark[] };
export type Language = "en" | "fr";
/** What was searched, out of everything there is. */
export type Searched = { reports: string[]; passages: number; all_reports: number; all_passages: number };
export type Answer = {
  status: "answered" | "not found" | "unchecked"; language: Language; claims: Claim[]; notes: string[];
  look_at: Source[]; searched: Searched; model: string; seconds: number;
};

const NO_SERVER = "The server does not answer. Start it with “uv run mra serve”, then ask again.";

async function read<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(path, options).catch((error: Error) => {
    throw error.name === "AbortError" ? error : new Error(NO_SERVER);
  });
  if (response.ok) return response.json();
  const body = await response.json().catch(() => null);
  throw new Error(typeof body?.detail === "string" ? body.detail : response.status >= 500 ? NO_SERVER : "The question could not be read. Shorten it and ask again.");
}

export const getReports = () => read<Report[]>("/api/reports");
export const ask = (question: string, signal: AbortSignal) =>
  read<Answer>("/api/answers", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question }), signal,
  });
export const pageImage = (report: string, page: number) => `/api/reports/${encodeURIComponent(report)}/pages/${page}`;

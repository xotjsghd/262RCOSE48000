// 백엔드 API(docs/contract.md) 호출. 서버 주소는 NEXT_PUBLIC_API_URL로 바꿀 수 있다.
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type PageInfo = {
  page: number;
  title: string;
  has_text: boolean;
  has_figure: boolean;
  skip_reason: string | null;
};

export type DocumentInfo = {
  id: string;
  filename: string;
  page_count: number;
  text_pages: number;
  created_at: string;
  pages: PageInfo[];
};

export type SetStatus = "queued" | "processing" | "done" | "failed";

export type SetSummaryItem = {
  id: string;
  start_page: number;
  end_page: number;
  status: SetStatus;
  created_at: string;
};

export type Concept = { id: string; label: string; summary: string; page: number | null };

export type Question = {
  id: string;
  concept_id: string;
  concept: string;
  question: string;
  choices: string[];
};

export type Result = {
  question_id: string;
  choice: number;
  correct: boolean;
  confused: boolean;
  answer: number;
  explanation: string;
  page: number;
  evidence: string;
  evidence_span: [number, number];
};

export type StudySet = {
  id: string;
  document_id: string;
  filename: string;
  start_page: number;
  end_page: number;
  status: SetStatus;
  error: string | null;
  notice: string | null;
  created_at: string;
  concepts: Concept[];
  questions: Question[];
  results: Record<string, Result>;
};

export type Criterion = { type: "definition" | "reason" | "application"; text: string; page: number };

export type Summary = {
  total: number;
  answered: number;
  correct: number;
  confused: number;
  review_candidates: {
    concept_id: string;
    label: string;
    wrong: number;
    confused: number;
    question_ids: string[];
    page: number | null;
    criteria: Criterion[];
  }[];
};

export class ApiError extends Error {}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, init);
  } catch {
    throw new ApiError("서버에 연결할 수 없습니다. 백엔드가 실행 중인지 확인해 주세요.");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : `요청 실패 (${res.status})`;
    throw new ApiError(detail);
  }
  return res.json() as Promise<T>;
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const api = {
  listDocuments: () => request<{ documents: DocumentInfo[] }>("/api/documents"),
  uploadDocument: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<DocumentInfo>("/api/documents", { method: "POST", body: form });
  },
  getDocument: (id: string) => request<DocumentInfo>(`/api/documents/${id}`),
  listSets: (docId: string) => request<{ sets: SetSummaryItem[] }>(`/api/documents/${docId}/sets`),
  createSet: (docId: string, start: number, end: number) =>
    request<StudySet>(`/api/documents/${docId}/sets`, json("POST", { start_page: start, end_page: end })),
  getSet: (id: string) => request<StudySet>(`/api/sets/${id}`),
  retrySet: (id: string) => request<StudySet>(`/api/sets/${id}/retry`, { method: "POST" }),
  submit: (setId: string, questionId: string, choice: number) =>
    request<Result>(`/api/sets/${setId}/attempts`, json("POST", { question_id: questionId, choice })),
  markConfused: (setId: string, questionId: string, confused: boolean) =>
    request<Result>(`/api/sets/${setId}/attempts/${questionId}`, json("PATCH", { confused })),
  summary: (setId: string) => request<Summary>(`/api/sets/${setId}/summary`),
  highlight: (docId: string, page: number, start: number, end: number) =>
    request<{ boxes: [number, number, number, number][] }>(
      `/api/documents/${docId}/pages/${page}/highlight?start=${start}&end=${end}`,
    ),
};

export const pageImageUrl = (docId: string, page: number, size: "thumb" | "full") =>
  `${API_URL}/api/documents/${docId}/pages/${page}/image?w=${size === "thumb" ? 240 : 1200}`;

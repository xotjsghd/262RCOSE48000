// Student API client and the shapes the student screens share (see docs/API.md).

export type FractionValue = { whole: number; num: number; den: number };
export type RawAnswer = { whole: string; num: string; den: string };
export type InputType = "fraction" | "integer";

export const emptyAnswer: RawAnswer = { whole: "", num: "", den: "" };

export type FractionBar = { type?: "fraction_bar"; den?: number; shaded?: number; label?: string | null };
export type SolutionStep = { text: string; diagrams: FractionBar[] };

export type ProgressSummary = {
  xp_total: number;
  xp_today: number;
  daily_goal_xp: number;
  streak_days: number;
  star_pieces: number;
};

export type Reward = {
  lesson_id: string;
  xp_earned: number;
  perfect: boolean;
  star_piece: boolean;
  progress: ProgressSummary;
};

export type LessonType = "story" | "practice" | "challenge";
export type LessonState = "done" | "open" | "locked";

export type PathLesson = {
  id: string;
  type: LessonType;
  title: string;
  episode_id: string | null;
  count: number | null;
  state: LessonState;
};

export type PathUnit = {
  id: string;
  grade: number;
  title: string;
  label: string;
  genre: string;
  standards: string[];
  star_piece: boolean;
  lessons: PathLesson[];
};

export type PathView = {
  units: PathUnit[];
  coming_soon: { grade: number; title: string }[];
  continue_lesson_id: string | null;
  progress: ProgressSummary;
};

export type PracticeProblem = {
  id: string;
  kind: string;
  operation: string;
  operands: FractionValue[];
  input_type: InputType;
  instruction: string;
  expression: string;
};

export type PracticeStarted = {
  practice_id: string;
  lesson_id: string;
  type: LessonType;
  title: string;
  problems: PracticeProblem[];
};

export type PracticeAttempt = {
  result: "correct" | "misconception" | "generic" | "invalid";
  invalid_reason: string | null;
  attempt_no: number;
  next: "continue" | "retry_later" | null;
  answer: FractionValue | null;
  steps: SolutionStep[] | null;
};

export type PracticeCompleted = {
  practice_id: string;
  completed_at: string;
  correct_first: number;
  total: number;
  reward: Reward;
};

export type SpokenAnswer = { heard: string; answer: RawAnswer | null };

// A published comic (GET /episodes). Comics that are not path lessons are free reading, no XP.
export type EpisodeListItem = {
  id: string;
  unit: string;
  genre: string;
  title: string;
  summary: string;
  version: number;
  completed: boolean;
};

const errorMessages: Record<string, string> = {
  unauthorized: "로그인 정보가 올바르지 않거나 세션이 만료되었습니다.",
  forbidden: "이 작업을 수행할 권한이 없습니다.",
  not_found: "요청한 항목을 찾을 수 없습니다.",
  bad_request: "요청 내용을 확인해 주세요.",
  validation_error: "입력 형식이 올바르지 않습니다.",
  question_already_resolved: "이미 해결한 문제입니다.",
  problem_already_resolved: "이미 해결한 문제입니다.",
  play_completed: "이미 완료한 에피소드입니다.",
  practice_completed: "이미 끝낸 연습입니다.",
  questions_unresolved: "아직 풀지 않은 문제가 있습니다.",
  problems_unresolved: "아직 풀지 않은 문제가 있습니다.",
  lesson_locked: "앞의 레슨을 먼저 끝내야 열려요.",
};

export function koreanError(code?: string): string {
  return errorMessages[code ?? ""] ?? "요청을 처리하지 못했습니다. 다시 시도해 주세요.";
}

// Messages for answers that are not graded (they do not count as a try).
export const invalidReasons: Record<string, string> = {
  empty: "답을 입력해 주세요.",
  incomplete: "분자와 분모를 모두 입력해 주세요.",
  not_a_number: "숫자만 입력해 주세요.",
  zero_denominator: "분모는 0이 될 수 없습니다.",
};

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function api<T>(
  path: string,
  token = "",
  method: "GET" | "POST" | "DELETE" = "GET",
  body?: object
): Promise<T> {
  let response: Response;

  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      headers: {
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      ...(body ? { body: JSON.stringify(body) } : {}),
      cache: "no-store",
    });
  } catch {
    throw new Error("백엔드 서버에 연결할 수 없습니다.");
  }

  if (!response.ok) {
    if (response.status === 401 && typeof window !== "undefined") {
      window.sessionStorage.removeItem("mathtoon_access_token");
      window.sessionStorage.removeItem("mathtoon_role");
    }
    const data = (await response.json().catch(() => null)) as {
      error?: { code?: string };
    } | null;
    throw new ApiError(koreanError(data?.error?.code), response.status);
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

// "1 1/4", "5/6" or "3": the way fractions are written in text (MathText stacks them).
export function fractionText(value: FractionValue): string {
  if (value.num === 0) return String(value.whole);
  return `${value.whole ? `${value.whole} ` : ""}${value.num}/${value.den}`;
}

"use client";

import { useCallback, useEffect, useState } from "react";
import AdminPanel from "./AdminPanel";
import ComicPanel, {
  type ComicCut,
  type ComicFractionInputValue,
  type ComicFractionValue,
} from "./ComicPanel";

type FractionValue = ComicFractionValue;
type FractionInputValue = ComicFractionInputValue;
type Cut = ComicCut;

type SceneGroup = {
  cuts: Cut[];
};

type Question = {
  id: string;
  input_type: "fraction" | "integer";
  operation: "add" | "sub";
  operands: FractionValue[];
  misconceptions: {
    rule: string;
    cuts: Cut[];
  }[];
  correct: SceneGroup;
  generic: SceneGroup;
  explanation: SceneGroup;
};

type Episode = {
  id: string;
  title: string;
  summary: string;
  cuts: Cut[];
  questions: Question[];
};

type CatalogItem = {
  id: string;
  label: string;
};

type Catalog = {
  units: CatalogItem[];
  genres: CatalogItem[];
};

type EpisodeListItem = {
  id: string;
  title: string;
  summary: string;
  version: number;
  completed: boolean;
};

type Progress = {
  completed_episodes: {
    episode_id: string;
    completed_at: string;
  }[];
};

type Attempt = {
  result: "correct" | "misconception" | "generic" | "invalid";
  rule: string | null;
  invalid_reason: string | null;
  next: "continue" | "retry" | "explanation" | null;
  answer: FractionValue | null;
};

type Branch = {
  cuts: Cut[];
  index: number;
  questionId: string;
  next: "continue" | "retry" | "explanation";
};

type Screen =
  | "login"
  | "unit"
  | "genre"
  | "episodes"
  | "viewer"
  | "finished"
  | "admin";

const emptyAnswer: FractionInputValue = {
  whole: "",
  num: "",
  den: "",
};

const cardClass =
  "rounded-2xl border border-slate-700 bg-slate-900 p-5";

const buttonClass =
  "rounded-xl bg-amber-400 px-5 py-3 font-bold " +
  "text-slate-950 hover:bg-amber-300 " +
  "disabled:cursor-not-allowed disabled:opacity-40";

// =====================================
// ERROR TRANSLATION
// =====================================

function koreanError(code?: string): string {
  const messages: Record<string, string> = {
    unauthorized:
      "로그인 정보가 올바르지 않거나 세션이 만료되었습니다.",
    forbidden:
      "이 작업을 수행할 권한이 없습니다.",
    not_found:
      "요청한 항목을 찾을 수 없습니다.",
    bad_request:
      "요청 내용을 확인해 주세요.",
    validation_error:
      "입력 형식이 올바르지 않습니다.",
    question_already_resolved:
      "이미 해결한 문제입니다.",
    play_completed:
      "이미 완료한 에피소드입니다.",
    questions_unresolved:
      "아직 풀지 않은 문제가 있습니다.",
  };

  return (
    messages[code ?? ""] ??
    "요청을 처리하지 못했습니다. 다시 시도해 주세요."
  );
}

class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number
  ) {
    super(message);
    this.name = "ApiError";
  }
}

// =====================================
// API CLIENT
// =====================================

async function api<T>(
  path: string,
  token = "",
  method: "GET" | "POST" = "GET",
  body?: object
): Promise<T> {
  let response: Response;

  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      headers: {
        ...(token
          ? { Authorization: `Bearer ${token}` }
          : {}),
        ...(body
          ? { "Content-Type": "application/json" }
          : {}),
      },
      ...(body
        ? { body: JSON.stringify(body) }
        : {}),
      cache: "no-store",
    });
  } catch {
    throw new Error(
      "백엔드 서버에 연결할 수 없습니다."
    );
  }

  if (!response.ok) {
    if (response.status === 401 && typeof window !== "undefined") {
      window.sessionStorage.removeItem("mathtoon_access_token");
      window.sessionStorage.removeItem("mathtoon_role");
    }

    const data = (
      await response.json().catch(() => null)
    ) as {
      error?: {
        code?: string;
      };
    } | null;

    throw new ApiError(
      koreanError(data?.error?.code),
      response.status
    );
  }

  return (await response.json()) as T;
}

// =====================================
// HELPERS
// =====================================

function questionInCut(cut: Cut): string | null {
  for (const bubble of cut.bubbles ?? []) {
    const match = bubble.text.match(
      /\{\{(q\d+)\}\}/
    );

    if (match) {
      return match[1];
    }
  }

  return null;
}

function fractionText(value: FractionValue): string {
  if (value.num === 0) {
    return String(value.whole);
  }

  return (
    `${value.whole ? `${value.whole} ` : ""}` +
    `${value.num}/${value.den}`
  );
}

// =====================================
// MAIN APP
// =====================================

export default function Home() {
  const [authReady, setAuthReady] = useState(false);
  const [screen, setScreen] =
    useState<Screen>("login");

  const [username, setUsername] =
    useState("demo_student");

  const [password, setPassword] =
    useState("");

  const [token, setToken] =
    useState("");

  const [catalog, setCatalog] =
    useState<Catalog>({
      units: [],
      genres: [],
    });

  const [unit, setUnit] =
    useState("");

  const [episodes, setEpisodes] =
    useState<EpisodeListItem[]>([]);

  const [progress, setProgress] =
    useState<Progress>({
      completed_episodes: [],
    });

  const [episode, setEpisode] =
    useState<Episode | null>(null);

  const [playId, setPlayId] =
    useState("");

  const [currentCut, setCurrentCut] =
    useState(0);

  const [panelEntry, setPanelEntry] = useState(0);

  const [feedback, setFeedback] =
    useState<"correct" | "wrong" | null>(null);

  const [feedbackKey, setFeedbackKey] = useState(0);

  const [answers, setAnswers] =
    useState<
      Record<string, FractionInputValue>
    >({});

  const [resolved, setResolved] =
    useState<
      Record<string, FractionValue | null>
    >({});

  const [branch, setBranch] =
    useState<Branch | null>(null);

  const [busy, setBusy] =
    useState(false);

  const [notice, setNotice] =
    useState("");

  function clearAuthentication() {
    window.sessionStorage.removeItem("mathtoon_access_token");
    window.sessionStorage.removeItem("mathtoon_role");
    setToken("");
    setPassword("");
    setEpisode(null);
    setPlayId("");
    setBranch(null);
    setNotice("");
    setScreen("login");
  }

  function report(error: unknown) {
    if (error instanceof ApiError && error.status === 401) {
      clearAuthentication();
    }

    setNotice(
      error instanceof Error
        ? error.message
        : "오류가 발생했습니다."
    );
  }

  useEffect(() => {
    const savedToken = window.sessionStorage.getItem(
      "mathtoon_access_token"
    );
    const savedRole = window.sessionStorage.getItem("mathtoon_role");

    if (
      !savedToken ||
      (savedRole !== "student" && savedRole !== "admin")
    ) {
      window.sessionStorage.removeItem("mathtoon_access_token");
      window.sessionStorage.removeItem("mathtoon_role");
      void Promise.resolve().then(() => setAuthReady(true));
      return;
    }

    if (savedRole === "admin") {
      void Promise.resolve().then(() => {
        setToken(savedToken);
        setScreen("admin");
        setAuthReady(true);
      });
      return;
    }

    void Promise.all([
      api<Catalog>("/catalog", savedToken),
      api<Progress>("/me/progress", savedToken),
    ])
      .then(([nextCatalog, nextProgress]) => {
        setToken(savedToken);
        setCatalog(nextCatalog);
        setProgress(nextProgress);
        setScreen("unit");
      })
      .catch((error: unknown) => {
        if (error instanceof ApiError && error.status === 401) {
          clearAuthentication();
        }
        setNotice(
          error instanceof Error
            ? error.message
            : "오류가 발생했습니다."
        );
      })
      .finally(() => {
        setAuthReady(true);
      });
  }, []);

  // =====================================
  // LOGIN
  // =====================================

  async function login() {
    if (busy || !username || !password) {
      return;
    }

    setBusy(true);
    setNotice("");

    try {
      const auth = await api<{
        access_token: string;
        role: "student" | "admin";
      }>(
        "/auth/login",
        "",
        "POST",
        { username, password }
      );

      // Admin is routed separately
      if (auth.role === "admin") {
        window.sessionStorage.setItem(
          "mathtoon_access_token",
          auth.access_token
        );
        window.sessionStorage.setItem("mathtoon_role", auth.role);
        setToken(auth.access_token);
        setScreen("admin");
        return;
      }

      const [
        nextCatalog,
        nextProgress,
      ] = await Promise.all([
        api<Catalog>(
          "/catalog",
          auth.access_token
        ),
        api<Progress>(
          "/me/progress",
          auth.access_token
        ),
      ]);

      window.sessionStorage.setItem(
        "mathtoon_access_token",
        auth.access_token
      );
      window.sessionStorage.setItem("mathtoon_role", auth.role);
      setToken(auth.access_token);
      setCatalog(nextCatalog);
      setProgress(nextProgress);

      setScreen("unit");
      setPassword("");
    } catch (error) {
      report(error);
    } finally {
      setBusy(false);
    }
  }

  // =====================================
  // GENRE AND EPISODE LIST
  // =====================================

  async function chooseGenre(
    selectedGenre: string
  ) {
    if (busy) return;

    setBusy(true);
    setNotice("");

    try {
      const query = new URLSearchParams({
        unit,
        genre: selectedGenre,
      });

      const [
        items,
        latestProgress,
      ] = await Promise.all([
        api<EpisodeListItem[]>(
          `/episodes?${query.toString()}`,
          token
        ),

        api<Progress>(
          "/me/progress",
          token
        ),
      ]);

      setEpisodes(items);
      setProgress(latestProgress);
      setScreen("episodes");
    } catch (error) {
      report(error);
    } finally {
      setBusy(false);
    }
  }

  // =====================================
  // START EPISODE
  // =====================================

  async function startEpisode(id: string) {
    if (busy) return;

    setBusy(true);
    setNotice("");

    try {
      const path =
        `/episodes/${encodeURIComponent(id)}`;

      const detail = await api<{
        version: number;
        episode: Episode;
      }>(path, token);

      const play = await api<{
        play_id: string;
      }>(
        `${path}/plays`,
        token,
        "POST"
      );

      setEpisode(detail.episode);
      setPlayId(play.play_id);

      setAnswers({});
      setResolved({});
      setCurrentCut(0);
      setPanelEntry((old) => old + 1);
      setFeedback(null);
      setBranch(null);

      setScreen("viewer");
    } catch (error) {
      report(error);
    } finally {
      setBusy(false);
    }
  }

  // =====================================
  // UPDATE ANSWER
  // =====================================

  function updateAnswer(
    id: string,
    field: keyof FractionInputValue,
    value: string
  ) {
    if (!/^\d*$/.test(value)) {
      return;
    }

    setAnswers((old) => ({
      ...old,
      [id]: {
        ...(old[id] ?? emptyAnswer),
        [field]: value,
      },
    }));
  }

  // =====================================
  // SUBMIT ANSWER
  // =====================================

  async function checkAnswer(
    question: Question
  ) {
    if (
      busy ||
      !episode ||
      !playId
    ) {
      return;
    }

    setBusy(true);
    setNotice("");

    try {
      const result = await api<Attempt>(
        `/plays/${encodeURIComponent(playId)}` +
          `/questions/${encodeURIComponent(question.id)}` +
          `/attempts`,
        token,
        "POST",
        {
          input:
            answers[question.id] ??
            emptyAnswer,
        }
      );

      // Invalid input
      if (result.result === "invalid") {
        const reasons: Record<
          string,
          string
        > = {
          empty:
            "답을 입력해 주세요.",
          incomplete:
            "분자와 분모를 모두 입력해 주세요.",
          not_a_number:
            "숫자만 입력해 주세요.",
          zero_denominator:
            "분모는 0이 될 수 없습니다.",
        };

        setNotice(
          reasons[
            result.invalid_reason ?? ""
          ] ??
            "답을 확인해 주세요."
        );

        return;
      }

      if (!result.next) {
        setNotice(
          "채점 결과를 확인할 수 없습니다."
        );

        return;
      }

      // Answer resolved by backend
      if (
        result.next === "continue" ||
        result.next === "explanation"
      ) {
        setResolved((old) => ({
          ...old,
          [question.id]: result.answer,
        }));
      }

      // Choose branch scenes
      const scenes =
        result.next === "continue"
          ? question.correct.cuts
          : result.next ===
              "explanation"
            ? question.explanation.cuts
            : question.misconceptions.find(
                  (m) =>
                    m.rule === result.rule
                )?.cuts ??
              question.generic.cuts;

      setNotice(
        result.next === "continue"
          ? "정답입니다!"
          : result.next === "retry"
            ? "다시 한번 도전해 보세요!"
            : "해설을 확인해 보세요."
      );
      setFeedback(
        result.next === "continue" ? "correct" : "wrong"
      );
      setFeedbackKey((old) => old + 1);

      if (scenes.length > 0) {
        setPanelEntry((old) => old + 1);
        setBranch({
          cuts: scenes,
          index: 0,
          questionId: question.id,
          next: result.next,
        });
      } else if (
        result.next === "retry"
      ) {
        setAnswers((old) => ({
          ...old,
          [question.id]: {
            ...emptyAnswer,
          },
        }));
      } else {
        setPanelEntry((old) => old + 1);
        setCurrentCut((old) =>
          Math.min(
            old + 1,
            episode.cuts.length - 1
          )
        );
      }
    } catch (error) {
      report(error);
    } finally {
      setBusy(false);
    }
  }

  // =====================================
  // NEXT SCENE
  // =====================================

  const nextScene = useCallback(() => {
    if (!episode) return;

    if (!branch) {
      const currentQuestionId = questionInCut(
        episode.cuts[currentCut]
      );
      if (
        currentQuestionId &&
        !Object.prototype.hasOwnProperty.call(
          resolved,
          currentQuestionId
        )
      ) {
        return;
      }

      if (currentCut >= episode.cuts.length - 1) return;
      setPanelEntry((old) => old + 1);
      setFeedback(null);
      setCurrentCut((old) =>
        Math.min(
          old + 1,
          episode.cuts.length - 1
        )
      );

      return;
    }

    if (
      branch.index <
      branch.cuts.length - 1
    ) {
      setPanelEntry((old) => old + 1);
      setFeedback(null);
      setBranch({
        ...branch,
        index: branch.index + 1,
      });

      return;
    }

    const finished = branch;

    setPanelEntry((old) => old + 1);
    setFeedback(null);
    setBranch(null);

    if (finished.next === "retry") {
      setAnswers((old) => ({
        ...old,
        [finished.questionId]: {
          ...emptyAnswer,
        },
      }));
    } else {
      if (currentCut < episode.cuts.length - 1) {
        setCurrentCut((old) => old + 1);
      }
    }
  }, [branch, currentCut, episode, resolved]);

  const previousScene = useCallback(() => {
    if (busy || branch || currentCut <= 0) return;
    setPanelEntry((old) => old + 1);
    setFeedback(null);
    setCurrentCut((old) => Math.max(old - 1, 0));
  }, [branch, busy, currentCut]);

  // =====================================
  // COMPLETE EPISODE
  // =====================================

  async function finishEpisode() {
    if (
      busy ||
      !episode ||
      !playId
    ) {
      return;
    }

    setBusy(true);
    setNotice("");

    try {
      await api(
        `/plays/${encodeURIComponent(playId)}/complete`,
        token,
        "POST"
      );

      const latestProgress =
        await api<Progress>(
          "/me/progress",
          token
        );

      setProgress(latestProgress);
      setScreen("finished");
    } catch (error) {
      report(error);
    } finally {
      setBusy(false);
    }
  }

  // =====================================
  // LOGOUT
  // =====================================

  function logout() {
    window.sessionStorage.removeItem("mathtoon_access_token");
    window.sessionStorage.removeItem("mathtoon_role");
    setToken("");
    setPassword("");
    setEpisode(null);
    setPlayId("");
    setBranch(null);
    setFeedback(null);
    setNotice("");
    setScreen("login");
  }

  // =====================================
  // CURRENT SCENE
  // =====================================

  const cut = episode
    ? branch?.cuts[branch.index] ??
      episode.cuts[currentCut]
    : null;

  const questionId =
    cut && !branch
      ? questionInCut(cut)
      : null;

  const question = questionId
    ? episode?.questions.find(
        (q) => q.id === questionId
      )
    : undefined;

  const isResolved = questionId
    ? Object.prototype.hasOwnProperty.call(
        resolved,
        questionId
      )
    : true;

  const lastCut = episode
    ? currentCut ===
      episode.cuts.length - 1
    : false;

  const allResolved = episode
    ? episode.questions.every(
        (q) =>
          Object.prototype.hasOwnProperty.call(
            resolved,
            q.id
          )
      )
    : false;

  useEffect(() => {
    if (screen !== "viewer") return;

    function handleKeyDown(event: KeyboardEvent) {
      const target = event.target;
      if (
        target instanceof HTMLElement &&
        target.closest(
          "input, textarea, select, [contenteditable='true']"
        )
      ) {
        return;
      }

      if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) {
        return;
      }

      if (event.key === "ArrowLeft") {
        if (!branch && !busy && currentCut > 0) {
          event.preventDefault();
          previousScene();
        }
        return;
      }

      if (event.key === "ArrowRight") {
        const unresolved =
          !branch &&
          questionId !== null &&
          !Object.prototype.hasOwnProperty.call(
            resolved,
            questionId
          );
        if (
          !busy &&
          !unresolved &&
          (branch !== null ||
            (episode !== null &&
              currentCut < episode.cuts.length - 1))
        ) {
          event.preventDefault();
          nextScene();
        }
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [
    screen,
    branch,
    busy,
    currentCut,
    questionId,
    resolved,
    episode,
    previousScene,
    nextScene,
  ]);

  // =====================================
  // PAGE
  // =====================================

  if (!authReady) {
    return (
      <main className="grid min-h-screen place-items-center bg-slate-950 text-white">
        <p role="status">로그인 상태를 확인하고 있어요...</p>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-slate-950 px-4 py-9 text-white">
      <div className="mx-auto max-w-4xl">

        {/* HEADER */}

        <header className="mb-8 flex items-center justify-between gap-3">
          <div>
            <h1 className="text-4xl font-black text-amber-300">
              MathToon
            </h1>

            <p className="mt-1 text-sm text-slate-400">
              수학으로 모험을 떠나자!
            </p>
          </div>

          {screen !== "login" && (
            <button
              onClick={logout}
              className="rounded-lg border border-slate-600 px-3 py-2 text-sm"
            >
              로그아웃
            </button>
          )}
        </header>

        {/* NOTICE */}

        {notice && (
          <div
            role="alert"
            className="mb-5 rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-amber-100"
          >
            {notice}
          </div>
        )}

        {/* LOGIN */}

        {screen === "login" && (
          <section className={cardClass}>
            <h2 className="mb-2 text-2xl font-bold">
              로그인
            </h2>

            <p className="mb-5 text-sm text-slate-400">
              학생 또는 관리자 계정으로 로그인하세요.
            </p>

            <form
              onSubmit={(event) => {
                event.preventDefault();
                void login();
              }}
              className="grid gap-3"
            >
              <label className="text-sm">
                아이디

                <input
                  className="mt-1 w-full rounded-lg border border-slate-600 bg-slate-800 p-3"
                  value={username}
                  onChange={(e) =>
                    setUsername(
                      e.target.value
                    )
                  }
                  autoComplete="username"
                />
              </label>

              <label className="text-sm">
                비밀번호

                <input
                  className="mt-1 w-full rounded-lg border border-slate-600 bg-slate-800 p-3"
                  type="password"
                  value={password}
                  onChange={(e) =>
                    setPassword(
                      e.target.value
                    )
                  }
                  autoComplete="current-password"
                />
              </label>

              <div className="flex flex-wrap gap-3">
                <button
                  type="submit"
                  disabled={
                    busy ||
                    !username ||
                    !password
                  }
                  className={buttonClass}
                >
                  {busy
                    ? "로그인 중..."
                    : "로그인"}
                </button>

                <button
                  type="button"
                  onClick={() =>
                    setUsername(
                      "demo_student"
                    )
                  }
                  className="rounded-xl border border-slate-600 px-5 py-3"
                >
                  데모 학생 계정
                </button>
              </div>

              <p className="text-xs text-slate-400">
                데모 계정의 비밀번호는 팀에서 설정한 값을 입력하세요.
              </p>
            </form>
          </section>
        )}

        {/* UNIT SELECTION */}

        {screen === "unit" && (
          <section className={cardClass}>
            <h2 className="mb-5 text-2xl font-bold">
              학습 단원 선택
            </h2>

            <div className="grid gap-3 sm:grid-cols-2">
              {catalog.units.map(
                (item) => (
                  <button
                    key={item.id}
                    className="rounded-xl border border-slate-600 p-5 text-left hover:border-amber-400"
                    onClick={() => {
                      setUnit(item.id);
                      setScreen(
                        "genre"
                      );
                    }}
                  >
                    📚 {item.label}
                  </button>
                )
              )}
            </div>

            {catalog.units.length ===
              0 && (
              <p>
                등록된 단원이 없습니다.
              </p>
            )}
          </section>
        )}

        {/* GENRE SELECTION */}

        {screen === "genre" && (
          <section className={cardClass}>
            <button
              onClick={() =>
                setScreen("unit")
              }
              className="mb-5 text-slate-300"
            >
              ← 단원 선택
            </button>

            <h2 className="mb-5 text-2xl font-bold">
              이야기 장르 선택
            </h2>

            <div className="grid gap-3 sm:grid-cols-2">
              {catalog.genres.map(
                (item) => (
                  <button
                    key={item.id}
                    disabled={busy}
                    className="rounded-xl border border-slate-600 p-5 text-left hover:border-amber-400 disabled:opacity-50"
                    onClick={() =>
                      void chooseGenre(
                        item.id
                      )
                    }
                  >
                    🏰 {item.label}
                  </button>
                )
              )}
            </div>
          </section>
        )}

        {/* EPISODE LIST */}

        {screen === "episodes" && (
          <section className={cardClass}>
            <button
              onClick={() =>
                setScreen("genre")
              }
              className="mb-5 text-slate-300"
            >
              ← 장르 선택
            </button>

            <h2 className="mb-5 text-2xl font-bold">
              에피소드 선택
            </h2>

            <div className="space-y-3">
              {episodes.map(
                (item) => {
                  const done =
                    item.completed ||
                    progress.completed_episodes.some(
                      (p) =>
                        p.episode_id ===
                        item.id
                    );

                  return (
                    <button
                      key={item.id}
                      disabled={busy}
                      onClick={() =>
                        void startEpisode(
                          item.id
                        )
                      }
                      className="block w-full rounded-xl border border-slate-600 p-5 text-left hover:border-amber-400 disabled:opacity-50"
                    >
                      <div className="flex justify-between gap-2">
                        <strong>
                          {item.title}
                        </strong>

                        <span className="text-sm text-amber-300">
                          {done
                            ? "완료 ✓"
                            : "시작 →"}
                        </span>
                      </div>

                      <p className="mt-2 text-sm text-slate-400">
                        {item.summary}
                      </p>

                      <p className="mt-2 text-xs text-slate-500">
                        Version{" "}
                        {item.version}
                      </p>
                    </button>
                  );
                }
              )}

              {episodes.length ===
                0 && (
                <p className="text-slate-300">
                  아직 공개된 에피소드가 없습니다.
                  관리자의 승인을 기다려 주세요.
                </p>
              )}
            </div>
          </section>
        )}

        {/* GAME VIEWER */}

        {screen === "viewer" &&
          episode &&
          cut && (
            <>
              <button
                onClick={() => {
                  setBranch(null);
                  setScreen(
                    "episodes"
                  );
                }}
                className="mb-4 text-sm text-slate-300"
              >
                ← 에피소드 목록
              </button>

              <h2 className="mb-5 text-xl font-bold">
                {episode.title}
              </h2>

              {/* PROGRESS */}

              <div className="mb-5">
                <div className="mb-2 flex justify-between text-sm text-slate-400">
                  <span>
                    에피소드 진행도
                  </span>

                  <span>
                    {currentCut + 1} /{" "}
                    {episode.cuts.length}
                  </span>
                </div>

                <div className="h-3 overflow-hidden rounded-full bg-slate-700">
                  <div
                    className="h-full bg-amber-400"
                    style={{
                      width: `${
                        ((currentCut +
                          1) *
                          100) /
                        episode.cuts
                          .length
                      }%`,
                    }}
                  />
                </div>
              </div>

              {/* COMIC */}

              <ComicPanel
                key={panelEntry}
                cut={cut}
                answers={answers}
                updateAnswer={
                  updateAnswer
                }
                resolved={resolved}
                questions={
                  episode.questions
                }
                feedback={feedback}
                feedbackKey={feedbackKey}
                onNavigate={(direction) =>
                  direction === "next"
                    ? nextScene()
                    : previousScene()
                }
              />

              {/* QUESTION */}

              {question && (
                <section
                  className={`${cardClass} mt-5`}
                >
                  <h3 className="text-xl font-bold text-amber-300">
                    수학 문제{" "}
                    {question.id.toUpperCase()}
                  </h3>

                  <p className="my-3 text-xl">
                    {question.operands
                      .map(
                        fractionText
                      )
                      .join(
                        question.operation ===
                          "add"
                          ? " + "
                          : " − "
                      )}{" "}
                    = ?
                  </p>

                  {!isResolved ? (
                    <button
                      onClick={() =>
                        void checkAnswer(
                          question
                        )
                      }
                      disabled={busy}
                      className={
                        buttonClass
                      }
                    >
                      {busy
                        ? "확인 중..."
                        : "정답 확인"}
                    </button>
                  ) : (
                    <p className="text-green-300">
                      문제 해결 완료!
                    </p>
                  )}
                </section>
              )}

              {/* BRANCH SCENE */}

              {branch && (
                <p className="mt-4 rounded-xl border border-indigo-400/30 bg-indigo-500/10 p-3 text-center">
                  {branch.next ===
                  "retry"
                    ? "오답 장면"
                    : branch.next ===
                        "continue"
                      ? "정답 장면"
                      : "풀이 장면"}

                  {` · ${
                    branch.index +
                    1
                  }/${
                    branch.cuts
                      .length
                  }`}
                </p>
              )}

              {/* NAVIGATION */}

              <div className="mt-6 flex items-center justify-between gap-3">
                <button
                  className="rounded-xl bg-slate-700 px-5 py-3 disabled:opacity-30"
                  disabled={
                    busy ||
                    !!branch ||
                    currentCut ===
                      0
                  }
                  onClick={previousScene}
                >
                  ← 이전
                </button>

                {lastCut &&
                !branch ? (
                  <button
                    className={
                      buttonClass
                    }
                    disabled={
                      busy ||
                      !allResolved ||
                      !isResolved
                    }
                    onClick={() =>
                      void finishEpisode()
                    }
                  >
                    에피소드 완료
                  </button>
                ) : (
                  <button
                    className={
                      buttonClass
                    }
                    disabled={
                      busy ||
                      (!branch &&
                        !isResolved)
                    }
                    onClick={
                      nextScene
                    }
                  >
                    다음 →
                  </button>
                )}
              </div>
            </>
          )}

        {/* COMPLETION */}

        {screen === "finished" && (
          <section
            className={`${cardClass} text-center`}
          >
            <div className="mb-4 flex animate-pulse justify-center gap-2 text-5xl">
              {Array.from(
                {
                  length: Math.max(
                    1,
                    Math.min(progress.completed_episodes.length, 5)
                  ),
                },
                (_, index) => (
                  <span
                    className="inline-block animate-bounce text-amber-300"
                    style={{ animationDelay: `${index * 100}ms` }}
                    key={index}
                  >
                    ⭐
                  </span>
                )
              )}
            </div>

            <h2 className="text-3xl font-bold text-amber-300">
              에피소드 완료!
            </h2>

            <p className="my-5 text-slate-300">
              모든 문제를 해결했습니다.
              축하합니다!
            </p>

            <p className="mb-5 text-amber-200">
              지금까지 별 {progress.completed_episodes.length}개를 모았어요!
            </p>

            <button
              className={
                buttonClass
              }
              onClick={() =>
                setScreen(
                  "episodes"
                )
              }
            >
              에피소드 목록으로
            </button>
          </section>
        )}

        {/* ADMIN PANEL */}

{screen === "admin" && (
  <AdminPanel token={token} />
)}
      </div>
    </main>
  );
}


"use client";

import {
  useEffect,
  useState,
  type Dispatch,
  type SetStateAction,
} from "react";

// =====================================
// TYPES
// =====================================

type Character = {
  id: string;
  expression: string;
  pose: string;
  position: string;
};

type Bubble = {
  speaker: string;
  text: string;
};

type Diagram = {
  type?: string;
  den?: number;
  shaded?: number;
  label?: string;
};

type Cut = {
  id: string;
  background: string;
  characters: Character[];
  bubbles: Bubble[];
  diagrams?: Diagram[];
};

type FractionValue = {
  whole: number;
  num: number;
  den: number;
};

type FractionAnswer = {
  whole: string;
  num: string;
  den: string;
};

type SceneGroup = {
  cuts: Cut[];
};

type Misconception = {
  rule: string;
  cuts: Cut[];
};

type Question = {
  id: string;
  input_type: string;
  operation: string;
  operands: FractionValue[];
  misconceptions: Misconception[];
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

type Answers = Record<string, FractionAnswer>;

type AttemptResponse = {
  result: "correct" | "misconception" | "generic" | "invalid";
  rule: string | null;
  invalid_reason: string | null;
  attempt_no: number;
  next: "continue" | "retry" | "explanation" | null;
  answer: FractionValue | null;
};

type Branch = {
  cuts: Cut[];
  index: number;
  next: "continue" | "retry" | "explanation";
  result: string;
  questionId: string;
};

type LoginResponse = {
  access_token: string;
  token_type: string;
  role: string;
};

type PlayResponse = {
  play_id: string;
  episode_id: string;
  episode_version: number;
};

type ApiError = {
  error?: {
    code?: string;
    message?: string;
  };
};

const emptyAnswer: FractionAnswer = {
  whole: "",
  num: "",
  den: "",
};

// =====================================
// CHARACTER AND SCENE SETTINGS
// =====================================

const characterNames: Record<string, string> = {
  hero: "파이",
  buddy: "루트",
};

function getBackground(background: string): string {
  switch (background) {
    case "bg_dungeon_gate":
      return "linear-gradient(135deg, #172554, #334155)";

    case "bg_potion_room":
      return "linear-gradient(135deg, #312e81, #78350f)";

    case "bg_dungeon_hall":
      return "linear-gradient(135deg, #1e293b, #312e81)";

    default:
      return "linear-gradient(135deg, #1e293b, #334155)";
  }
}

function getQuestionId(cut: Cut): string | null {
  for (const bubble of cut.bubbles) {
    const match = bubble.text.match(/\{\{(q\d+)\}\}/);

    if (match) {
      return match[1];
    }
  }

  return null;
}

function formatFraction(value: FractionValue): string {
  const whole = value.whole ? `${value.whole} ` : "";

  if (value.num === 0) {
    return String(value.whole);
  }

  return `${whole}${value.num}/${value.den}`;
}

function answerFromValue(value: FractionValue): FractionAnswer {
  return {
    whole: value.whole ? String(value.whole) : "",
    num: value.num ? String(value.num) : "",
    den: value.num ? String(value.den) : "",
  };
}

// =====================================
// API CONNECTION
// =====================================

async function apiRequest<T>(
  path: string,
  options: {
    method?: "GET" | "POST";
    token?: string;
    body?: object;
  } = {}
): Promise<T> {
  const headers: Record<string, string> = {};

  if (options.token) {
    headers.Authorization = `Bearer ${options.token}`;
  }

  if (options.body) {
    headers["Content-Type"] = "application/json";
  }

  const response = await fetch(`/api/v1${path}`, {
    method: options.method ?? "GET",
    headers,
    ...(options.body
      ? { body: JSON.stringify(options.body) }
      : {}),
  });

  const data: unknown = await response.json().catch(() => null);

  if (!response.ok) {
    const errorData = data as ApiError | null;

    throw new Error(
      errorData?.error?.message ??
        `Backend request failed (HTTP ${response.status})`
    );
  }

  return data as T;
}

// =====================================
// FRACTION ANSWER INPUT
// =====================================

function FractionInput({
  questionId,
  answers,
  setAnswers,
  resolvedAnswer,
  locked,
}: {
  questionId: string;
  answers: Answers;
  setAnswers: Dispatch<SetStateAction<Answers>>;
  resolvedAnswer?: FractionValue | null;
  locked: boolean;
}) {
  const answer = resolvedAnswer
    ? answerFromValue(resolvedAnswer)
    : answers[questionId] ?? emptyAnswer;

  function updateAnswer(
    field: keyof FractionAnswer,
    value: string
  ) {
    if (locked) return;

    if (!/^\d*$/.test(value)) return;

    setAnswers((previous) => ({
      ...previous,
      [questionId]: {
        ...(previous[questionId] ?? emptyAnswer),
        [field]: value,
      },
    }));
  }

  const inputStyle =
    "w-16 rounded-lg border-2 border-amber-400 " +
    "bg-white p-2 text-center text-lg font-bold " +
    "text-slate-900 outline-none focus:border-indigo-500 " +
    "disabled:bg-slate-200";

  return (
    <span className="mx-2 my-2 inline-flex items-center gap-3 rounded-xl bg-amber-100 p-3 align-middle">
      <label className="flex flex-col items-center gap-2 text-xs text-slate-700">
        정수
        <input
          type="text"
          inputMode="numeric"
          aria-label={`${questionId} whole number`}
          placeholder="0"
          value={answer.whole}
          disabled={locked}
          onChange={(event) =>
            updateAnswer("whole", event.target.value)
          }
          className={inputStyle}
        />
      </label>

      <span className="flex flex-col items-center gap-2">
        <input
          type="text"
          inputMode="numeric"
          aria-label={`${questionId} numerator`}
          placeholder="분자"
          value={answer.num}
          disabled={locked}
          onChange={(event) =>
            updateAnswer("num", event.target.value)
          }
          className={inputStyle}
        />

        <span className="h-0.5 w-full bg-slate-900" />

        <input
          type="text"
          inputMode="numeric"
          aria-label={`${questionId} denominator`}
          placeholder="분모"
          value={answer.den}
          disabled={locked}
          onChange={(event) =>
            updateAnswer("den", event.target.value)
          }
          className={inputStyle}
        />
      </span>
    </span>
  );
}

// =====================================
// DIALOGUE RENDERER
// =====================================

function BubbleText({
  text,
  answers,
  setAnswers,
  resolved,
}: {
  text: string;
  answers: Answers;
  setAnswers: Dispatch<SetStateAction<Answers>>;
  resolved: Record<string, FractionValue | null>;
}) {
  const parts = text.split(/(\{\{q\d+\}\})/g);

  return (
    <>
      {parts.map((part, index) => {
        if (!/^\{\{q\d+\}\}$/.test(part)) {
          return <span key={index}>{part}</span>;
        }

        const questionId = part.slice(2, -2);

        const locked = Object.prototype.hasOwnProperty.call(
          resolved,
          questionId
        );

        return (
          <FractionInput
            key={index}
            questionId={questionId}
            answers={answers}
            setAnswers={setAnswers}
            resolvedAnswer={resolved[questionId]}
            locked={locked}
          />
        );
      })}
    </>
  );
}

// =====================================
// FRACTION DIAGRAM
// =====================================

function FractionDiagram({ diagram }: { diagram: Diagram }) {
  const den = diagram.den ?? 0;
  const shaded = diagram.shaded ?? 0;

  if (!Number.isInteger(den) || den < 1 || den > 24) {
    return null;
  }

  return (
    <div className="rounded-xl bg-white/90 p-4 text-slate-900">
      {diagram.label && (
        <p className="mb-2 text-sm font-semibold">
          {diagram.label}
        </p>
      )}

      <div className="flex overflow-hidden rounded border border-slate-500">
        {Array.from({ length: den }, (_, index) => (
          <div
            key={index}
            className={
              "h-9 min-w-0 flex-1 border-r border-slate-400 last:border-r-0 " +
              (index < shaded ? "bg-amber-400" : "bg-white")
            }
          />
        ))}
      </div>
    </div>
  );
}

// =====================================
// MAIN APPLICATION
// =====================================

export default function Home() {
  const [episode, setEpisode] = useState<Episode | null>(
    null
  );

  const [currentCut, setCurrentCut] = useState(0);

  const [answers, setAnswers] = useState<Answers>({});

  const [resolved, setResolved] = useState<
    Record<string, FractionValue | null>
  >({});

  const [branch, setBranch] = useState<Branch | null>(null);

  const [mode, setMode] = useState<"preview" | "live">(
    "preview"
  );

  const [username, setUsername] = useState("demo_student");
  const [password, setPassword] = useState("");

  const [token, setToken] = useState("");
  const [playId, setPlayId] = useState("");

  const [busy, setBusy] = useState(false);
  const [completed, setCompleted] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  // LOAD LOCAL EPISODE

  useEffect(() => {
    fetch("/data/episode.json")
      .then((response) => {
        if (!response.ok) {
          throw new Error("Episode JSON not found");
        }

        return response.json();
      })
      .then((data: Episode) => {
        setEpisode(data);
      })
      .catch(() => {
        setError("에피소드를 불러올 수 없습니다.");
      });
  }, []);

  function resetProgress() {
    setCurrentCut(0);
    setAnswers({});
    setResolved({});
    setBranch(null);
    setCompleted(false);
    setNotice("");
  }

  // =====================================
  // LOGIN AND START REAL PLAY
  // =====================================

  async function connectBackend() {
    if (!episode || busy) return;

    setBusy(true);
    setNotice("");

    try {
      const login = await apiRequest<LoginResponse>(
        "/auth/login",
        {
          method: "POST",
          body: {
            username,
            password,
          },
        }
      );

      const episodeResponse = await apiRequest<{
        version: number;
        episode: Episode;
      }>(
        `/episodes/${encodeURIComponent(episode.id)}`,
        { token: login.access_token }
      );

      const play = await apiRequest<PlayResponse>(
        `/episodes/${encodeURIComponent(episode.id)}/plays`,
        {
          method: "POST",
          token: login.access_token,
        }
      );

      setToken(login.access_token);
      setPlayId(play.play_id);
      setEpisode(episodeResponse.episode);
      resetProgress();
      setMode("live");
      setNotice("백엔드 연결 성공! 게임을 시작합니다.");
    } catch (err) {
      setNotice(
        err instanceof Error
          ? `백엔드 연결 실패: ${err.message}`
          : "백엔드 연결에 실패했습니다."
      );
    } finally {
      setBusy(false);
    }
  }

  // =====================================
  // SUBMIT ANSWER TO BACKEND
  // =====================================

  async function submitAnswer(questionId: string) {
    if (!episode || !token || !playId || busy || branch) {
      return;
    }

    const question = episode.questions.find(
      (item) => item.id === questionId
    );

    if (!question) {
      setNotice("문제를 찾을 수 없습니다.");
      return;
    }

    const input = answers[questionId] ?? emptyAnswer;

    setBusy(true);
    setNotice("");

    try {
      const response = await apiRequest<AttemptResponse>(
        `/plays/${encodeURIComponent(playId)}/questions/${encodeURIComponent(questionId)}/attempts`,
        {
          method: "POST",
          token,
          body: { input },
        }
      );

      // INVALID INPUT

      if (response.result === "invalid") {
        const reasons: Record<string, string> = {
          empty: "답을 입력해 주세요.",
          incomplete: "분자와 분모를 모두 입력해 주세요.",
          not_a_number: "숫자만 입력해 주세요.",
          zero_denominator: "분모는 0이 될 수 없습니다.",
        };

        setNotice(
          reasons[response.invalid_reason ?? ""] ??
            "답을 다시 확인해 주세요."
        );

        return;
      }

      if (!response.next) {
        setNotice("답변 결과를 처리할 수 없습니다.");
        return;
      }

      // RESOLVE QUESTION ONLY WHEN BACKEND SAYS SO

      if (
        response.next === "continue" ||
        response.next === "explanation"
      ) {
        setResolved((previous) => ({
          ...previous,
          [questionId]: response.answer,
        }));
      }

      let scenes: Cut[] = [];

      // CORRECT ANSWER

      if (response.next === "continue") {
        scenes = question.correct.cuts;
        setNotice("정답입니다! 잘했어요!");
      }

      // FIRST WRONG ANSWER

      if (response.next === "retry") {
        const matchingMisconception =
          response.result === "misconception"
            ? question.misconceptions.find(
                (item) => item.rule === response.rule
              )
            : undefined;

        scenes =
          matchingMisconception?.cuts ??
          question.generic.cuts;

        setNotice("다시 한번 생각해 볼까요?");
      }

      // SECOND WRONG ANSWER

      if (response.next === "explanation") {
        scenes = question.explanation.cuts;
        setNotice("루트의 풀이를 확인해 보세요.");
      }

      if (scenes.length > 0) {
        setBranch({
          cuts: scenes,
          index: 0,
          next: response.next,
          result: response.result,
          questionId,
        });
      } else {
        // No branch scenes: finish the transition directly.
        if (response.next === "retry") {
          setAnswers((previous) => ({
            ...previous,
            [questionId]: { ...emptyAnswer },
          }));
        } else {
          setCurrentCut((index) =>
            Math.min(index + 1, episode.cuts.length - 1)
          );
        }
      }
    } catch (err) {
      setNotice(
        err instanceof Error
          ? `답안 제출 실패: ${err.message}`
          : "답안을 제출할 수 없습니다."
      );
    } finally {
      setBusy(false);
    }
  }

  // =====================================
  // BRANCH SCENE NAVIGATION
  // =====================================

  function advanceBranch() {
    if (!branch || !episode) return;

    if (branch.index < branch.cuts.length - 1) {
      setBranch({
        ...branch,
        index: branch.index + 1,
      });

      return;
    }

    const finishedBranch = branch;
    setBranch(null);

    if (finishedBranch.next === "retry") {
      setAnswers((previous) => ({
        ...previous,
        [finishedBranch.questionId]: {
          ...emptyAnswer,
        },
      }));

      setNotice("다시 답을 입력해 보세요.");
    } else {
      setCurrentCut((index) =>
        Math.min(index + 1, episode.cuts.length - 1)
      );
    }
  }

  // =====================================
  // RESTART EPISODE
  // =====================================

  async function restartEpisode() {
    if (!episode || busy) return;

    if (mode === "preview") {
      resetProgress();
      return;
    }

    if (!token) return;

    setBusy(true);

    try {
      const play = await apiRequest<PlayResponse>(
        `/episodes/${encodeURIComponent(episode.id)}/plays`,
        {
          method: "POST",
          token,
        }
      );

      setPlayId(play.play_id);
      resetProgress();
      setNotice("새로운 게임을 시작했습니다.");
    } catch (err) {
      setNotice(
        err instanceof Error
          ? err.message
          : "게임을 다시 시작할 수 없습니다."
      );
    } finally {
      setBusy(false);
    }
  }

  // =====================================
  // COMPLETE EPISODE
  // =====================================

  async function completeEpisode() {
    if (!playId || !token || busy) return;

    setBusy(true);

    try {
      await apiRequest(
        `/plays/${encodeURIComponent(playId)}/complete`,
        {
          method: "POST",
          token,
        }
      );

      setCompleted(true);
      setNotice("축하합니다! 에피소드를 완료했습니다!");
    } catch (err) {
      setNotice(
        err instanceof Error
          ? err.message
          : "에피소드를 완료할 수 없습니다."
      );
    } finally {
      setBusy(false);
    }
  }

  // =====================================
  // LOADING AND ERROR
  // =====================================

  if (error) {
    return (
      <main className="min-h-screen bg-slate-950 p-10 text-red-400">
        {error}
      </main>
    );
  }

  if (!episode) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-slate-950 text-xl text-white">
        Loading MathToon...
      </main>
    );
  }

  // =====================================
  // CURRENT SCENE
  // =====================================

  const mainCut = episode.cuts[currentCut];

  const cut = branch
    ? branch.cuts[branch.index]
    : mainCut;

  const questionId = branch
    ? null
    : getQuestionId(mainCut);

  const question = questionId
    ? episode.questions.find(
        (item) => item.id === questionId
      )
    : undefined;

  const questionResolved = questionId
    ? Object.prototype.hasOwnProperty.call(
        resolved,
        questionId
      )
    : false;

  const blocked =
    mode === "live" &&
    questionId !== null &&
    !questionResolved;

  const isLastCut = currentCut === episode.cuts.length - 1;

  const background = getBackground(cut.background);

  // =====================================
  // RENDER
  // =====================================

  return (
    <main className="min-h-screen bg-slate-950 px-5 py-10 text-white">
      <div className="mx-auto max-w-4xl">

        {/* HEADER */}

        <header className="mb-8 text-center">
          <h1 className="text-5xl font-black text-amber-300">
            MathToon
          </h1>

          <p className="mt-3 text-lg font-semibold">
            {episode.title}
          </p>

          <p className="mt-2 text-sm text-slate-400">
            수학으로 모험을 떠나자!
          </p>

          <div className="mt-4">
            <span className="rounded-full border border-amber-400/30 bg-amber-400/10 px-4 py-2 text-xs text-amber-200">
              {mode === "preview"
                ? "미리보기 모드"
                : "실제 플레이 모드"}
            </span>
          </div>
        </header>

        {/* BACKEND LOGIN */}

        {mode === "preview" && (
          <section className="mb-7 rounded-2xl border border-slate-700 bg-slate-900 p-5">
            <h2 className="text-lg font-bold text-amber-300">
              백엔드 연결
            </h2>

            <p className="mt-2 text-sm text-slate-400">
              백엔드가 준비되면 로그인하여 정답 확인과
              학습 기록 기능을 사용할 수 있습니다.
              지금은 미리보기로 화면을 확인할 수 있습니다.
            </p>

            <form
              onSubmit={(event) => {
                event.preventDefault();
                void connectBackend();
              }}
              className="mt-4 flex flex-wrap gap-3"
            >
              <input
                type="text"
                aria-label="Username"
                placeholder="Username"
                autoComplete="username"
                value={username}
                onChange={(event) =>
                  setUsername(event.target.value)
                }
                className="min-w-0 flex-1 rounded-xl border border-slate-600 bg-slate-800 p-3 text-white"
              />

              <input
                type="password"
                aria-label="Password"
                placeholder="Password"
                autoComplete="current-password"
                value={password}
                onChange={(event) =>
                  setPassword(event.target.value)
                }
                className="min-w-0 flex-1 rounded-xl border border-slate-600 bg-slate-800 p-3 text-white"
              />

              <button
                type="submit"
                disabled={busy || !username || !password}
                className="rounded-xl bg-indigo-500 px-5 py-3 font-bold text-white disabled:opacity-40"
              >
                {busy ? "연결 중..." : "로그인"}
              </button>
            </form>
          </section>
        )}

        {/* NOTICE */}

        {notice && (
          <div
            role="status"
            className="mb-5 rounded-xl border border-amber-400/30 bg-amber-400/10 p-4 text-sm text-amber-100"
          >
            {notice}
          </div>
        )}

        {/* PROGRESS */}

        <div className="mb-5">
          <div className="mb-2 flex justify-between text-sm text-slate-400">
            <span>에피소드 진행도</span>

            <span>
              {currentCut + 1} / {episode.cuts.length}
            </span>
          </div>

          <div className="h-3 overflow-hidden rounded-full bg-slate-700">
            <div
              className="h-full rounded-full bg-amber-400 transition-all duration-300"
              style={{
                width: `${
                  ((currentCut + 1) /
                    episode.cuts.length) *
                  100
                }%`,
              }}
            />
          </div>
        </div>

        {/* GAME PANEL */}

        <section
          className="overflow-hidden rounded-3xl border border-indigo-400/30 p-6 shadow-2xl"
          style={{ background }}
        >
          {/* SCENE INFO */}

          <div className="mb-8 flex items-center justify-between gap-3">
            <span className="rounded-full bg-black/40 px-4 py-2 text-xs">
              {cut.background.replaceAll("_", " ")}
            </span>

            <span className="text-sm font-bold text-amber-200">
              {branch
                ? `BONUS SCENE ${branch.index + 1}/${branch.cuts.length}`
                : `SCENE ${currentCut + 1}`}
            </span>
          </div>

          {/* CHARACTERS */}

          <div className="grid min-h-52 grid-cols-3 items-end gap-3">
            {(["left", "center", "right"] as const).map(
              (position) => {
                const character = cut.characters.find(
                  (item) => item.position === position
                );

                return (
                  <div key={position} className="text-center">
                    {character && (
                      <div className="rounded-2xl border border-white/10 bg-white/10 p-4 backdrop-blur-sm">
                        <div className="text-6xl">
                          {character.id === "hero"
                            ? "🧙"
                            : "🔥"}
                        </div>

                        <p className="mt-3 font-bold text-amber-200">
                          {characterNames[character.id] ??
                            character.id}
                        </p>

                        <p className="mt-1 text-xs text-slate-300">
                          {character.expression}
                        </p>
                      </div>
                    )}
                  </div>
                );
              }
            )}
          </div>

          {/* DIALOGUES */}

          <div className="mt-8 space-y-4">
            {cut.bubbles.map((bubble, index) => {
              const isNarrator =
                bubble.speaker === "narrator";

              return (
                <div
                  key={index}
                  className={
                    isNarrator
                      ? "rounded-2xl border border-white/10 bg-black/50 p-5 text-center text-slate-100"
                      : "rounded-2xl bg-white p-5 text-slate-900 shadow-lg"
                  }
                >
                  {!isNarrator && (
                    <p className="mb-2 font-bold text-indigo-600">
                      {characterNames[bubble.speaker] ??
                        bubble.speaker}
                    </p>
                  )}

                  <p className="text-lg leading-relaxed">
                    <BubbleText
                      text={bubble.text}
                      answers={answers}
                      setAnswers={setAnswers}
                      resolved={resolved}
                    />
                  </p>
                </div>
              );
            })}
          </div>

          {/* FRACTION DIAGRAMS */}

          {cut.diagrams && cut.diagrams.length > 0 && (
            <div className="mt-5 space-y-3">
              {cut.diagrams.map((diagram, index) => (
                <FractionDiagram
                  key={index}
                  diagram={diagram}
                />
              ))}
            </div>
          )}
        </section>

        {/* QUESTION CONTROLS */}

        {!branch && question && (
          <section className="mt-6 rounded-2xl border border-amber-400/30 bg-slate-900 p-5">
            <h2 className="text-xl font-bold text-amber-300">
              수학 문제 {question.id.toUpperCase()}
            </h2>

            <p className="mt-3 text-2xl font-bold">
              {question.operands
                .map(formatFraction)
                .join(
                  question.operation === "add"
                    ? " + "
                    : " − "
                )}
              {" = ?"}
            </p>

            {mode === "live" && !questionResolved && (
              <button
                onClick={() =>
                  void submitAnswer(question.id)
                }
                disabled={busy}
                className="mt-5 rounded-xl bg-amber-400 px-7 py-3 font-bold text-slate-950 hover:bg-amber-300 disabled:opacity-50"
              >
                {busy ? "확인 중..." : "정답 확인"}
              </button>
            )}

            {mode === "live" && questionResolved && (
              <p className="mt-4 font-bold text-green-400">
                문제 해결 완료!
              </p>
            )}

            {mode === "preview" && (
              <p className="mt-4 text-sm text-slate-400">
                미리보기에서는 답을 채점하지 않습니다.
                정답 확인은 백엔드 연결 후 가능합니다.
              </p>
            )}
          </section>
        )}

        {/* BRANCH INFO */}

        {branch && (
          <div className="mt-5 rounded-xl border border-indigo-400/30 bg-indigo-500/10 p-4 text-center text-indigo-200">
            {branch.next === "retry"
              ? "오답 장면 — 다시 도전해 보세요!"
              : branch.next === "explanation"
                ? "풀이 장면"
                : "정답 장면"}
          </div>
        )}

        {/* NAVIGATION */}

        <div className="mt-7 flex items-center justify-between gap-4">
          <button
            onClick={() =>
              setCurrentCut((value) => Math.max(value - 1, 0))
            }
            disabled={busy || !!branch || currentCut === 0}
            className="rounded-xl bg-slate-700 px-6 py-4 font-semibold hover:bg-slate-600 disabled:cursor-not-allowed disabled:opacity-30"
          >
            ← 이전
          </button>

          <span className="text-sm text-slate-400">
            {cut.id}
          </span>

          {branch ? (
            <button
              onClick={advanceBranch}
              disabled={busy}
              className="rounded-xl bg-amber-400 px-6 py-4 font-bold text-slate-950 disabled:opacity-40"
            >
              다음 →
            </button>
          ) : !isLastCut ? (
            <button
              onClick={() =>
                setCurrentCut((value) => value + 1)
              }
              disabled={busy || blocked}
              className="rounded-xl bg-amber-400 px-6 py-4 font-bold text-slate-950 hover:bg-amber-300 disabled:cursor-not-allowed disabled:opacity-30"
            >
              다음 →
            </button>
          ) : mode === "live" ? (
            <button
              onClick={() =>
                void completeEpisode()
              }
              disabled={busy || completed}
              className="rounded-xl bg-green-500 px-6 py-4 font-bold text-white disabled:opacity-40"
            >
              {completed ? "완료!" : "에피소드 완료"}
            </button>
          ) : (
            <span className="text-sm text-amber-300">
              미리보기 끝!
            </span>
          )}
        </div>

        {/* RESTART */}

        <div className="mt-8 text-center">
          <button
            onClick={() =>
              void restartEpisode()
            }
            disabled={busy}
            className="rounded-xl border border-slate-700 px-5 py-3 text-sm text-slate-300 hover:bg-slate-800 disabled:opacity-40"
          >
            ↻ 처음부터 다시 시작
          </button>
        </div>

        {/* FOOTER */}

        <footer className="mt-10 text-center text-xs text-slate-500">
          MathToon • Capstone Design Project
        </footer>
      </div>
    </main>
  );
}

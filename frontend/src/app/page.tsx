"use client";

import { useState } from "react";
import AdminPanel from "./AdminPanel";
type FractionValue = {
  whole: number;
  num: number;
  den: number;
};

type FractionInputValue = {
  whole: string;
  num: string;
  den: string;
};

type Character = {
  id: string;
  expression: string;
  pose: string;
  position: "left" | "center" | "right";
};

type Bubble = {
  speaker: string;
  text: string;
};

type Diagram = {
  den?: number;
  shaded?: number;
  label?: string;
};

type Cut = {
  id: string;
  background: string;
  props?: string[];
  characters: Character[];
  bubbles: Bubble[];
  diagrams?: Diagram[];
};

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

const names: Record<string, string> = {
  hero: "파이",
  buddy: "루트",
};

const inputClass =
  "w-16 rounded-lg border-2 border-amber-400 " +
  "bg-white p-2 text-center text-lg font-bold " +
  "text-slate-900 disabled:bg-slate-200";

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
    const data = (
      await response.json().catch(() => null)
    ) as {
      error?: {
        code?: string;
      };
    } | null;

    throw new Error(
      koreanError(data?.error?.code)
    );
  }

  return (await response.json()) as T;
}

// =====================================
// HELPERS
// =====================================

function questionInCut(cut: Cut): string | null {
  for (const bubble of cut.bubbles) {
    const match = bubble.text.match(
      /\{\{(q\d+)\}\}/
    );

    if (match) {
      return match[1];
    }
  }

  return null;
}

function fractionText(
  value: FractionValue
): string {
  if (value.num === 0) {
    return String(value.whole);
  }

  return (
    `${value.whole ? `${value.whole} ` : ""}` +
    `${value.num}/${value.den}`
  );
}

// =====================================
// FRACTION INPUT
// =====================================

function FractionFields({
  value,
  onChange,
  disabled,
  integer,
}: {
  value: FractionInputValue;
  onChange: (
    field: keyof FractionInputValue,
    value: string
  ) => void;
  disabled: boolean;
  integer: boolean;
}) {
  function field(
    name: keyof FractionInputValue,
    label: string
  ) {
    return (
      <input
        aria-label={label}
        inputMode="numeric"
        value={value[name]}
        disabled={disabled}
        onChange={(event) =>
          onChange(name, event.target.value)
        }
        className={inputClass}
      />
    );
  }

  return (
    <span className="mx-2 inline-flex items-center gap-2 rounded-xl bg-amber-100 p-2 align-middle text-slate-900">
      <span className="flex flex-col items-center gap-1 text-xs">
        자연수
        {field("whole", "Whole number")}
      </span>

      {!integer && (
        <span className="flex flex-col items-center gap-1">
          {field("num", "Numerator")}

          <span className="h-0.5 w-full bg-slate-900" />

          {field("den", "Denominator")}
        </span>
      )}
    </span>
  );
}

// =====================================
// COMIC RENDERER
// =====================================

function ComicPanel({
  cut,
  answers,
  updateAnswer,
  resolved,
  questions,
}: {
  cut: Cut;
  answers: Record<string, FractionInputValue>;
  updateAnswer: (
    id: string,
    field: keyof FractionInputValue,
    value: string
  ) => void;
  resolved: Record<string, FractionValue | null>;
  questions: Question[];
}) {
  const backgrounds: Record<string, string> = {
    bg_dungeon_gate:
      "linear-gradient(135deg,#172554,#334155)",

    bg_dungeon_hall:
      "linear-gradient(135deg,#1e293b,#312e81)",

    bg_potion_room:
      "linear-gradient(135deg,#312e81,#78350f)",
  };

  return (
    <section
      className="rounded-3xl border border-indigo-400/30 p-6 shadow-2xl"
      style={{
        background:
          backgrounds[cut.background] ??
          "#1e293b",
      }}
    >
      {/* SCENE HEADER */}

      <div className="mb-8 flex justify-between gap-2 text-sm text-amber-200">
        <span>
          {cut.background.replaceAll("_", " ")}
        </span>

        <span>{cut.id}</span>
      </div>

      {/* PROPS (emoji objects in the scene) */}

      {!!cut.props?.length && (
        <div className="mb-4 flex justify-center gap-6 text-5xl">
          {cut.props.map((prop, i) => (
            <span key={i}>{prop}</span>
          ))}
        </div>
      )}

      {/* CHARACTERS */}

      <div className="grid min-h-52 grid-cols-3 items-end gap-3">
        {(
          ["left", "center", "right"] as const
        ).map((position) => {
          const character = cut.characters.find(
            (c) => c.position === position
          );

          return (
            <div
              key={position}
              className="text-center"
            >
              {character && (
                <div className="rounded-2xl bg-white/10 p-4">
                  <div className="text-6xl">
                    {character.id === "hero"
                      ? "🧙"
                      : "🔥"}
                  </div>

                  <p className="mt-2 font-bold text-amber-200">
                    {names[character.id] ??
                      character.id}
                  </p>

                  <p className="text-xs text-slate-300">
                    {character.expression}
                  </p>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* DIALOGUES */}

      <div className="mt-7 space-y-3">
        {cut.bubbles.map((bubble, i) => (
          <div
            key={i}
            className={
              bubble.speaker === "narrator"
                ? "rounded-xl bg-black/50 p-4 text-center"
                : "rounded-xl bg-white p-4 text-slate-900"
            }
          >
            {bubble.speaker !== "narrator" && (
              <p className="mb-2 font-bold text-indigo-600">
                {names[bubble.speaker] ??
                  bubble.speaker}
              </p>
            )}

            <p className="text-lg leading-relaxed">
              {bubble.text
                .split(/(\{\{q\d+\}\})/g)
                .map((part, index) => {
                  const match = part.match(
                    /^\{\{(q\d+)\}\}$/
                  );

                  if (!match) {
                    return (
                      <span key={index}>
                        {part}
                      </span>
                    );
                  }

                  const id = match[1];

                  const locked =
                    Object.prototype.hasOwnProperty.call(
                      resolved,
                      id
                    );

                  const saved = resolved[id];

                  const value = saved
                    ? {
                        whole: saved.whole
                          ? String(saved.whole)
                          : "",
                        num: saved.num
                          ? String(saved.num)
                          : "",
                        den: saved.num
                          ? String(saved.den)
                          : "",
                      }
                    : answers[id] ?? emptyAnswer;

                  return (
                    <FractionFields
                      key={index}
                      value={value}
                      disabled={locked}
                      integer={
                        questions.find(
                          (q) => q.id === id
                        )?.input_type ===
                        "integer"
                      }
                      onChange={(field, v) =>
                        updateAnswer(
                          id,
                          field,
                          v
                        )
                      }
                    />
                  );
                })}
            </p>
          </div>
        ))}
      </div>

      {/* FRACTION DIAGRAMS */}

      {!!cut.diagrams?.length && (
        <div className="mt-5 space-y-3">
          {cut.diagrams.map(
            (diagram, i) => {
              const den = diagram.den ?? 0;

              if (den < 1 || den > 24) {
                return null;
              }

              return (
                <div
                  key={i}
                  className="rounded-xl bg-white p-3 text-slate-900"
                >
                  {diagram.label && (
                    <p className="mb-2 text-sm">
                      {diagram.label}
                    </p>
                  )}

                  <div className="flex overflow-hidden rounded border border-slate-400">
                    {Array.from(
                      { length: den },
                      (_, j) => (
                        <span
                          key={j}
                          className={
                            "h-8 flex-1 border-r border-slate-400 last:border-0 " +
                            (j <
                            (diagram.shaded ?? 0)
                              ? "bg-amber-400"
                              : "bg-white")
                          }
                        />
                      )
                    )}
                  </div>
                </div>
              );
            }
          )}
        </div>
      )}
    </section>
  );
}

// =====================================
// MAIN APP
// =====================================

export default function Home() {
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

  function report(error: unknown) {
    setNotice(
      error instanceof Error
        ? error.message
        : "오류가 발생했습니다."
    );
  }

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

      if (scenes.length > 0) {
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

  function nextScene() {
    if (!episode) return;

    if (!branch) {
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
      setBranch({
        ...branch,
        index: branch.index + 1,
      });

      return;
    }

    const finished = branch;

    setBranch(null);

    if (finished.next === "retry") {
      setAnswers((old) => ({
        ...old,
        [finished.questionId]: {
          ...emptyAnswer,
        },
      }));
    } else {
      setCurrentCut((old) =>
        Math.min(
          old + 1,
          episode.cuts.length - 1
        )
      );
    }
  }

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
    setToken("");
    setPassword("");
    setEpisode(null);
    setPlayId("");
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

  // =====================================
  // PAGE
  // =====================================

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
                cut={cut}
                answers={answers}
                updateAnswer={
                  updateAnswer
                }
                resolved={resolved}
                questions={
                  episode.questions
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
                  onClick={() =>
                    setCurrentCut(
                      (old) =>
                        Math.max(
                          0,
                          old - 1
                        )
                    )
                  }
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
            <div className="mb-4 text-6xl">
              🏆
            </div>

            <h2 className="text-3xl font-bold text-amber-300">
              에피소드 완료!
            </h2>

            <p className="my-5 text-slate-300">
              모든 문제를 해결했습니다.
              축하합니다!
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

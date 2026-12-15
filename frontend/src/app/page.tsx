"use client";

import Image from "next/image";
import { useCallback, useEffect, useState } from "react";
import AdminPanel from "./AdminPanel";
import IntroScreen from "./IntroScreen";
import LessonDone from "./LessonDone";
import PathMap from "./PathMap";
import PracticeLesson from "./PracticeLesson";
import VoiceButton from "./VoiceButton";
import {
  api,
  ApiError,
  emptyAnswer,
  fractionText,
  invalidReasons,
  type EpisodeListItem,
  type PathLesson,
  type PathView,
  type PracticeStarted,
  type ProgressSummary,
  type RawAnswer,
  type Reward,
} from "./api";
import ComicPanel, {
  type ComicCut,
  type ComicFractionValue,
} from "./ComicPanel";
import { MathText } from "./MathText";
import { HintBars } from "./WhyBar";
import { isMuted, playSound, setMuted } from "./sounds";
import {
  buttonBase,
  buttonClass,
  cardClass,
  displayFont,
  kidBackground,
  softButtonBase,
  softButtonClass,
} from "./ui";

type FractionValue = ComicFractionValue;
type FractionInputValue = RawAnswer;
type Cut = ComicCut;

type SceneGroup = {
  cuts: Cut[];
};

type Question = {
  id: string;
  input_type: "fraction" | "integer";
  operation: "add" | "sub" | "mul" | "div" | "to_den" | "lcd" | "max";
  operands: FractionValue[];
  instruction?: string;
  expression?: string;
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

type Attempt = {
  result: "correct" | "misconception" | "generic" | "invalid";
  rule: string | null;
  invalid_reason: string | null;
  next: "continue" | "retry" | "explanation" | null;
  answer: FractionValue | null;
};

type PlayCompleted = {
  play_id: string;
  completed_at: string;
  reward: Reward | null;
};

type Branch = {
  cuts: Cut[];
  index: number;
  questionId: string;
  next: "continue" | "retry" | "explanation";
};

type Screen =
  | "login"
  | "intro"
  | "path"
  | "viewer"
  | "practice"
  | "lesson_done"
  | "finished"
  | "admin";

type Done = {
  reward: Reward;
  title: string;
  score: { correct: number; total: number } | null;
};

// Add and subtract have misconception scenes and the two-bar "why" pictures; other operations do not.
function barsFit(operation: Question["operation"]): operation is "add" | "sub" {
  return operation === "add" || operation === "sub";
}

// =====================================
// FIRST SCREEN AFTER LOGIN
// =====================================

// The intro (Pi and Root) is shown until the student has pressed "모험 시작!" once on this device.
function introKey(name: string): string {
  return `mathtoon_intro_seen:${name}`;
}

function introSeen(name: string): boolean {
  if (!name) return false;
  try {
    return window.localStorage.getItem(introKey(name)) === "1";
  } catch {
    return false;
  }
}

function markIntroSeen(name: string) {
  if (!name) return;
  try {
    window.localStorage.setItem(introKey(name), "1");
  } catch {
    // Storage blocked: the intro simply shows again next time.
  }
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

// The question under the comic, e.g. "1/2 + 1/3 = □" (episodes made before `expression` existed are add/sub).
// Under the comic there is no task line, so the two "which number" questions say what is asked.
function formula(question: Question): string {
  if (question.expression) {
    if (question.operation === "lcd") return `${question.expression}의 공통분모 = □`;
    if (question.operation === "max") return `${question.expression} 중 큰 수 = □`;
    return question.expression;
  }
  const sign = question.operation === "sub" ? " − " : " + ";
  return `${question.operands.map(fractionText).join(sign)} = □`;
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

  // The learning path (home) and the XP numbers shown in the header.
  const [path, setPath] = useState<PathView | null>(null);
  // Published comics that are not path lessons (e.g. newly approved ones): free reading.
  const [extras, setExtras] = useState<EpisodeListItem[]>([]);
  const [summary, setSummary] = useState<ProgressSummary | null>(null);
  const [practice, setPractice] = useState<PracticeStarted | null>(null);
  const [done, setDone] = useState<Done | null>(null);
  const [muted, setMutedState] = useState(false);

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

  // Root's hint lines for a question, taken from the last cut of the wrong-answer scene.
  const [hints, setHints] =
    useState<Record<string, string[]>>({});
  const [hintOpen, setHintOpen] = useState(false);

  const [busy, setBusy] =
    useState(false);

  const [notice, setNotice] =
    useState("");

  function clearAuthentication() {
    window.sessionStorage.removeItem("mathtoon_access_token");
    window.sessionStorage.removeItem("mathtoon_role");
    window.sessionStorage.removeItem("mathtoon_username");
    setToken("");
    setPassword("");
    setEpisode(null);
    setPlayId("");
    setBranch(null);
    setPractice(null);
    setPath(null);
    setSummary(null);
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

  function showPath(next: PathView, comics: EpisodeListItem[]) {
    const onPath = new Set(
      next.units.flatMap((unit) => unit.lessons.map((lesson) => lesson.episode_id))
    );
    setPath(next);
    setSummary(next.progress);
    setExtras(comics.filter((item) => !onPath.has(item.id)));
  }

  function loadHome(accessToken: string) {
    return Promise.all([
      api<PathView>("/path", accessToken),
      api<EpisodeListItem[]>("/episodes", accessToken),
    ]);
  }

  useEffect(() => {
    void Promise.resolve().then(() => setMutedState(isMuted()));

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

    void loadHome(savedToken)
      .then(([nextPath, comics]) => {
        setToken(savedToken);
        showPath(nextPath, comics);
        const name = window.sessionStorage.getItem("mathtoon_username") ?? "";
        setScreen(introSeen(name) ? "path" : "intro");
      })
      .catch((error: unknown) => {
        if (error instanceof ApiError && error.status === 401) {
          window.sessionStorage.removeItem("mathtoon_username");
          setScreen("login");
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

      const [nextPath, comics] = await loadHome(auth.access_token);

      window.sessionStorage.setItem(
        "mathtoon_access_token",
        auth.access_token
      );
      window.sessionStorage.setItem("mathtoon_role", auth.role);
      window.sessionStorage.setItem("mathtoon_username", username);
      setToken(auth.access_token);
      showPath(nextPath, comics);
      setScreen(introSeen(username) ? "path" : "intro");
      setPassword("");
    } catch (error) {
      report(error);
    } finally {
      setBusy(false);
    }
  }

  // =====================================
  // PATH AND LESSONS
  // =====================================

  function startAdventure() {
    markIntroSeen(window.sessionStorage.getItem("mathtoon_username") ?? "");
    setScreen("path");
  }

  // Back to the map with fresh states (a finished lesson opens the next one). The map shows only
  // after the new states arrive, so a quick tap never hits a lesson that is about to open.
  async function goHome() {
    if (busy) return;
    setBusy(true);
    setNotice("");
    try {
      const [nextPath, comics] = await loadHome(token);
      showPath(nextPath, comics);
    } catch (error) {
      report(error);
    } finally {
      setBranch(null);
      setPractice(null);
      setDone(null);
      setScreen((old) => (old === "login" ? old : "path"));
      setBusy(false);
    }
  }

  async function openLesson(lesson: PathLesson) {
    if (busy) return;
    if (lesson.state === "locked") {
      setNotice("🔒 아직 잠겨 있어요. 앞의 레슨을 먼저 끝내 봐요.");
      return;
    }
    if (lesson.type === "story") {
      if (lesson.episode_id) await startEpisode(lesson.episode_id);
      return;
    }

    setBusy(true);
    setNotice("");
    try {
      const started = await api<PracticeStarted>(
        `/lessons/${encodeURIComponent(lesson.id)}/practice`,
        token,
        "POST"
      );
      setPractice(started);
      setScreen("practice");
    } catch (error) {
      report(error);
    } finally {
      setBusy(false);
    }
  }

  function toggleMute() {
    setMuted(!muted);
    setMutedState(!muted);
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
      setHints({});
      setHintOpen(false);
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
        setNotice(
          invalidReasons[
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

      // The stamp on the comic ("정답!" / red flash) and the scene itself give the feedback.
      setNotice("");
      playSound(result.next === "continue" ? "correct" : "wrong");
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
      const last = finished.cuts[finished.cuts.length - 1];
      const lines = (last?.bubbles ?? [])
        .filter((bubble) => bubble.speaker === "buddy")
        .map((bubble) => bubble.text);
      setHints((old) => ({
        ...old,
        [finished.questionId]: lines.length
          ? lines
          : [
              barsFit(
                episode.questions.find((q) => q.id === finished.questionId)
                  ?.operation ?? "add"
              )
                ? "분모를 같게 바꾼 다음 다시 계산해 봐!"
                : "식을 천천히 다시 읽고 계산해 봐!",
            ],
      }));
      setHintOpen(true);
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

  // Back works everywhere, also on an unanswered question cut; inside a scene it steps back within the scene.
  const canGoBack = !busy && (branch ? branch.index > 0 : currentCut > 0);

  const previousScene = useCallback(() => {
    if (!canGoBack) return;
    setPanelEntry((old) => old + 1);
    setFeedback(null);
    if (branch) {
      setBranch({ ...branch, index: branch.index - 1 });
    } else {
      setCurrentCut((old) => Math.max(old - 1, 0));
    }
  }, [branch, canGoBack]);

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
      const completed = await api<PlayCompleted>(
        `/plays/${encodeURIComponent(playId)}/complete`,
        token,
        "POST"
      );

      if (completed.reward) {
        setSummary(completed.reward.progress);
        setDone({ reward: completed.reward, title: episode.title, score: null });
        setScreen("lesson_done");
      } else {
        playSound("done");
        setScreen("finished");
      }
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
    window.sessionStorage.removeItem("mathtoon_username");
    setToken("");
    setPassword("");
    setEpisode(null);
    setPlayId("");
    setBranch(null);
    setFeedback(null);
    setPractice(null);
    setPath(null);
    setSummary(null);
    setDone(null);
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

  // On the last cut of the correct scene, show why the answer is right (numbers from the question).
  const branchQuestion = branch
    ? episode?.questions.find((q) => q.id === branch.questionId)
    : undefined;
  const why =
    branch &&
    branchQuestion &&
    barsFit(branchQuestion.operation) &&
    branch.next === "continue" &&
    branch.index === branch.cuts.length - 1
      ? {
          operands: branchQuestion.operands,
          operation: branchQuestion.operation as "add" | "sub",
          answer: resolved[branch.questionId] ?? null,
        }
      : null;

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
        if (canGoBack) {
          event.preventDefault();
          previousScene();
        }
        return;
      }

      if (
        event.key === " " &&
        target instanceof HTMLElement &&
        target.closest("button, a")
      ) {
        return;
      }

      if (event.key === "ArrowRight" || event.key === " ") {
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
    canGoBack,
    previousScene,
    nextScene,
  ]);

  // =====================================
  // PAGE
  // =====================================

  if (!authReady) {
    return (
      // auth-check: dark when the saved session is an admin's (see the script in layout.tsx).
      <main className={`auth-check grid min-h-screen place-items-center ${kidBackground}`}>
        <p role="status">로그인 상태를 확인하고 있어요...</p>
      </main>
    );
  }

  const admin = screen === "admin";
  const logoClass =
    `${displayFont} text-amber-400 ` +
    "[text-shadow:2px_2px_0_#1e293b,-1px_-1px_0_#1e293b,1px_-1px_0_#1e293b,-1px_1px_0_#1e293b]";

  return (
    <main
      className={`min-h-screen px-4 py-4 sm:py-6 ${
        admin ? "bg-slate-950 text-white" : kidBackground
      }`}
    >
      {/* The map is wider on a computer so its unit cards sit two to a row. */}
      <div className={`mx-auto ${screen === "path" ? "max-w-6xl" : "max-w-4xl"}`}>

        {/* HEADER (the login card shows its own logo) */}

        {screen !== "login" && (
          <header className="mb-4 flex items-center justify-between gap-2 sm:mb-6 sm:gap-3">
            <div className="shrink-0">
              <h1 className={`text-2xl sm:text-4xl ${logoClass}`}>
                MathToon
              </h1>

              <p className={`mt-1 hidden text-sm sm:block ${admin ? "text-slate-400" : "text-slate-600"}`}>
                수학 만화 모험
              </p>
            </div>

            <div className="flex min-w-0 items-center gap-1.5 sm:gap-2">
              {!admin && summary && (
                <div className="flex items-center gap-1 sm:gap-1.5" aria-label="나의 기록">
                  <span
                    className={`${displayFont} whitespace-nowrap rounded-full border-2 border-slate-800 bg-orange-100 px-2 py-0.5 text-sm sm:px-2.5 sm:text-base`}
                    title="연속 학습"
                    aria-label={`${summary.streak_days}일 연속 학습`}
                  >
                    🔥 {summary.streak_days}
                  </span>
                  <span
                    className={`${displayFont} whitespace-nowrap rounded-full border-2 border-slate-800 bg-amber-100 px-2 py-0.5 text-sm sm:px-2.5 sm:text-base`}
                    title="모은 XP"
                    aria-label={`XP ${summary.xp_total}`}
                    data-xp-total={summary.xp_total}
                  >
                    ⭐ {summary.xp_total}
                  </span>
                </div>
              )}

              {!admin && (
                <button
                  type="button"
                  onClick={toggleMute}
                  aria-label={muted ? "소리 켜기" : "소리 끄기"}
                  aria-pressed={muted}
                  className={`${softButtonBase} shrink-0 px-2 py-1 text-sm sm:px-2.5 sm:py-1.5 sm:text-base`}
                >
                  {muted ? "🔇" : "🔊"}
                </button>
              )}

              <button
                onClick={logout}
                className={
                  admin
                    ? "rounded-lg border border-slate-600 px-3 py-2 text-sm"
                    : `${softButtonBase} shrink-0 whitespace-nowrap px-2 py-1 text-xs sm:px-3 sm:py-1.5 sm:text-sm`
                }
              >
                로그아웃
              </button>
            </div>
          </header>
        )}

        {/* NOTICE */}

        {notice && screen !== "viewer" && (
          <div
            role="alert"
            className={
              admin
                ? "mb-5 rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-amber-100"
                : "mb-5 rounded-2xl border-[3px] border-amber-500 bg-amber-50 p-4 text-amber-900"
            }
          >
            {notice}
          </div>
        )}

        {/* LOGIN */}

        {screen === "login" && (
          <section className={`${cardClass} mx-auto max-w-md`}>
            <div className="mb-5 text-center">
              <div className="flex items-end justify-center">
                <Image
                  src="/assets/chars/hero_happy_stand.png"
                  alt="파이"
                  width={640}
                  height={640}
                  unoptimized
                  priority
                  className="-mx-4 h-32 w-32 object-contain"
                />
                <Image
                  src="/assets/chars/buddy_happy_stand.png"
                  alt="루트"
                  width={640}
                  height={640}
                  unoptimized
                  priority
                  className="-mx-4 h-28 w-28 object-contain"
                />
              </div>

              <h1 className={`text-5xl ${logoClass}`}>
                MathToon
              </h1>

              <p className={`${displayFont} mt-2 text-lg text-slate-600`}>
                수학 만화 모험
              </p>
            </div>

            <h2 className={`${displayFont} mb-1 text-2xl`}>
              로그인
            </h2>

            <p className="mb-4 text-sm text-slate-500">
              학생 또는 관리자 계정으로 로그인하세요.
            </p>

            <form
              onSubmit={(event) => {
                event.preventDefault();
                void login();
              }}
              className="grid gap-3"
            >
              <label className="text-sm font-bold">
                아이디

                <input
                  className="mt-1 w-full rounded-xl border-[3px] border-slate-800 bg-white p-3 text-base font-normal"
                  value={username}
                  onChange={(e) =>
                    setUsername(
                      e.target.value
                    )
                  }
                  autoComplete="username"
                />
              </label>

              <label className="text-sm font-bold">
                비밀번호

                <input
                  className="mt-1 w-full rounded-xl border-[3px] border-slate-800 bg-white p-3 text-base font-normal"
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

              <div className="mt-1 flex flex-wrap gap-3">
                <button
                  type="submit"
                  disabled={
                    busy ||
                    !username ||
                    !password
                  }
                  className={`${buttonClass} flex-1`}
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
                  className={softButtonClass}
                >
                  데모 학생 계정
                </button>
              </div>

              <p className="text-xs text-slate-500">
                데모 계정의 비밀번호는 팀에서 설정한 값을 입력하세요.
              </p>
            </form>
          </section>
        )}

        {/* INTRO: meet Pi and Root, then start */}

        {screen === "intro" && (
          <IntroScreen onStart={startAdventure} />
        )}

        {/* LEARNING PATH (home) */}

        {screen === "path" && path && (
          <PathMap
            path={path}
            extras={extras}
            busy={busy}
            onOpen={(lesson) => void openLesson(lesson)}
            onRead={(episodeId) => void startEpisode(episodeId)}
            onIntro={() => {
              setNotice("");
              setScreen("intro");
            }}
          />
        )}

        {/* PRACTICE / CHALLENGE LESSON */}

        {screen === "practice" && practice && (
          <PracticeLesson
            key={practice.practice_id}
            token={token}
            practice={practice}
            onExit={() => void goHome()}
            onError={(error) => {
              if (error instanceof ApiError && error.status === 401) clearAuthentication();
            }}
            onFinish={(completed) => {
              setSummary(completed.reward.progress);
              setDone({
                reward: completed.reward,
                title: practice.title,
                score: { correct: completed.correct_first, total: completed.total },
              });
              setPractice(null);
              setScreen("lesson_done");
            }}
          />
        )}

        {/* LESSON DONE */}

        {screen === "lesson_done" && done && (
          <LessonDone
            reward={done.reward}
            title={done.title}
            score={done.score}
            busy={busy}
            onContinue={() => void goHome()}
          />
        )}

        {/* GAME VIEWER: full screen, no page scroll; the comic keeps the same size on every cut */}

        {screen === "viewer" && episode && cut && (
          <div className={`fixed inset-0 z-40 ${kidBackground}`}>
            <div className="mx-auto flex h-full w-full max-w-5xl flex-col px-3 pt-2 pb-3 sm:px-5 sm:pt-3">
              {/* TOP BAR */}

              <div className="flex shrink-0 items-center gap-3">
                <button
                  onClick={() => void goHome()}
                  className={`${displayFont} shrink-0 rounded-xl border-2 border-slate-800 bg-white px-2.5 py-0.5 text-sm hover:bg-sky-50`}
                >
                  ← 지도
                </button>
                <h2 className={`${displayFont} min-w-0 flex-1 truncate text-base sm:text-lg`}>
                  {episode.title}
                </h2>
                <span className="shrink-0 text-xs font-bold text-slate-600">
                  {currentCut + 1} / {episode.cuts.length}
                </span>
              </div>

              <div className="mt-2 h-2 shrink-0 overflow-hidden rounded-full border-2 border-slate-800 bg-white">
                <div
                  className="h-full bg-amber-400"
                  style={{ width: `${((currentCut + 1) * 100) / episode.cuts.length}%` }}
                />
              </div>

              {/* COMIC */}

              <div className="relative mt-2 min-h-0 flex-1">
                <ComicPanel
                  key={panelEntry}
                  cut={cut}
                  answers={answers}
                  updateAnswer={updateAnswer}
                  resolved={resolved}
                  questions={episode.questions}
                  feedback={feedback}
                  feedbackKey={feedbackKey}
                  onNavigate={(direction) => {
                    if (busy) return; // an answer is being checked
                    if (direction === "next") nextScene();
                    else previousScene();
                  }}
                  why={why}
                  whyDelay={feedback === "correct" ? 900 : 0}
                  blankAddon={(id, inputType) => (
                    <VoiceButton
                      size="sm"
                      token={token}
                      inputType={inputType}
                      disabled={busy}
                      onAnswer={(answer) => {
                        setNotice("");
                        setAnswers((old) => ({ ...old, [id]: answer }));
                      }}
                    />
                  )}
                />

                {question && !isResolved && hints[question.id] && hintOpen && (
                  <div className="absolute inset-x-3 top-3 z-50 max-h-[60%] overflow-y-auto break-keep rounded-2xl border-[3px] border-slate-800 bg-amber-50 p-4 text-slate-900 shadow-[4px_4px_0_#1e293b]">
                    <div className="mb-1 flex items-center justify-between">
                      <p className={`${displayFont} text-lg text-amber-700`}>💡 루트의 힌트</p>
                      <button
                        onClick={() => setHintOpen(false)}
                        className="rounded-full px-2 text-xl leading-none text-slate-500 hover:bg-amber-100"
                        aria-label="힌트 닫기"
                      >
                        ✕
                      </button>
                    </div>
                    {hints[question.id].map((line, index) => (
                      <p className="mb-1 text-base sm:text-lg" key={index}>
                        <MathText text={line} />
                      </p>
                    ))}
                    {barsFit(question.operation) && (
                      <div className="mt-2">
                        <HintBars operands={question.operands} />
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* BOTTOM BAR: always the same height and the same three places: back, middle, forward */}

              <div className="mt-3 flex h-14 shrink-0 items-center gap-1.5 sm:h-16 sm:gap-3">
                <button
                  className={`${softButtonBase} shrink-0 px-3 py-2.5 text-base sm:px-4 sm:text-lg`}
                  disabled={!canGoBack}
                  onClick={previousScene}
                  aria-label="이전 컷"
                >
                  ← 이전
                </button>

                {question && !isResolved ? (
                  <div className="flex min-w-0 flex-1 items-center gap-1.5 sm:gap-3">
                    {notice ? (
                      <p role="alert" className="min-w-0 flex-1 text-sm font-bold text-rose-600">
                        {notice}
                      </p>
                    ) : (
                      <p
                        className="min-w-0 flex-1 truncate text-center text-lg text-slate-800 sm:text-2xl"
                        aria-label={formula(question)}
                        data-expression={formula(question)}
                      >
                        <MathText text={formula(question)} />
                      </p>
                    )}

                    {hints[question.id] && !hintOpen && (
                      <button
                        onClick={() => setHintOpen(true)}
                        className={`${softButtonBase} shrink-0 bg-amber-50 px-2.5 py-2.5 text-base`}
                        aria-label="힌트 보기"
                      >
                        💡<span className="hidden sm:inline"> 힌트</span>
                      </button>
                    )}
                  </div>
                ) : (
                  <p
                    className={`${displayFont} min-w-0 flex-1 text-center text-sm text-slate-700 sm:text-base`}
                    aria-live="polite"
                  >
                    {notice ? (
                      <span role="alert" className="font-bold text-rose-600">
                        {notice}
                      </span>
                    ) : branch ? (
                      `${
                        branch.next === "retry"
                          ? "앗, 다시 생각해 보자"
                          : branch.next === "continue"
                            ? "정답!"
                            : "같이 풀어 보자"
                      } · ${branch.index + 1}/${branch.cuts.length}`
                    ) : (
                      ""
                    )}
                  </p>
                )}

                {question && !isResolved ? (
                  <button
                    onClick={() => void checkAnswer(question)}
                    disabled={busy}
                    className={`${buttonBase} shrink-0 px-4 py-2.5 text-base sm:px-6 sm:text-lg`}
                  >
                    {busy ? "확인 중..." : "정답 확인"}
                  </button>
                ) : lastCut && !branch ? (
                  <button
                    className={`${buttonBase} shrink-0 px-4 py-2.5 text-base sm:px-6 sm:text-lg`}
                    disabled={busy || !allResolved || !isResolved}
                    onClick={() => void finishEpisode()}
                  >
                    에피소드 완료
                  </button>
                ) : (
                  <button
                    className={`${buttonBase} shrink-0 px-5 py-2.5 text-base sm:px-7 sm:text-lg`}
                    disabled={busy || (!branch && !isResolved)}
                    onClick={nextScene}
                  >
                    다음 →
                  </button>
                )}
              </div>
            </div>
          </div>
        )}

        {/* COMPLETION */}

        {screen === "finished" && (
          <section
            className={`${cardClass} text-center`}
          >
            <div className="mb-2 flex items-end justify-center">
              <Image
                src="/assets/chars/hero_happy_stand.png"
                alt="파이"
                width={640}
                height={640}
                unoptimized
                className="-mx-3 h-40 w-40 object-contain"
              />
              <span
                aria-hidden
                className="mb-16 h-14 w-14 animate-bounce bg-[url('/assets/fx/star.png')] bg-contain bg-center bg-no-repeat drop-shadow-[0_0_1px_#78350f]"
              />
              <Image
                src="/assets/chars/buddy_happy_stand.png"
                alt="루트"
                width={640}
                height={640}
                unoptimized
                className="-mx-3 h-32 w-32 object-contain"
              />
            </div>

            <h2 className={`${displayFont} text-4xl text-amber-500 [text-shadow:2px_2px_0_#1e293b]`}>
              이야기 완료!
            </h2>

            <p className={`${displayFont} my-5 text-xl text-slate-700`}>
              끝까지 잘 읽었어요!
            </p>

            <button
              className={buttonClass}
              onClick={() => void goHome()}
            >
              지도로 돌아가기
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

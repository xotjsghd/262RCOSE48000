"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  api,
  ApiError,
  emptyAnswer,
  fractionText,
  invalidReasons,
  type FractionValue,
  type PracticeAttempt,
  type PracticeCompleted,
  type PracticeStarted,
  type RawAnswer,
  type SolutionStep,
} from "./api";
import { MathText } from "./MathText";
import SolutionSteps from "./SolutionSteps";
import VoiceButton from "./VoiceButton";
import { playSound } from "./sounds";
import { buttonBase, displayFont, kidBackground, softButtonBase } from "./ui";

// A practice or challenge lesson: one problem at a time, code-made numbers, checked by the backend.
// A problem missed on the first try shows the answer and steps, then comes back once at the end.

type Feedback = {
  correct: boolean;
  later: boolean; // the problem comes back at the end
  answer: FractionValue | null;
  steps: SolutionStep[];
};

const boxClass =
  "rounded-xl border-[3px] border-slate-800 bg-white p-2 text-center text-2xl font-bold " +
  "text-slate-900 disabled:bg-slate-100 sm:text-3xl";

function AnswerBoxes({
  integer,
  value,
  disabled,
  focus,
  onChange,
}: {
  integer: boolean;
  value: RawAnswer;
  disabled: boolean;
  focus: boolean;
  onChange: (field: keyof RawAnswer, value: string) => void;
}) {
  function box(field: keyof RawAnswer, label: string, width: string, autoFocus: boolean) {
    return (
      <input
        aria-label={label}
        inputMode="numeric"
        autoComplete="off"
        maxLength={6}
        value={value[field]}
        disabled={disabled}
        autoFocus={autoFocus}
        onChange={(event) => onChange(field, event.target.value)}
        className={`${boxClass} ${width}`}
      />
    );
  }

  if (integer) {
    return <div className="flex justify-center">{box("whole", "답", "w-28 sm:w-32", focus)}</div>;
  }
  return (
    <div className="flex items-center justify-center gap-3">
      <label className="flex flex-col items-center gap-1 text-xs font-bold text-slate-500">
        {box("whole", "자연수", "w-16 sm:w-20", false)}
        자연수
      </label>
      <div className="flex flex-col items-center gap-1.5">
        {box("num", "분자", "w-20 sm:w-24", focus)}
        <span className="h-1 w-full rounded bg-slate-800" />
        {box("den", "분모", "w-20 sm:w-24", false)}
      </div>
    </div>
  );
}

export default function PracticeLesson({
  token,
  practice,
  onFinish,
  onExit,
  onError,
}: {
  token: string;
  practice: PracticeStarted;
  onFinish: (completed: PracticeCompleted) => void;
  onExit: () => void;
  onError: (error: unknown) => void;
}) {
  const problems = useMemo(
    () => new Map(practice.problems.map((problem) => [problem.id, problem])),
    [practice.problems]
  );
  const [queue, setQueue] = useState(() => practice.problems.map((problem) => problem.id));
  const [position, setPosition] = useState(0);
  const [answers, setAnswers] = useState<Record<string, RawAnswer>>({});
  const [feedback, setFeedback] = useState<Feedback | null>(null);
  const [showSteps, setShowSteps] = useState(false);
  const [resolvedCount, setResolvedCount] = useState(0);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const [fineFocus, setFineFocus] = useState(false);
  const [gone, setGone] = useState(false); // the run was replaced (the lesson started again elsewhere)
  const continueButton = useRef<HTMLButtonElement>(null);

  const problemId = queue[position];
  const problem = problems.get(problemId);
  const total = practice.problems.length;
  const second = queue.indexOf(problemId) < position; // the problem's second showing
  const value = answers[problemId] ?? emptyAnswer;

  // Open the number pad by itself only with a mouse; on a phone it would hide the problem.
  useEffect(() => {
    void Promise.resolve().then(() =>
      setFineFocus(window.matchMedia?.("(pointer: fine)").matches ?? false)
    );
  }, []);

  useEffect(() => {
    if (!feedback) return;
    continueButton.current?.focus();
    function handleKey(event: KeyboardEvent) {
      if (event.key === "ArrowRight" && !event.altKey && !event.ctrlKey && !event.metaKey) {
        event.preventDefault();
        continueButton.current?.click();
      }
    }
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [feedback]);

  function update(field: keyof RawAnswer, next: string) {
    if (!/^\d*$/.test(next)) return;
    setMessage("");
    setAnswers((old) => ({ ...old, [problemId]: { ...(old[problemId] ?? emptyAnswer), [field]: next } }));
  }

  async function check() {
    if (busy || feedback || !problem) return;
    setBusy(true);
    setMessage("");
    try {
      const result = await api<PracticeAttempt>(
        `/practice/${encodeURIComponent(practice.practice_id)}` +
          `/problems/${encodeURIComponent(problem.id)}/attempts`,
        token,
        "POST",
        { input: value }
      );
      if (result.result === "invalid" || !result.next) {
        setMessage(invalidReasons[result.invalid_reason ?? ""] ?? "답을 확인해 주세요.");
        return;
      }
      const correct = result.result === "correct";
      const later = result.next === "retry_later";
      if (later) setQueue((old) => [...old, problem.id]);
      else setResolvedCount((old) => old + 1);
      playSound(correct ? "correct" : "wrong");
      setShowSteps(!correct);
      setFeedback({ correct, later, answer: result.answer, steps: result.steps ?? [] });
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) {
        setGone(true);
        return;
      }
      onError(error);
      setMessage(error instanceof Error ? error.message : "채점하지 못했어요.");
    } finally {
      setBusy(false);
    }
  }

  // Leaving early saves nothing: the run is deleted on the server, then back to the map.
  async function leave() {
    if (busy) return;
    setBusy(true);
    try {
      await api<void>(`/practice/${encodeURIComponent(practice.practice_id)}`, token, "DELETE");
    } catch {
      // Already gone or offline: the next start clears an unfinished run anyway.
    }
    onExit();
  }

  async function next() {
    if (busy || !feedback) return;
    if (position + 1 < queue.length) {
      setAnswers((old) => ({ ...old, [problemId]: emptyAnswer }));
      setFeedback(null);
      setPosition((old) => old + 1);
      return;
    }
    setBusy(true);
    try {
      const completed = await api<PracticeCompleted>(
        `/practice/${encodeURIComponent(practice.practice_id)}/complete`,
        token,
        "POST"
      );
      onFinish(completed);
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) {
        setGone(true);
        return;
      }
      onError(error);
      setMessage(error instanceof Error ? error.message : "레슨을 끝내지 못했어요.");
    } finally {
      setBusy(false);
    }
  }

  if (!problem) return null;

  return (
    <div className={`fixed inset-0 z-40 ${kidBackground}`}>
      <div className="mx-auto flex h-full w-full max-w-2xl flex-col px-4 pt-3 pb-4">
        {/* TOP: leave, progress */}
        <div className="flex shrink-0 items-center gap-3">
          <button
            type="button"
            onClick={() => setLeaving(true)}
            aria-label="레슨 그만두기"
            className="grid h-9 w-9 shrink-0 place-items-center rounded-full text-2xl text-slate-500 hover:bg-white"
          >
            ✕
          </button>
          <div
            className="h-4 flex-1 overflow-hidden rounded-full border-2 border-slate-800 bg-white"
            role="progressbar"
            aria-label="레슨 진행"
            aria-valuemin={0}
            aria-valuemax={total}
            aria-valuenow={resolvedCount}
          >
            <div
              className="h-full bg-emerald-400 transition-[width] duration-500"
              style={{ width: `${(resolvedCount * 100) / total}%` }}
            />
          </div>
          {/* Problems missed on the first try come back after the main five, numbered apart. */}
          <span className="shrink-0 text-sm font-bold text-slate-600" data-counter>
            {position < total
              ? `${position + 1}/${total}`
              : `다시 ${position - total + 1}/${queue.length - total}`}
          </span>
        </div>

        {leaving && (
          <div
            role="alertdialog"
            aria-label="레슨 그만두기"
            className="mt-3 rounded-2xl border-[3px] border-slate-800 bg-white p-3 shadow-[3px_3px_0_#1e293b]"
          >
            <p className="font-bold break-keep">레슨을 그만둘까요? 지금까지 푼 문제는 저장되지 않아요.</p>
            <div className="mt-2 flex gap-2">
              <button
                type="button"
                className={`${buttonBase} flex-1 px-3 py-2`}
                onClick={() => setLeaving(false)}
              >
                계속 풀기
              </button>
              <button
                type="button"
                className={`${softButtonBase} flex-1 px-3 py-2`}
                disabled={busy}
                onClick={() => void leave()}
              >
                그만두기
              </button>
            </div>
          </div>
        )}

        {/* PROBLEM */}
        <form
          key={`${problemId}-${position}`}
          className="flex min-h-0 flex-1 flex-col"
          onSubmit={(event) => {
            event.preventDefault();
            void check();
          }}
        >
          <div className="min-h-0 flex-1 overflow-y-auto py-4">
            <p className={`${displayFont} text-sm text-slate-500`}>
              {practice.title}
              {second && <span className="ml-2 rounded-full bg-rose-100 px-2 text-rose-700">다시 도전</span>}
            </p>
            <h2 className={`${displayFont} mt-1 text-xl break-keep sm:text-2xl`}>{problem.instruction}</h2>

            <p
              className="my-6 text-center text-4xl font-bold text-slate-900 sm:my-8 sm:text-5xl"
              aria-label={problem.expression}
              data-expression={problem.expression}
            >
              <MathText text={problem.expression} />
            </p>

            <div className="flex items-center justify-center gap-3">
              <AnswerBoxes
                integer={problem.input_type === "integer"}
                value={value}
                disabled={busy || feedback !== null}
                focus={fineFocus && !leaving}
                onChange={update}
              />
              <VoiceButton
                token={token}
                inputType={problem.input_type}
                disabled={busy || feedback !== null}
                onAnswer={(answer) => {
                  setMessage("");
                  setAnswers((old) => ({ ...old, [problemId]: answer }));
                }}
              />
            </div>

            {message && (
              <p role="alert" className="mt-4 text-center font-bold text-rose-600">
                {message}
              </p>
            )}
          </div>

          {gone && (
            <div role="alert" className="shrink-0 rounded-2xl border-[3px] border-slate-800 bg-white p-3 text-center">
              <p className="font-bold break-keep">이 레슨을 다른 화면에서 새로 시작했어요.</p>
              <button type="button" onClick={onExit} className={`${buttonBase} mt-2 w-full py-3 text-lg`}>
                지도로 돌아가기
              </button>
            </div>
          )}
          {!feedback && !gone && (
            <button
              type="submit"
              disabled={busy}
              className={`${buttonBase} w-full shrink-0 py-3.5 text-xl`}
            >
              {busy ? "확인 중..." : "정답 확인"}
            </button>
          )}
        </form>

        {/* FEEDBACK SHEET */}
        {feedback && !gone && (
          <div
            className={`-mx-4 -mb-4 shrink-0 border-t-[3px] border-slate-800 px-4 pt-3 pb-4 ${
              feedback.correct ? "bg-emerald-100" : "bg-rose-100"
            }`}
            role="status"
          >
            <div className="max-h-[45vh] overflow-y-auto">
              <p
                className={`${displayFont} text-2xl ${
                  feedback.correct ? "text-emerald-700" : "text-rose-700"
                }`}
              >
                {feedback.correct ? (second ? "이번엔 맞았어! 🎉" : "정답! 🎉") : "아쉬워요!"}
              </p>
              {!feedback.correct && feedback.answer && (
                <p className="mt-1 text-lg font-bold">
                  정답은 <MathText text={fractionText(feedback.answer)} />!
                </p>
              )}
              {!feedback.correct && (
                <p className="mt-1 text-sm text-slate-700 break-keep">
                  {feedback.later
                    ? "루트의 풀이를 보고, 이 문제는 마지막에 한 번 더 풀어 봐요."
                    : "풀이를 읽어 보고 다음 문제로 가요."}
                </p>
              )}
              {feedback.steps.length > 0 &&
                (showSteps ? (
                  <div className="mt-2 rounded-2xl bg-white/70 p-3">
                    <p className={`${displayFont} mb-1 text-amber-700`}>💡 루트의 풀이</p>
                    <SolutionSteps steps={feedback.steps} />
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => setShowSteps(true)}
                    className="mt-1 text-sm font-bold text-emerald-800 underline"
                  >
                    풀이 보기
                  </button>
                ))}
            </div>
            <button
              ref={continueButton}
              type="button"
              onClick={() => void next()}
              disabled={busy}
              className={`${buttonBase} mt-3 w-full py-3.5 text-xl`}
            >
              {busy ? "잠깐만..." : position + 1 < queue.length ? "계속 →" : "레슨 끝내기"}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

"use client";

import { useState } from "react";
import { ApiError, api, type Result, type StudySet } from "@/lib/api";
import { Button, Card, ErrorBox } from "@/components/ui";

const LETTERS = ["①", "②", "③", "④"];

export default function Quiz({
  set,
  onResult,
  onOpenSource,
  onFinish,
}: {
  set: StudySet;
  onResult: (r: Result) => void;
  onOpenSource: (page: number, evidence?: string, span?: [number, number] | null) => void;
  onFinish: () => void;
}) {
  const firstOpen = set.questions.findIndex((q) => !set.results[q.id]);
  const [index, setIndex] = useState(firstOpen === -1 ? 0 : firstOpen);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const q = set.questions[index];
  const result = set.results[q.id];
  const isLast = index === set.questions.length - 1;

  async function choose(choice: number) {
    if (result || busy) return;
    setBusy(true);
    setError(null);
    try {
      onResult(await api.submit(set.id, q.id, choice));
    } catch (e) {
      setError((e as ApiError).message);
    } finally {
      setBusy(false);
    }
  }

  async function toggleConfused() {
    // 체크 표시는 바로 바꾸고, 저장에 실패하면 되돌린다.
    const before = result;
    onResult({ ...before, confused: !before.confused });
    try {
      onResult(await api.markConfused(set.id, q.id, !before.confused));
    } catch (e) {
      onResult(before);
      setError((e as ApiError).message);
    }
  }

  function choiceStyle(i: number) {
    if (!result) return "border-slate-200 hover:border-indigo-400 hover:bg-indigo-50";
    if (i === result.answer) return "border-emerald-500 bg-emerald-50";
    if (i === result.choice) return "border-red-400 bg-red-50";
    return "border-slate-200 opacity-60";
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3 text-sm text-slate-600">
        <span>
          {index + 1} / {set.questions.length}
        </span>
        <div className="h-2 flex-1 rounded-full bg-slate-200">
          <div
            className="h-2 rounded-full bg-indigo-500 transition-all"
            style={{ width: `${(Object.keys(set.results).length / set.questions.length) * 100}%` }}
          />
        </div>
      </div>

      <Card className="space-y-4">
        <p className="text-xs font-medium text-indigo-600">{q.concept}</p>
        <h2 className="text-lg font-semibold leading-relaxed">{q.question}</h2>
        <ul className="space-y-2">
          {q.choices.map((c, i) => (
            <li key={i}>
              <button
                onClick={() => choose(i)}
                disabled={!!result || busy}
                className={`flex w-full gap-3 rounded-lg border-2 px-4 py-3 text-left text-sm transition disabled:cursor-default ${choiceStyle(i)}`}
              >
                <span className="font-semibold">{LETTERS[i]}</span>
                <span>{c}</span>
              </button>
            </li>
          ))}
        </ul>
        {error && <ErrorBox message={error} />}
      </Card>

      {result && (
        <Card className="space-y-3">
          <p className={`font-semibold ${result.correct ? "text-emerald-700" : "text-red-600"}`}>
            {result.correct ? "정답이에요!" : `오답이에요. 정답은 ${LETTERS[result.answer]}입니다.`}
          </p>
          <p className="text-sm leading-relaxed text-slate-700">{result.explanation}</p>
          <div className="rounded-lg bg-yellow-50 px-4 py-3 text-sm">
            <p className="text-slate-700">“{result.evidence}”</p>
            <button
              onClick={() => onOpenSource(result.page, result.evidence, result.evidence_span)}
              className="mt-2 font-medium text-indigo-700 hover:underline"
            >
              📄 원본 {result.page}쪽에서 근거 보기
            </button>
          </div>
          <label className="flex items-center gap-2 text-sm text-slate-600">
            <input type="checkbox" checked={result.confused} onChange={toggleConfused} className="h-4 w-4" />
            헷갈렸어요 (복습 대상에 포함)
          </label>
        </Card>
      )}

      <div className="flex justify-between">
        <Button variant="secondary" onClick={() => setIndex(index - 1)} disabled={index === 0}>
          이전
        </Button>
        {isLast ? (
          <Button onClick={onFinish} disabled={!result}>
            결과 보기
          </Button>
        ) : (
          <Button onClick={() => setIndex(index + 1)} disabled={!result}>
            다음 문제
          </Button>
        )}
      </div>
    </div>
  );
}

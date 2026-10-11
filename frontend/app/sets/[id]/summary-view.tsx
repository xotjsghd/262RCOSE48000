"use client";

import { useEffect, useState } from "react";
import { ApiError, api, type StudySet, type Summary } from "@/lib/api";
import { Button, Card, ErrorBox, Spinner } from "@/components/ui";

const CRITERION_LABEL = { definition: "정의", reason: "이유", application: "적용" } as const;

export default function SummaryView({
  set,
  onOpenSource,
  onBack,
}: {
  set: StudySet;
  onOpenSource: (page: number, evidence?: string, span?: [number, number] | null) => void;
  onBack: () => void;
}) {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.summary(set.id).then(setSummary, (e: ApiError) => setError(e.message));
  }, [set]);

  if (error) return <ErrorBox message={error} />;
  if (!summary) return <Spinner label="결과를 정리하는 중…" />;

  const wrong = set.questions.filter((q) => set.results[q.id] && !set.results[q.id].correct);

  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap items-center justify-around gap-4 text-center">
        <Stat label="정답" value={`${summary.correct} / ${summary.total}`} />
        <Stat label="오답" value={`${summary.answered - summary.correct}`} />
        <Stat label="헷갈림 표시" value={`${summary.confused}`} />
      </Card>

      <Card>
        <h2 className="font-semibold">다시 볼 개념</h2>
        <p className="mb-4 text-sm text-slate-500">오답과 헷갈린 문제에서 고른 개념이에요 (최대 3개).</p>
        {summary.review_candidates.length === 0 ? (
          <p className="text-sm text-slate-600">모두 자신 있게 맞혔어요. 다른 범위로 이어서 복습해 보세요.</p>
        ) : (
          <ul className="space-y-3">
            {summary.review_candidates.map((c) => (
              <li key={c.concept_id} className="rounded-lg border border-slate-200 px-4 py-3">
                <div className="flex items-start justify-between gap-3">
                  <p className="font-medium">{c.label}</p>
                  <span className="shrink-0 text-xs text-slate-500">
                    오답 {c.wrong} · 헷갈림 {c.confused}
                  </span>
                </div>
                {c.criteria.length > 0 && (
                  <ul className="mt-2 space-y-1 text-sm text-slate-600">
                    {c.criteria.map((cr, i) => (
                      <li key={i}>
                        <span className="mr-2 rounded bg-slate-100 px-1.5 py-0.5 text-xs">{CRITERION_LABEL[cr.type]}</span>
                        {cr.text}
                        <button onClick={() => onOpenSource(cr.page)} className="ml-2 text-xs text-indigo-600 hover:underline">
                          📄 {cr.page}쪽
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </li>
            ))}
          </ul>
        )}
        <div className="mt-4 rounded-lg bg-indigo-50 px-4 py-3 text-sm text-indigo-900">
          <p className="font-medium">다음 단계 · AI 되묻기 복습 (개발 중)</p>
          <p className="mt-1">
            고른 개념을 직접 설명하면 AI가 빠진 이유·조건·사례를 되묻고, 위 기준별로 설명한 것과 보완할 것을 원본 페이지와 함께
            정리해 드릴 예정이에요.
          </p>
        </div>
      </Card>

      {wrong.length > 0 && (
        <Card>
          <h2 className="mb-3 font-semibold">틀린 문제 근거 다시 보기</h2>
          <ul className="space-y-2 text-sm">
            {wrong.map((q) => {
              const r = set.results[q.id];
              return (
                <li key={q.id} className="flex items-start justify-between gap-3">
                  <span>{q.question}</span>
                  <button
                    onClick={() => onOpenSource(r.page, r.evidence, r.evidence_span)}
                    className="shrink-0 text-indigo-600 hover:underline"
                  >
                    📄 {r.page}쪽
                  </button>
                </li>
              );
            })}
          </ul>
        </Card>
      )}

      <Button variant="secondary" onClick={onBack}>
        문제로 돌아가기
      </Button>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-2xl font-bold">{value}</p>
      <p className="text-xs text-slate-500">{label}</p>
    </div>
  );
}

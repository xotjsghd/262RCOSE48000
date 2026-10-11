"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ApiError, api, type StudySet } from "@/lib/api";
import { Button, Card, ErrorBox, Spinner } from "@/components/ui";
import SourceModal, { type SourceTarget } from "@/components/source-modal";
import Quiz from "./quiz";
import SummaryView from "./summary-view";

const POLL_MS = 2000;

export default function SetView({ id }: { id: string }) {
  const [set, setSet] = useState<StudySet | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [stage, setStage] = useState<"concepts" | "quiz" | "summary">("concepts");
  const [source, setSource] = useState<SourceTarget | null>(null);

  const load = useCallback(() => api.getSet(id).then(setSet, (e: ApiError) => setError(e.message)), [id]);

  useEffect(() => {
    load();
  }, [load]);

  // 생성이 끝날 때까지 2초마다 상태를 확인한다.
  const pending = set?.status === "queued" || set?.status === "processing";
  useEffect(() => {
    if (!pending) return;
    const t = setInterval(load, POLL_MS);
    return () => clearInterval(t);
  }, [pending, load]);

  if (error && !set) return <ErrorBox message={error} />;
  if (!set) return <Spinner label="불러오는 중…" />;

  const openSource = (page: number, evidence?: string, span?: [number, number] | null) =>
    setSource({ docId: set.document_id, page, evidence, span });

  return (
    <div className="space-y-6">
      <div>
        <Link href={`/documents/${set.document_id}`} className="text-sm text-slate-500 hover:text-slate-700">
          ← {set.filename}
        </Link>
        <h1 className="mt-1 text-2xl font-bold">
          {set.start_page}–{set.end_page}쪽 복습
        </h1>
      </div>

      {pending && (
        <Card className="space-y-2">
          <Spinner label="핵심 개념을 정리하고 문제를 만드는 중… (보통 1~2분)" />
          <p className="text-xs text-slate-500">
            만든 문제는 정답의 근거 문장이 원문에 실제로 있는지 검사한 뒤에만 보여 드려요.
          </p>
        </Card>
      )}

      {set.status === "failed" && (
        <Card className="space-y-3">
          <ErrorBox message={set.error ?? "문제를 만들지 못했습니다"} />
          <Button
            onClick={() =>
              api.retrySet(id).then(setSet, (e: ApiError) => setError(e.message))
            }
          >
            다시 시도
          </Button>
          {error && <ErrorBox message={error} />}
        </Card>
      )}

      {set.status === "done" && stage === "concepts" && (
        <ConceptOverview
          set={set}
          onOpenSource={openSource}
          onStart={() => setStage(Object.keys(set.results).length === set.questions.length ? "summary" : "quiz")}
        />
      )}
      {set.status === "done" && stage === "quiz" && (
        <Quiz
          set={set}
          onResult={(r) => setSet((s) => (s ? { ...s, results: { ...s.results, [r.question_id]: r } } : s))}
          onOpenSource={openSource}
          onFinish={() => setStage("summary")}
        />
      )}
      {set.status === "done" && stage === "summary" && (
        <SummaryView set={set} onOpenSource={openSource} onBack={() => setStage("quiz")} />
      )}

      {source && <SourceModal target={source} onClose={() => setSource(null)} />}
    </div>
  );
}

function ConceptOverview({
  set,
  onStart,
  onOpenSource,
}: {
  set: StudySet;
  onStart: () => void;
  onOpenSource: (page: number) => void;
}) {
  const answered = Object.keys(set.results).length;
  return (
    <div className="space-y-4">
      {set.notice && <p className="rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-800">{set.notice}</p>}
      <Card>
        <h2 className="mb-1 font-semibold">핵심 개념</h2>
        <p className="mb-4 text-sm text-slate-500">문제를 풀기 전에 이 범위의 핵심 개념을 훑어보세요.</p>
        <ul className="space-y-3">
          {set.concepts.map((c) => (
            <li key={c.id} className="rounded-lg bg-slate-50 px-4 py-3">
              <div className="flex items-start justify-between gap-3">
                <p className="font-medium">{c.label}</p>
                {c.page && (
                  <button onClick={() => onOpenSource(c.page!)} className="shrink-0 text-xs text-indigo-600 hover:underline">
                    📄 {c.page}쪽
                  </button>
                )}
              </div>
              <p className="mt-1 text-sm text-slate-600">{c.summary}</p>
            </li>
          ))}
        </ul>
      </Card>
      <Button onClick={onStart} className="w-full py-3 text-base">
        {answered === 0
          ? `문제 풀기 시작 (${set.questions.length}문항)`
          : answered < set.questions.length
            ? `이어서 풀기 (${answered}/${set.questions.length})`
            : "결과 보기"}
      </Button>
    </div>
  );
}

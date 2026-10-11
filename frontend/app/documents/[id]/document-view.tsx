"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ApiError, api, pageImageUrl, type DocumentInfo, type SetSummaryItem } from "@/lib/api";
import { Button, Card, ErrorBox, Spinner, formatDate } from "@/components/ui";

const STATUS_LABEL = { queued: "대기", processing: "생성 중", done: "완료", failed: "실패" } as const;

export default function DocumentView({ id }: { id: string }) {
  const router = useRouter();
  const [doc, setDoc] = useState<DocumentInfo | null>(null);
  const [sets, setSets] = useState<SetSummaryItem[]>([]);
  const [range, setRange] = useState<[number, number]>([1, 1]);
  const [anchor, setAnchor] = useState<number | null>(null); // 범위 시작으로 찍어 둔 쪽
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getDocument(id).then(
      (d) => {
        setDoc(d);
        setRange([1, d.page_count]);
      },
      (e: ApiError) => setError(e.message),
    );
    api.listSets(id).then((r) => setSets(r.sets), () => {});
  }, [id]);

  if (error && !doc) return <ErrorBox message={error} />;
  if (!doc) return <Spinner label="불러오는 중…" />;

  const [start, end] = range;
  // 입력칸을 비우거나 범위 밖 숫자를 넣어도 1~마지막 쪽 안으로 맞춘다.
  const clamp = (raw: string) => Math.min(doc.page_count, Math.max(1, Math.floor(Number(raw)) || 1));
  const textPages = doc.pages.slice(start - 1, end).filter((p) => p.has_text).length;

  // 썸네일을 처음 누르면 범위 시작, 다음에 누르면 범위 끝으로 정한다.
  function pick(page: number) {
    if (anchor === null) {
      setAnchor(page);
      setRange([page, page]);
    } else {
      setRange([Math.min(anchor, page), Math.max(anchor, page)]);
      setAnchor(null);
    }
  }

  async function create() {
    setCreating(true);
    setError(null);
    try {
      const s = await api.createSet(id, start, end);
      router.push(`/sets/${s.id}`);
    } catch (e) {
      setError((e as ApiError).message);
      setCreating(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <Link href="/" className="text-sm text-slate-500 hover:text-slate-700">
          ← 자료 목록
        </Link>
        <h1 className="mt-1 text-2xl font-bold">{doc.filename}</h1>
        <p className="text-sm text-slate-600">
          {doc.page_count}쪽 · 텍스트가 있는 쪽 {doc.text_pages}개
        </p>
      </div>

      <Card className="sticky top-2 z-10 space-y-3">
        <h2 className="font-semibold">학습 범위 선택</h2>
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <label className="flex items-center gap-2">
            시작
            <input
              type="number"
              min={1}
              max={doc.page_count}
              value={start}
              onChange={(e) => {
                const v = clamp(e.target.value);
                setRange([v, Math.max(v, end)]);
              }}
              className="w-20 rounded border border-slate-300 px-2 py-1"
            />
          </label>
          <label className="flex items-center gap-2">
            끝
            <input
              type="number"
              min={1}
              max={doc.page_count}
              value={end}
              onChange={(e) => {
                const v = clamp(e.target.value);
                setRange([Math.min(start, v), v]);
              }}
              className="w-20 rounded border border-slate-300 px-2 py-1"
            />
          </label>
          <span className="text-slate-500">
            {anchor !== null ? `${anchor}쪽부터 — 끝 쪽을 눌러 주세요` : "아래 썸네일을 두 번 눌러서도 고를 수 있어요"}
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <Button onClick={create} disabled={creating || textPages === 0}>
            {creating ? "요청 중…" : `${start}–${end}쪽으로 개념 정리·문제 만들기`}
          </Button>
          <span className="text-xs text-slate-500">
            {textPages === 0 ? "선택한 범위에 텍스트가 있는 쪽이 없어요" : "개념 요약과 4지선다 최대 10문항을 만듭니다 (1~2분)"}
          </span>
        </div>
        {error && <ErrorBox message={error} />}
      </Card>

      {sets.length > 0 && (
        <Card>
          <h2 className="mb-2 font-semibold">이 자료로 만든 문제</h2>
          <ul className="divide-y divide-slate-100 text-sm">
            {sets.map((s) => (
              <li key={s.id}>
                <Link href={`/sets/${s.id}`} className="flex justify-between py-2 hover:text-indigo-700">
                  <span>
                    {s.start_page}–{s.end_page}쪽
                  </span>
                  <span className="text-slate-500">
                    {STATUS_LABEL[s.status]} · {formatDate(s.created_at)}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      )}

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4">
        {doc.pages.map((p) => {
          const selected = p.page >= start && p.page <= end;
          return (
            <button
              key={p.page}
              onClick={() => pick(p.page)}
              className={`overflow-hidden rounded-lg border-2 bg-white text-left transition ${
                selected ? "border-indigo-500" : "border-transparent opacity-60 hover:opacity-100"
              }`}
            >
              {/* eslint-disable-next-line @next/next/no-img-element -- 백엔드가 렌더링한 쪽 이미지 */}
              <img src={pageImageUrl(id, p.page, "thumb")} alt={`${p.page}쪽`} loading="lazy" className="aspect-[4/3] w-full object-contain bg-slate-100" />
              <div className="px-2 py-1.5 text-xs">
                <span className="font-semibold">{p.page}</span>{" "}
                <span className="text-slate-600">{p.title || "(텍스트 없음)"}</span>
                {p.skip_reason && <p className="mt-0.5 text-amber-700">출제 제외: 텍스트 없음</p>}
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}

"use client";

import { useEffect, useState } from "react";
import { api, pageImageUrl } from "@/lib/api";
import { Button } from "@/components/ui";

export type SourceTarget = {
  docId: string;
  page: number;
  evidence?: string;
  span?: [number, number] | null;
};

// 원본 슬라이드를 띄우고, 근거 문장 위치에 형광펜 상자를 겹쳐 그린다.
export default function SourceModal({ target, onClose }: { target: SourceTarget; onClose: () => void }) {
  const [boxes, setBoxes] = useState<[number, number, number, number][]>([]);
  const { docId, page, span, evidence } = target;

  useEffect(() => {
    if (!span) return;
    let alive = true;
    api.highlight(docId, page, span[0], span[1]).then(
      (r) => alive && setBoxes(r.boxes),
      () => {},
    );
    return () => {
      alive = false;
    };
  }, [docId, page, span]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4" onClick={onClose}>
      <div
        className="max-h-full w-full max-w-4xl overflow-auto rounded-xl bg-white p-4 shadow-xl"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label={`원본 ${page}쪽`}
      >
        <div className="mb-3 flex items-center justify-between">
          <h3 className="font-semibold">📄 원본 {page}쪽</h3>
          <Button variant="secondary" onClick={onClose}>
            닫기
          </Button>
        </div>
        <div className="relative">
          {/* eslint-disable-next-line @next/next/no-img-element -- 백엔드가 렌더링한 쪽 이미지 */}
          <img src={pageImageUrl(docId, page, "full")} alt={`원본 ${page}쪽`} className="w-full rounded border border-slate-200" />
          {boxes.map(([x0, y0, x1, y1], i) => (
            <span
              key={i}
              className="pointer-events-none absolute rounded-sm bg-yellow-300/45 ring-2 ring-yellow-400"
              style={{ left: `${x0 * 100}%`, top: `${y0 * 100}%`, width: `${(x1 - x0) * 100}%`, height: `${(y1 - y0) * 100}%` }}
            />
          ))}
        </div>
        {evidence && (
          <p className="mt-3 rounded-lg bg-yellow-50 px-3 py-2 text-sm text-slate-700">
            <span className="font-medium">근거 문장</span> “{evidence}”
          </p>
        )}
      </div>
    </div>
  );
}

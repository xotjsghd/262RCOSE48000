"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { ApiError, api, type DocumentInfo } from "@/lib/api";
import { Button, Card, ErrorBox, Spinner, formatDate } from "@/components/ui";

export default function HomeView() {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const [docs, setDocs] = useState<DocumentInfo[] | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.listDocuments().then((r) => setDocs(r.documents), (e: ApiError) => setError(e.message));
  }, []);

  async function upload(file: File) {
    setUploading(true);
    setError(null);
    try {
      const doc = await api.uploadDocument(file);
      router.push(`/documents/${doc.id}`);
    } catch (e) {
      setError((e as ApiError).message);
      setUploading(false);
    }
  }

  return (
    <div className="space-y-8">
      <section>
        <h1 className="text-2xl font-bold">강의자료로 복습 시작하기</h1>
        <p className="mt-2 text-sm text-slate-600">
          PDF를 올리고 학습 범위를 고르면 핵심 개념과 연습 문제를 만들어 줍니다. 틀린 문제는 원본 슬라이드에서 근거를 바로
          확인할 수 있어요.
        </p>
      </section>

      <Card>
        <div
          className="flex flex-col items-center gap-3 rounded-lg border-2 border-dashed border-slate-300 px-6 py-10 text-center"
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            const file = e.dataTransfer.files[0];
            if (file && !uploading) upload(file);
          }}
        >
          {uploading ? (
            <Spinner label="업로드하고 페이지별로 텍스트를 추출하는 중…" />
          ) : (
            <>
              <p className="font-medium">PDF 파일을 끌어다 놓거나 선택하세요</p>
              <p className="text-xs text-slate-500">50쪽·20MB 이하 · PPT는 PDF로 변환해서 올려 주세요</p>
              <Button onClick={() => input.current?.click()}>파일 선택</Button>
            </>
          )}
          <input
            ref={input}
            type="file"
            accept="application/pdf,.pdf"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) upload(file);
              e.target.value = "";
            }}
          />
        </div>
        <p className="mt-3 text-xs text-slate-500">
          올린 자료의 내용은 문제 생성을 위해 외부 AI(Claude API)로 전송됩니다. 사용 허가를 받은 자료만 올려 주세요.
        </p>
        {error && <div className="mt-4"><ErrorBox message={error} /></div>}
      </Card>

      <section>
        <h2 className="mb-3 font-semibold">최근 자료</h2>
        {docs === null && !error && <Spinner label="불러오는 중…" />}
        {docs?.length === 0 && <p className="text-sm text-slate-500">아직 올린 자료가 없습니다.</p>}
        <ul className="space-y-2">
          {docs?.map((d) => (
            <li key={d.id}>
              <Link
                href={`/documents/${d.id}`}
                className="flex items-center justify-between rounded-lg border border-slate-200 bg-white px-4 py-3 hover:border-indigo-300"
              >
                <span className="font-medium">{d.filename}</span>
                <span className="text-xs text-slate-500">
                  {d.page_count}쪽 · {formatDate(d.created_at)}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

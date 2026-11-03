
"use client";

import { useEffect, useState } from "react";

type Episode = {
  id: string;
  title: string;
  status: string;
  version: number;
  check_passed: boolean;
};

type Job = {
  status: "running" | "succeeded" | "failed";
  episode_id: string;
  episode_status?: string | null;
  error?: string | null;
};

type JobCreated = {
  job_id: string;
  status: string;
};

async function api<T>(
  path: string,
  token: string,
  method: "GET" | "POST" = "GET",
  body?: object
): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    method,
    headers: {
      Authorization: `Bearer ${token}`,
      ...(body ? { "Content-Type": "application/json" } : {}),
    },
    ...(body ? { body: JSON.stringify(body) } : {}),
    cache: "no-store",
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    const code = data?.error?.code;

    if (code === "budget_exceeded") {
      throw new Error("AI 생성 예산이 초과되었습니다.");
    }

    throw new Error(
      data?.error?.message ?? `서버 오류 (${response.status})`
    );
  }

  return data as T;
}

export default function AdminPanel({
  token,
}: {
  token: string;
}) {
  const [notes, setNotes] = useState("");
  const [episodes, setEpisodes] = useState<Episode[]>([]);
  const [filter, setFilter] = useState("in_review");
  const [jobId, setJobId] = useState("");
  const [job, setJob] = useState<Job | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  // Load the list whenever the filter changes or a reload is requested
  useEffect(() => {
    let cancelled = false;

    api<Episode[]>(`/admin/episodes?status=${filter}`, token)
      .then((data) => {
        if (!cancelled) setEpisodes(data);
      })
      .catch((error) => {
        if (!cancelled) {
          setMessage(
            error instanceof Error ? error.message : "목록 조회 실패"
          );
        }
      });

    return () => {
      cancelled = true;
    };
  }, [token, filter, reloadKey]);

  function refresh() {
    setReloadKey((key) => key + 1);
  }

  // Check generation status every 2 seconds
  useEffect(() => {
    if (!jobId) return;

    let cancelled = false;
    let pending = false;

    async function checkJob() {
      if (pending) return;
      pending = true;

      try {
        const result = await api<Job>(
          `/admin/generation-jobs/${encodeURIComponent(jobId)}`,
          token
        );

        if (cancelled) return;

        setJob(result);

        if (result.status !== "running") {
          setJobId("");

          if (result.status === "succeeded") {
            setMessage("에피소드 생성이 완료되었습니다!");
            setFilter("in_review");
            setReloadKey((key) => key + 1);
          } else {
            setMessage(result.error ?? "에피소드 생성 실패");
          }
        }
      } catch (error) {
        if (!cancelled) {
          setMessage(
            error instanceof Error ? error.message : "상태 확인 실패"
          );
          setJobId("");
        }
      } finally {
        pending = false;
      }
    }

    void checkJob();
    const timer = setInterval(() => void checkJob(), 2000);

    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [jobId, token]);

  async function generateEpisode() {
    if (busy || jobId) return;

    setBusy(true);
    setMessage("");
    setJob(null);

    try {
      const result = await api<JobCreated>(
        "/admin/generation-jobs",
        token,
        "POST",
        {
          unit: "g5s1_frac_add_sub",
          genre: "dungeon_adventure",
          question_count: 2,
          notes,
        }
      );

      setJobId(result.job_id);
      setMessage("AI가 에피소드를 생성하고 있습니다...");
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "생성 실패"
      );
    } finally {
      setBusy(false);
    }
  }

  async function publishEpisode(id: string) {
    if (busy) return;

    setBusy(true);
    setMessage("");

    try {
      await api(
        `/admin/episodes/${encodeURIComponent(id)}/publish`,
        token,
        "POST"
      );

      setMessage("에피소드가 게시되었습니다!");
      setFilter("published");
      refresh();
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "게시 실패"
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <h2 className="text-3xl font-bold text-amber-300">
        관리자 대시보드
      </h2>

      {/* GENERATE EPISODE */}

      <section className="rounded-2xl border border-slate-700 bg-slate-900 p-6">
        <h3 className="mb-4 text-xl font-bold">
          새 에피소드 생성
        </h3>

        <p className="mb-3 text-slate-300">
          단원: 5학년 분수의 덧셈과 뺄셈
        </p>

        <p className="mb-3 text-slate-300">
          장르: 던전 어드벤처
        </p>

        <p className="mb-4 text-slate-300">
          문제 개수: 2개
        </p>

        <textarea
          value={notes}
          maxLength={200}
          onChange={(e) => setNotes(e.target.value)}
          placeholder="에피소드에 대한 요청사항을 입력하세요."
          className="mb-4 min-h-28 w-full rounded-xl border border-slate-600 bg-slate-800 p-4 text-white"
        />

        <button
          disabled={busy || !!jobId}
          onClick={() => void generateEpisode()}
          className="rounded-xl bg-amber-400 px-6 py-3 font-bold text-slate-950 disabled:opacity-40"
        >
          {jobId ? "생성 중..." : "에피소드 생성"}
        </button>

        {job && (
          <p className="mt-4 text-sm text-slate-300">
            생성 상태: {job.status}
          </p>
        )}
      </section>

      {/* EPISODE LIST */}

      <section className="rounded-2xl border border-slate-700 bg-slate-900 p-6">
        <h3 className="mb-4 text-xl font-bold">
          에피소드 관리
        </h3>

        <div className="mb-5 flex flex-wrap gap-3">
          <select
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            className="rounded-xl border border-slate-600 bg-slate-800 p-3"
          >
            <option value="in_review">검토 대기</option>
            <option value="published">게시됨</option>
            <option value="generating">생성 중</option>
            <option value="check_failed">검사 실패</option>
            <option value="rejected">거절됨</option>
          </select>

          <button
            onClick={refresh}
            className="rounded-xl border border-slate-600 px-5 py-3"
          >
            목록 새로고침
          </button>
        </div>

        <div className="space-y-3">
          {episodes.map((episode) => (
            <div
              key={episode.id}
              className="rounded-xl border border-slate-600 p-4"
            >
              <h4 className="font-bold">{episode.title}</h4>

              <p className="mt-2 text-sm text-slate-400">
                상태: {episode.status} · 버전 {episode.version}
              </p>

              <p className="mt-1 text-sm text-slate-400">
                검사: {episode.check_passed ? "통과" : "미통과"}
              </p>

              {episode.status === "in_review" &&
                episode.check_passed && (
                  <button
                    disabled={busy}
                    onClick={() =>
                      void publishEpisode(episode.id)
                    }
                    className="mt-4 rounded-lg bg-green-500 px-5 py-2 font-bold text-white disabled:opacity-40"
                  >
                    게시하기
                  </button>
                )}
            </div>
          ))}

          {episodes.length === 0 && (
            <p className="text-slate-400">
              해당 상태의 에피소드가 없습니다.
            </p>
          )}
        </div>
      </section>

      {message && (
        <p role="status" className="rounded-xl bg-slate-800 p-4 text-amber-200">
          {message}
        </p>
      )}
    </div>
  );
}

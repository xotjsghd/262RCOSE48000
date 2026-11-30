
"use client";

import { useEffect, useState } from "react";

const STATUS_LABELS = {
  generating: "생성 중",
  in_review: "검토 대기",
  check_failed: "검사 실패",
  published: "게시됨",
  rejected: "반려됨",
};

const JOB_LABELS = {
  running: "생성 중",
  succeeded: "생성 완료",
  failed: "생성 실패",
};

type EpisodeStatus = keyof typeof STATUS_LABELS;

type Episode = {
  id: string;
  title: string;
  status: EpisodeStatus;
  version: number;
  check_passed: boolean;
};

type EpisodeDetail = {
  id: string;
  status: EpisodeStatus;
  version: number;
  episode: object | null;
  check_report: {
    passed: boolean;
    issues: { code: string; severity: "error" | "warning"; message: string; path: string | null }[];
  } | null;
};

type Catalog = { genres: { id: string; label: string }[] };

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
  method: "GET" | "POST" | "PUT" = "GET",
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
  const [genres, setGenres] = useState<Catalog["genres"]>([]);
  const [genre, setGenre] = useState("");
  const [detail, setDetail] = useState<EpisodeDetail | null>(null);
  const [episodeJson, setEpisodeJson] = useState("");
  const [notes, setNotes] = useState("");
  const [episodes, setEpisodes] = useState<Episode[]>([]);
  const [filter, setFilter] = useState("in_review");
  const [jobId, setJobId] = useState("");
  const [job, setJob] = useState<Job | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    api<Catalog>("/catalog", token)
      .then(({ genres }) => {
        if (cancelled) return;
        setGenres(genres);
        setGenre(genres[0]?.id ?? "");
      })
      .catch((error: Error) => {
        if (!cancelled) setMessage(error.message);
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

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
            setFilter(result.episode_status === "check_failed" ? "check_failed" : "in_review");
            setReloadKey((key) => key + 1);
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
    if (busy || jobId || !genre) return;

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
          genre,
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

  function showDetail(result: EpisodeDetail) {
    setDetail(result);
    setEpisodeJson(result.episode ? JSON.stringify(result.episode, null, 2) : "");
  }

  async function openDetail(id: string) {
    if (busy) return;
    setBusy(true);
    setMessage("");
    try {
      showDetail(await api<EpisodeDetail>(`/admin/episodes/${encodeURIComponent(id)}`, token));
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "상세 조회 실패");
    } finally {
      setBusy(false);
    }
  }

  async function saveEpisode() {
    if (busy || !detail) return;

    let episode: unknown;
    try {
      episode = JSON.parse(episodeJson);
    } catch {
      setMessage("올바른 JSON을 입력해 주세요.");
      return;
    }

    setBusy(true);
    setMessage("");
    try {
      const result = await api<EpisodeDetail>(
        `/admin/episodes/${encodeURIComponent(detail.id)}`,
        token,
        "PUT",
        { episode },
      );
      showDetail(result);
      setFilter(result.status);
      refresh();
      setMessage("에피소드를 저장했습니다.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "저장 실패");
    } finally {
      setBusy(false);
    }
  }

  async function updateStatus(id: string, action: "publish" | "reject") {
    if (busy) return;

    setBusy(true);
    setMessage("");

    try {
      const result = await api<EpisodeDetail>(
        `/admin/episodes/${encodeURIComponent(id)}/${action}`,
        token,
        "POST"
      );

      if (detail?.id === id) setDetail(result);
      setMessage(action === "publish" ? "에피소드를 게시했습니다." : "에피소드를 반려했습니다.");
      setFilter(result.status);
      refresh();
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "상태 변경 실패"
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

        <label className="mb-3 flex items-center gap-3 text-slate-300">
          장르
          <select
            value={genre}
            onChange={(event) => setGenre(event.target.value)}
            disabled={!genres.length || busy || Boolean(jobId)}
            className="rounded-xl border border-slate-600 bg-slate-800 p-2"
          >
            {!genres.length && <option value="">장르를 불러오는 중</option>}
            {genres.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
          </select>
        </label>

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
          disabled={busy || !!jobId || !genre}
          onClick={() => void generateEpisode()}
          className="rounded-xl bg-amber-400 px-6 py-3 font-bold text-slate-950 disabled:opacity-40"
        >
          {jobId ? "생성 중..." : "에피소드 생성"}
        </button>

        {job && (
          <p className="mt-4 text-sm text-slate-300">
            생성 상태: {JOB_LABELS[job.status]}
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
            {Object.entries(STATUS_LABELS).map(([status, label]) => (
              <option key={status} value={status}>{label}</option>
            ))}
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
                상태: {STATUS_LABELS[episode.status]} · 버전 {episode.version}
              </p>

              <p className="mt-1 text-sm text-slate-400">
                검사: {episode.check_passed ? "통과" : "미통과"}
              </p>

              <div className="mt-4 flex flex-wrap gap-3">
                <button
                  disabled={busy}
                  onClick={() => void openDetail(episode.id)}
                  className="rounded-lg border border-slate-600 px-5 py-2 disabled:opacity-40"
                >
                  상세 보기
                </button>
                {episode.status === "in_review" && episode.check_passed && (
                  <button
                    disabled={busy}
                    onClick={() => void updateStatus(episode.id, "publish")}
                    className="rounded-lg bg-green-600 px-5 py-2 font-bold text-white disabled:opacity-40"
                  >
                    게시하기
                  </button>
                )}
                {(episode.status === "in_review" || episode.status === "check_failed") && (
                  <button
                    disabled={busy}
                    onClick={() => void updateStatus(episode.id, "reject")}
                    className="rounded-lg border border-red-400 px-5 py-2 text-red-200 disabled:opacity-40"
                  >
                    반려하기
                  </button>
                )}
              </div>
            </div>
          ))}

          {episodes.length === 0 && (
            <p className="text-slate-400">
              해당 상태의 에피소드가 없습니다.
            </p>
          )}
        </div>
      </section>

      {detail && (
        <section className="space-y-4 rounded-2xl border border-slate-700 bg-slate-900 p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h3 className="text-xl font-bold">에피소드 상세</h3>
            <button
              disabled={busy}
              onClick={() => setDetail(null)}
              className="rounded-lg border border-slate-600 px-4 py-2"
            >
              닫기
            </button>
          </div>
          <p className="break-all text-slate-300">
            {detail.id} · {STATUS_LABELS[detail.status]} · 버전 {detail.version}
          </p>
          <div>
            <h4 className="font-bold">검사 결과</h4>
            {detail.check_report ? (
              <>
                <p>{detail.check_report.passed ? "통과" : "미통과"}</p>
                <ul className="mt-2 space-y-2">
                  {detail.check_report.issues.map((issue, index) => (
                    <li key={`${issue.code}-${index}`} className="rounded-lg bg-slate-800 p-3">
                      <span className={issue.severity === "error" ? "text-red-300" : "text-amber-300"}>
                        {issue.severity === "error" ? "오류" : "경고"}
                      </span>
                      {" · "}{issue.message}
                      {issue.path && <code className="mt-1 block break-all text-sm">{issue.path}</code>}
                    </li>
                  ))}
                </ul>
              </>
            ) : <p className="text-slate-400">검사 결과가 아직 없습니다.</p>}
          </div>
          {detail.episode && detail.status !== "generating" && (
            <>
              <label className="block">
                <span className="font-bold">에피소드 JSON</span>
                <textarea
                  value={episodeJson}
                  onChange={(event) => setEpisodeJson(event.target.value)}
                  disabled={busy}
                  spellCheck={false}
                  className="mt-2 min-h-64 w-full rounded-xl border border-slate-600 bg-slate-800 p-4 font-mono text-sm"
                />
              </label>
              <button
                disabled={busy}
                onClick={() => void saveEpisode()}
                className="rounded-lg bg-amber-400 px-5 py-2 font-bold text-slate-950 disabled:opacity-40"
              >
                JSON 저장
              </button>
            </>
          )}
        </section>
      )}

      {message && (
        <p role="status" className="rounded-xl bg-slate-800 p-4 text-amber-200">
          {message}
        </p>
      )}
    </div>
  );
}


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

// The backend's job error: the checks failed (a comic exists), or no comic came out and why.
function failureMessage(error: string | null | undefined): string {
  if (!error) return "에피소드 생성 실패";
  if (error.startsWith("Generation failed automatic checks")) {
    return "자동 검사를 통과하지 못했습니다. '상세 보기'에서 검사 결과를 확인하세요.";
  }
  if (error.startsWith("LLM call failed") || error.startsWith("LLM settings")) {
    return `AI 서버 호출에 실패했습니다. API 키·크레딧·네트워크를 확인하세요. (${error})`;
  }
  return `에피소드를 만들지 못했습니다. (${error})`;
}

type Episode = {
  id: string;
  title: string | null; // null when generation produced no comic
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

type Catalog = {
  units: { id: string; label: string }[];
  genres: { id: string; label: string }[];
};

// The genre each unit uses on the learning path (content/path.json); the admin may pick another.
const UNIT_GENRE: Record<string, string> = {
  g5s1_frac_equiv: "magic_shop",
  g5s1_frac_add_sub: "dungeon_adventure",
  g5s2_frac_mul: "school_mischief",
  g6s1_frac_div: "dungeon_adventure",
};

// Problem kinds per unit (engine rules.UNIT_KINDS), with their names for the form.
const UNIT_KINDS: Record<string, [string, string][]> = {
  g5s1_frac_equiv: [
    ["equiv_up", "크기가 같은 분수 (□/큰 분모)"],
    ["equiv_down", "약분 (□/작은 분모)"],
    ["common_den", "공통분모 구하기"],
    ["compare", "크기 비교 (더 큰 분수)"],
  ],
  g5s1_frac_add_sub: [
    ["add_proper", "진분수 + 진분수"],
    ["sub_proper", "진분수 − 진분수"],
    ["add_mixed", "대분수 + 대분수"],
    ["sub_mixed_borrow", "대분수 − 대분수 (받아내림)"],
  ],
  g5s2_frac_mul: [
    ["mul_proper_nat", "진분수 × 자연수"],
    ["mul_mixed_nat", "대분수 × 자연수"],
    ["mul_proper_proper", "진분수 × 진분수"],
    ["mul_mixed_mixed", "대분수 × 대분수"],
  ],
  g6s1_frac_div: [
    ["div_nat_nat", "자연수 ÷ 자연수"],
    ["div_proper_nat", "진분수 ÷ 자연수"],
    ["div_mixed_nat", "대분수 ÷ 자연수"],
  ],
};

function defaultKinds(unit: string, count: number): string[] {
  const kinds = UNIT_KINDS[unit] ?? [];
  return Array.from({ length: count }, (_, index) => kinds[index % Math.max(kinds.length, 1)]?.[0] ?? "");
}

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
  const [units, setUnits] = useState<Catalog["units"]>([]);
  const [unit, setUnit] = useState("");
  const [genres, setGenres] = useState<Catalog["genres"]>([]);
  const [genre, setGenre] = useState("");
  const [questionCount, setQuestionCount] = useState(2);
  const [chooseKinds, setChooseKinds] = useState(false);
  const [kinds, setKinds] = useState<string[]>([]);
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
      .then(({ units, genres }) => {
        if (cancelled) return;
        const first = units.find((item) => item.id === "g5s1_frac_add_sub") ?? units[0];
        setUnits(units);
        setUnit(first?.id ?? "");
        setGenres(genres);
        setGenre(UNIT_GENRE[first?.id ?? ""] ?? genres[0]?.id ?? "");
        setKinds(defaultKinds(first?.id ?? "", 2));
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
            setMessage(failureMessage(result.error));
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
    if (busy || jobId || !genre || !unit) return;

    setBusy(true);
    setMessage("");
    setJob(null);

    try {
      const result = await api<JobCreated>(
        "/admin/generation-jobs",
        token,
        "POST",
        {
          unit,
          genre,
          question_count: questionCount,
          notes,
          ...(chooseKinds ? { kinds: kinds.slice(0, questionCount) } : {}),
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

        <label className="mb-3 flex items-center gap-3 text-slate-300">
          단원
          <select
            value={unit}
            onChange={(event) => {
              const next = event.target.value;
              setUnit(next);
              setGenre(UNIT_GENRE[next] ?? genre);
              setKinds(defaultKinds(next, questionCount));
            }}
            disabled={!units.length || busy || Boolean(jobId)}
            className="rounded-xl border border-slate-600 bg-slate-800 p-2"
            aria-label="단원"
          >
            {!units.length && <option value="">단원을 불러오는 중</option>}
            {units.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
          </select>
        </label>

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

        <label className="mb-3 flex items-center gap-3 text-slate-300">
          문제 개수
          <select
            value={questionCount}
            onChange={(event) => {
              const count = Number(event.target.value);
              setQuestionCount(count);
              setKinds((old) => {
                const fill = defaultKinds(unit, count);
                return fill.map((kind, index) => old[index] || kind);
              });
            }}
            disabled={busy || Boolean(jobId)}
            className="rounded-xl border border-slate-600 bg-slate-800 p-2"
            aria-label="문제 개수"
          >
            {[1, 2, 3].map((count) => <option key={count} value={count}>{count}개</option>)}
          </select>
        </label>

        <label className="mb-2 flex items-center gap-2 text-slate-300">
          <input
            type="checkbox"
            checked={chooseKinds}
            onChange={(event) => setChooseKinds(event.target.checked)}
            disabled={busy || Boolean(jobId)}
          />
          문제 유형 직접 고르기 (끄면 단원 기본 구성)
        </label>

        {chooseKinds && (
          <div className="mb-4 grid gap-2 sm:grid-cols-3">
            {Array.from({ length: questionCount }, (_, index) => (
              <label key={index} className="text-sm text-slate-300">
                {index + 1}번 문제
                <select
                  value={kinds[index] ?? ""}
                  onChange={(event) =>
                    setKinds((old) => {
                      const next = [...old];
                      next[index] = event.target.value;
                      return next;
                    })
                  }
                  disabled={busy || Boolean(jobId)}
                  className="mt-1 block w-full rounded-xl border border-slate-600 bg-slate-800 p-2"
                >
                  {(UNIT_KINDS[unit] ?? []).map(([id, label]) => (
                    <option key={id} value={id}>{label}</option>
                  ))}
                </select>
              </label>
            ))}
          </div>
        )}

        <textarea
          value={notes}
          maxLength={600}
          onChange={(e) => setNotes(e.target.value)}
          placeholder="에피소드에 대한 요청사항을 입력하세요."
          className="mb-4 min-h-28 w-full rounded-xl border border-slate-600 bg-slate-800 p-4 text-white"
        />

        <button
          disabled={busy || !!jobId || !genre || !unit}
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
              <h4 className="font-bold">{episode.title ?? `${episode.id} (만화 없음)`}</h4>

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

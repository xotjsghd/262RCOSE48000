"use client";

import type { EpisodeListItem, PathLesson, PathUnit, PathView } from "./api";
import { genreInfo } from "./genres";
import { buttonClass, cardClass, displayFont, softButtonClass } from "./ui";

// The student's home: today's goal, "이어서 하기", then every unit as a winding path of
// lessons (comic, practice, challenge). Locked lessons stay visible so the road ahead shows.

const lessonIcon: Record<PathLesson["type"], string> = {
  story: "📖",
  practice: "✏️",
  challenge: "🏆",
};

const lessonKind: Record<PathLesson["type"], string> = {
  story: "만화",
  practice: "연습",
  challenge: "도전",
};

// Sideways offset (rem) of each node, mirrored on every other unit: a gentle S-curve.
const curve = [0, 2.6, 3.6, 2.6, 0];

function semester(label: string): string {
  const match = /^(\d)-(\d)/.exec(label);
  return match ? `${match[1]}학년 ${match[2]}학기` : label;
}

export function StarPieces({ count, size = "md" }: { count: number; size?: "sm" | "md" }) {
  const box = size === "sm" ? "text-base" : "text-2xl";
  return (
    <span className={`inline-flex gap-0.5 ${box}`} aria-label={`별 조각 ${count}/4`}>
      {[0, 1, 2, 3].map((index) => (
        <span
          key={index}
          aria-hidden="true"
          className={index < count ? "" : "opacity-25 grayscale"}
        >
          ⭐
        </span>
      ))}
    </span>
  );
}

function LessonNode({
  lesson,
  offset,
  current,
  busy,
  onOpen,
}: {
  lesson: PathLesson;
  offset: number;
  current: boolean;
  busy: boolean;
  onOpen: (lesson: PathLesson) => void;
}) {
  const look =
    lesson.state === "done"
      ? "bg-amber-300"
      : lesson.state === "open"
        ? "bg-sky-300"
        : "bg-slate-200 text-slate-400";
  return (
    <li className="flex flex-col items-center" style={{ transform: `translateX(${offset}rem)` }}>
      {current && (
        <span
          className={`${displayFont} mb-1 animate-bounce rounded-xl border-2 border-slate-800 bg-white px-2 py-0.5 text-sm`}
        >
          여기부터!
        </span>
      )}
      <button
        type="button"
        disabled={busy}
        onClick={() => onOpen(lesson)}
        aria-label={`${lessonKind[lesson.type]}: ${lesson.title}${
          lesson.state === "done" ? " (완료)" : lesson.state === "locked" ? " (잠김)" : ""
        }`}
        data-lesson={lesson.id}
        data-state={lesson.state}
        className={`relative grid h-[4.5rem] w-[4.5rem] place-items-center rounded-full border-[3px] border-slate-800 text-3xl shadow-[0_5px_0_#1e293b] transition active:translate-y-1 active:shadow-none disabled:opacity-60 ${look} ${
          current ? "ring-4 ring-amber-400 ring-offset-2" : ""
        }`}
      >
        <span aria-hidden="true" className={lesson.state === "locked" ? "opacity-40 grayscale" : ""}>
          {lessonIcon[lesson.type]}
        </span>
        {lesson.state === "done" && (
          <span
            aria-hidden="true"
            className="absolute -right-1 -bottom-1 grid h-7 w-7 place-items-center rounded-full border-2 border-slate-800 bg-emerald-400 text-sm font-black text-white"
          >
            ✓
          </span>
        )}
        {lesson.state === "locked" && (
          <span aria-hidden="true" className="absolute -right-1 -bottom-1 text-lg">
            🔒
          </span>
        )}
      </button>
      <span
        className={`mt-2 max-w-[9.5rem] text-center text-sm leading-tight break-keep ${
          lesson.state === "locked" ? "text-slate-400" : "font-bold text-slate-700"
        }`}
      >
        <span className="block text-xs font-normal text-slate-500">
          {lessonKind[lesson.type]}
          {lesson.count ? ` · ${lesson.count}문제` : ""}
        </span>
        {lesson.title}
      </span>
    </li>
  );
}

function UnitBlock({
  unit,
  index,
  currentId,
  extras,
  busy,
  onOpen,
  onRead,
}: {
  unit: PathUnit;
  index: number;
  currentId: string | null;
  extras: EpisodeListItem[];
  busy: boolean;
  onOpen: (lesson: PathLesson) => void;
  onRead: (episodeId: string) => void;
}) {
  const genre = genreInfo(unit.genre);
  const side = index % 2 ? -1 : 1;
  const done = unit.lessons.filter((lesson) => lesson.state === "done").length;
  return (
    <section aria-label={unit.label} className="mb-8" data-unit={unit.id}>
      <div
        className="relative overflow-hidden rounded-3xl border-[3px] border-slate-800 bg-slate-800 bg-cover bg-center p-4 text-white shadow-[5px_5px_0_#1e293b] sm:p-5"
        style={
          genre
            ? {
                backgroundImage: `linear-gradient(90deg, rgba(15,23,42,.88), rgba(15,23,42,.45)), url("/assets/bg/${genre.background}.png")`,
              }
            : undefined
        }
      >
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="text-xs font-bold text-amber-200 sm:text-sm">
              {semester(unit.label)} · {genre?.name ?? unit.genre}
            </p>
            <h3 className={`${displayFont} mt-0.5 text-2xl break-keep sm:text-3xl`}>{unit.title}</h3>
            {genre && <p className="mt-1 text-sm break-keep text-slate-100">{genre.blurb}</p>}
            <p className="mt-1 flex flex-wrap gap-1 text-[11px] text-slate-200 sm:text-xs">
              {unit.standards.map((code) => (
                <span key={code} className="rounded-full bg-white/15 px-2 py-0.5">
                  [{code}]
                </span>
              ))}
            </p>
          </div>
          <div className="shrink-0 text-center">
            <span
              aria-label={unit.star_piece ? "별 조각 획득" : "별 조각 미획득"}
              className={`block text-3xl ${unit.star_piece ? "" : "opacity-30 grayscale"}`}
            >
              ⭐
            </span>
            <span className="text-xs font-bold text-slate-200">
              {done}/{unit.lessons.length}
            </span>
          </div>
        </div>
      </div>

      <ol className="mt-5 flex flex-col items-center gap-5">
        {unit.lessons.map((lesson, lessonIndex) => (
          <LessonNode
            key={lesson.id}
            lesson={lesson}
            offset={curve[lessonIndex % curve.length] * side}
            current={lesson.id === currentId}
            busy={busy}
            onOpen={onOpen}
          />
        ))}
      </ol>

      {extras.length > 0 && (
        <div className="mt-6" data-extras={unit.id}>
          <p className={`${displayFont} mb-2 text-base text-slate-600`}>📚 더 읽을 이야기</p>
          <ul className="grid gap-2 sm:grid-cols-2">
            {extras.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => onRead(item.id)}
                  className="flex w-full items-center justify-between gap-2 rounded-2xl border-[3px] border-slate-800 bg-white px-3 py-2 text-left shadow-[3px_3px_0_#1e293b] transition hover:bg-amber-50 active:translate-y-0.5 active:shadow-none disabled:opacity-50"
                >
                  <span className="min-w-0 text-sm font-bold break-keep">{item.title}</span>
                  <span className="shrink-0 text-sm">{item.completed ? "⭐" : "📖"}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

export default function PathMap({
  path,
  extras,
  busy,
  onOpen,
  onRead,
  onIntro,
}: {
  path: PathView;
  extras: EpisodeListItem[];
  busy: boolean;
  onOpen: (lesson: PathLesson) => void;
  onRead: (episodeId: string) => void;
  onIntro: () => void;
}) {
  const { progress } = path;
  const goal = Math.max(progress.daily_goal_xp, 1);
  const reached = progress.xp_today >= goal;
  const next = path.units
    .flatMap((unit) => unit.lessons)
    .find((lesson) => lesson.id === path.continue_lesson_id);

  return (
    <div>
      <section className={`${cardClass} mb-8`}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0 flex-1">
            <p className={`${displayFont} text-lg`}>
              {reached ? "오늘 목표 달성! 🎉" : "오늘의 목표"}
            </p>
            <div
              className="mt-1 h-4 overflow-hidden rounded-full border-2 border-slate-800 bg-slate-100"
              role="progressbar"
              aria-label="오늘의 목표"
              aria-valuemin={0}
              aria-valuemax={goal}
              aria-valuenow={Math.min(progress.xp_today, goal)}
            >
              <div
                className="h-full bg-amber-400 transition-[width] duration-700"
                style={{ width: `${Math.min(100, (progress.xp_today * 100) / goal)}%` }}
              />
            </div>
            <p className="mt-1 text-sm text-slate-600">
              {progress.xp_today} / {goal} XP
            </p>
          </div>
          <div className="text-center">
            <StarPieces count={progress.star_pieces} />
            <p className="text-xs text-slate-600">
              {progress.star_pieces >= 4 ? "온전한 별 완성!" : `별 조각 ${progress.star_pieces}/4`}
            </p>
          </div>
        </div>

        {next ? (
          <button
            type="button"
            disabled={busy}
            onClick={() => onOpen(next)}
            className={`${buttonClass} mt-4 w-full text-xl`}
          >
            이어서 하기 → <span className="break-keep">{next.title}</span>
          </button>
        ) : (
          <p className={`${displayFont} mt-4 text-center text-lg text-emerald-700`}>
            모든 레슨을 끝냈어요! 좋아하는 레슨을 다시 해 봐요.
          </p>
        )}
      </section>

      {path.units.map((unit, index) => (
        <UnitBlock
          key={unit.id}
          unit={unit}
          index={index}
          currentId={path.continue_lesson_id}
          extras={extras.filter((item) => item.unit === unit.id)}
          busy={busy}
          onOpen={onOpen}
          onRead={onRead}
        />
      ))}

      {path.coming_soon.length > 0 && (
        <section aria-label="곧 열리는 단원" className="mb-6">
          <h3 className={`${displayFont} mb-3 text-xl text-slate-600`}>곧 열려요</h3>
          <ul className="grid gap-3 sm:grid-cols-2">
            {path.coming_soon.map((item) => (
              <li
                key={`${item.grade}-${item.title}`}
                className="flex items-center gap-3 rounded-2xl border-[3px] border-dashed border-slate-400 bg-white/70 p-3 text-slate-500"
              >
                <span aria-hidden="true" className="text-2xl">
                  🔒
                </span>
                <span>
                  <span className="block text-xs">{item.grade}학년</span>
                  <span className={`${displayFont} text-lg`}>{item.title}</span>
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <p className="mb-4 text-center">
        <button type="button" onClick={onIntro} className={`${softButtonClass} text-sm`}>
          👋 파이와 루트 다시 보기
        </button>
      </p>
    </div>
  );
}

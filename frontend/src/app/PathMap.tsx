"use client";

import type { EpisodeListItem, PathLesson, PathUnit, PathView } from "./api";
import { genreInfo } from "./genres";
import { MathText } from "./MathText";
import { propIcon } from "./propIcons";
import { buttonBase, cardBase, displayFont, softButtonClass } from "./ui";
import { storyProp, unitCover } from "./unitCovers";

// The student's home: today's goal and "이어서 하기", then every unit as one card: a cover with
// the adventure's name, the unit and a worked example in math symbols, then its five lessons
// (comic, practice, challenge) in a row. Two cards per row on a computer, so all units and
// lessons show at a glance; locked lessons stay visible so the road ahead shows.

// A dark outline around light display text on a picture.
const outline = [
  "0 2px 0 #1e293b",
  "2px 0 0 #1e293b",
  "-2px 0 0 #1e293b",
  "0 -2px 0 #1e293b",
  "2px 2px 0 #1e293b",
  "-2px 2px 0 #1e293b",
  "2px -2px 0 #1e293b",
  "-2px -2px 0 #1e293b",
  "0 4px 0 #1e293b",
].join(", ");

// A prop drawn as its Fluent Emoji 3D icon (emoji text when the icon is not bundled). Used as an
// absolute or grid child, so it is a block box without a display class of its own.
function Sticker({ emoji, className }: { emoji: string; className: string }) {
  const icon = propIcon(emoji);
  return icon ? (
    <span
      aria-hidden="true"
      className={`bg-contain bg-center bg-no-repeat ${className}`}
      style={{ backgroundImage: `url("${icon}")` }}
    />
  ) : (
    <span aria-hidden="true" className={className}>
      {emoji}
    </span>
  );
}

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
  current,
  busy,
  onOpen,
}: {
  lesson: PathLesson;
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
  const locked = lesson.state === "locked";
  const prop = lesson.type === "story" ? storyProp(lesson.episode_id) : undefined;
  return (
    <li className="relative flex min-w-0 flex-col items-center text-center">
      {current && (
        <span
          className={`${displayFont} absolute -top-6 z-20 animate-bounce whitespace-nowrap rounded-lg border-2 border-slate-800 bg-white px-1.5 text-xs`}
        >
          여기부터!
        </span>
      )}
      <button
        type="button"
        disabled={busy}
        onClick={() => onOpen(lesson)}
        title={lesson.title}
        aria-label={`${lessonKind[lesson.type]}: ${lesson.title}${
          lesson.state === "done" ? " (완료)" : locked ? " (잠김)" : ""
        }`}
        data-lesson={lesson.id}
        data-state={lesson.state}
        className={`relative z-10 grid h-12 w-12 place-items-center rounded-full border-[3px] border-slate-800 text-2xl shadow-[0_4px_0_#1e293b] transition active:translate-y-1 active:shadow-none disabled:opacity-60 sm:h-14 sm:w-14 ${look} ${
          current ? "ring-4 ring-amber-400 ring-offset-2" : ""
        }`}
      >
        {prop ? (
          <Sticker
            emoji={prop}
            className={`h-8 w-8 sm:h-9 sm:w-9 ${locked ? "opacity-40 grayscale" : ""}`}
          />
        ) : (
          <span aria-hidden="true" className={locked ? "opacity-40 grayscale" : ""}>
            {lessonIcon[lesson.type]}
          </span>
        )}
        {lesson.state === "done" && (
          <span
            aria-hidden="true"
            className="absolute -right-1.5 -bottom-1 grid h-5 w-5 place-items-center rounded-full border-2 border-slate-800 bg-emerald-400 text-[10px] font-black text-white"
          >
            ✓
          </span>
        )}
        {locked && (
          <span aria-hidden="true" className="absolute -right-1.5 -bottom-1 text-sm">
            🔒
          </span>
        )}
      </button>
      <span className="mt-1.5 text-[11px] leading-none text-slate-500">
        {lessonKind[lesson.type]}
        {lesson.count ? ` ${lesson.count}` : ""}
      </span>
      <span
        className={`mt-0.5 line-clamp-2 w-full text-[11px] leading-tight break-keep sm:text-xs ${
          locked ? "text-slate-400" : "font-bold text-slate-700"
        }`}
      >
        {lesson.title}
      </span>
    </li>
  );
}

function UnitCard({
  unit,
  currentId,
  extras,
  busy,
  onOpen,
  onRead,
}: {
  unit: PathUnit;
  currentId: string | null;
  extras: EpisodeListItem[];
  busy: boolean;
  onOpen: (lesson: PathLesson) => void;
  onRead: (episodeId: string) => void;
}) {
  const genre = genreInfo(unit.genre);
  const cover = unitCover(unit.id);
  const picture = cover?.background ?? genre?.background;
  const done = unit.lessons.filter((lesson) => lesson.state === "done").length;
  // The track fills up to the last lesson of the unbroken run of finished ones.
  let run = 0;
  while (run < unit.lessons.length && unit.lessons[run].state === "done") run += 1;
  const columns = unit.lessons.length;
  const fill = columns > 1 ? (Math.max(run - 1, 0) / (columns - 1)) * (100 - 100 / columns) : 0;

  return (
    <section
      aria-label={unit.label}
      className={`${cardBase} flex flex-col p-2.5 sm:p-3`}
      data-unit={unit.id}
    >
      {/* Cover: the adventure's picture and name, the unit, and a worked example. */}
      <div
        className="relative h-36 shrink-0 overflow-hidden rounded-2xl border-2 border-slate-800 bg-slate-700 bg-cover bg-center"
        style={
          picture
            ? {
                backgroundImage: `linear-gradient(90deg, rgba(15,23,42,.92) 0%, rgba(15,23,42,.72) 42%, rgba(15,23,42,.08) 74%), url("/assets/bg/${picture}.png")`,
              }
            : undefined
        }
      >
        {cover && (
          <div aria-hidden="true" className="pointer-events-none absolute inset-y-0 right-0 w-[40%]">
            <span
              className="absolute top-1 left-[2%] aspect-square h-[52%] bg-contain bg-center bg-no-repeat"
              style={{ backgroundImage: `url("/assets/chars/buddy_${cover.buddy}_stand.png")` }}
            />
            <span
              className="absolute -right-4 -bottom-4 aspect-square h-[122%] bg-contain bg-bottom bg-no-repeat"
              style={{ backgroundImage: `url("/assets/chars/hero_${cover.hero}_stand.png")` }}
            />
            <Sticker
              emoji={cover.props[0]}
              className="absolute bottom-1.5 left-[2%] h-10 w-10 -rotate-12 drop-shadow-[0_2px_0_rgba(15,23,42,.55)] sm:h-12 sm:w-12"
            />
            <Sticker
              emoji={cover.props[1]}
              className="absolute top-[44%] left-[26%] hidden h-10 w-10 rotate-12 drop-shadow-[0_2px_0_rgba(15,23,42,.55)] sm:block"
            />
          </div>
        )}

        <div className="relative z-10 flex h-full max-w-[68%] flex-col justify-center px-3 text-white sm:px-4">
          <p className="truncate text-[11px] font-bold text-sky-100 sm:text-xs">
            {semester(unit.label)}
          </p>
          <p
            className={`${displayFont} mt-0.5 truncate text-[1.65rem] leading-tight text-amber-300 sm:text-[2rem]`}
            style={{ textShadow: outline }}
          >
            {genre?.name ?? unit.genre}
            {cover?.part && (
              <span className="ml-1.5 text-xl text-white sm:text-2xl">{cover.part}</span>
            )}
          </p>
          <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1">
            <h3 className={`${displayFont} text-lg leading-tight sm:text-xl`}>{unit.title}</h3>
            {cover && (
              <span className="rounded-lg border-2 border-slate-800 bg-white px-1.5 text-base font-black whitespace-nowrap text-slate-900 shadow-[2px_2px_0_#1e293b] sm:text-lg">
                <MathText text={cover.example} />
              </span>
            )}
          </div>
          {genre && (
            <p className="mt-1 hidden truncate text-xs text-slate-200 sm:block">{genre.blurb}</p>
          )}
        </div>

        <div className="absolute top-1.5 right-1.5 z-20 flex items-center gap-0.5 rounded-full border-2 border-slate-800 bg-white px-1.5 text-xs font-black text-slate-800">
          <span
            aria-label={unit.star_piece ? "별 조각 획득" : "별 조각 미획득"}
            className={unit.star_piece ? "" : "opacity-30 grayscale"}
          >
            ⭐
          </span>
          {done}/{unit.lessons.length}
        </div>
      </div>

      <div className="flex flex-1 flex-col justify-center">
        <div className="relative pt-7">
          {/* The road between the lessons, filled as far as the student has come. */}
          <span
            aria-hidden="true"
            className="absolute top-[3.25rem] h-1.5 -translate-y-1/2 rounded-full bg-slate-200 sm:top-[3.5rem]"
            style={{ left: `${50 / columns}%`, right: `${50 / columns}%` }}
          />
          <span
            aria-hidden="true"
            className="absolute top-[3.25rem] h-1.5 -translate-y-1/2 rounded-full bg-amber-400 transition-[width] duration-700 sm:top-[3.5rem]"
            style={{ left: `${50 / columns}%`, width: `${fill}%` }}
          />
          <ol
            className="relative grid gap-1"
            style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }}
          >
            {unit.lessons.map((lesson) => (
              <LessonNode
                key={lesson.id}
                lesson={lesson}
                current={lesson.id === currentId}
                busy={busy}
                onOpen={onOpen}
              />
            ))}
          </ol>
        </div>

        {extras.length > 0 && (
          <div className="mt-2.5 flex flex-wrap items-center gap-1.5" data-extras={unit.id}>
            <span className="text-xs font-bold text-slate-500">📚 더 읽을 이야기</span>
            {extras.map((item) => (
              <button
                key={item.id}
                type="button"
                disabled={busy}
                onClick={() => onRead(item.id)}
                title={item.title}
                className="flex max-w-[13rem] items-center gap-1 rounded-full border-2 border-slate-800 bg-white px-2.5 py-0.5 text-xs font-bold transition hover:bg-amber-50 active:translate-y-0.5 disabled:opacity-50"
              >
                <span aria-hidden="true">{item.completed ? "⭐" : "📖"}</span>
                <span className="truncate">{item.title}</span>
              </button>
            ))}
          </div>
        )}
      </div>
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
      {/* Today: goal, star pieces, and the one big button. */}
      <section className={`${cardBase} mb-4 p-3 sm:p-4`}>
        <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
          <div className="min-w-[9rem] flex-1">
            <p className={`${displayFont} text-base`}>
              {reached ? "오늘 목표 달성! 🎉" : "오늘의 목표"}
              <span className="ml-2 font-sans text-sm font-normal text-slate-600">
                {progress.xp_today} / {goal} XP
              </span>
            </p>
            <div
              className="mt-1 h-3.5 overflow-hidden rounded-full border-2 border-slate-800 bg-slate-100"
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
          </div>
          <div className="text-center">
            <StarPieces count={progress.star_pieces} size="sm" />
            <p className="text-xs text-slate-600">
              {progress.star_pieces >= 4 ? "온전한 별 완성!" : `별 조각 ${progress.star_pieces}/4`}
            </p>
          </div>
          {next ? (
            <button
              type="button"
              disabled={busy}
              onClick={() => onOpen(next)}
              className={`${buttonBase} flex w-full min-w-0 items-center justify-center gap-1 px-4 py-2.5 text-lg md:w-auto md:max-w-[26rem] md:flex-1`}
            >
              <span className="shrink-0">이어서 하기 →</span>
              <span className="truncate">{next.title}</span>
            </button>
          ) : (
            <p className={`${displayFont} w-full text-center text-lg text-emerald-700 md:w-auto`}>
              모든 레슨을 끝냈어요! 좋아하는 레슨을 다시 해 봐요.
            </p>
          )}
        </div>
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {path.units.map((unit) => (
          <UnitCard
            key={unit.id}
            unit={unit}
            currentId={path.continue_lesson_id}
            extras={extras.filter((item) => item.unit === unit.id)}
            busy={busy}
            onOpen={onOpen}
            onRead={onRead}
          />
        ))}
      </div>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
        {path.coming_soon.length > 0 && (
          <section aria-label="곧 열리는 단원" className="flex flex-wrap items-center gap-1.5">
            <h3 className={`${displayFont} text-sm text-slate-600`}>🔒 곧 열려요</h3>
            {path.coming_soon.map((item) => (
              <span
                key={`${item.grade}-${item.title}`}
                className="rounded-full border-2 border-dashed border-slate-400 bg-white/70 px-2.5 py-0.5 text-xs text-slate-500"
              >
                {item.grade}학년 {item.title}
              </span>
            ))}
          </section>
        )}
        <button type="button" onClick={onIntro} className={`${softButtonClass} text-sm`}>
          👋 파이와 루트 다시 보기
        </button>
      </div>
    </div>
  );
}

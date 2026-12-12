"use client";

import Image from "next/image";
import { useEffect, useRef } from "react";
import type { Reward } from "./api";
import { StarPieces } from "./PathMap";
import { playSound } from "./sounds";
import { buttonClass, cardClass, displayFont } from "./ui";

// After a lesson: XP earned, today's goal, the streak, and the star-piece moment when a unit is finished.

export default function LessonDone({
  reward,
  title,
  score,
  busy,
  onContinue,
}: {
  reward: Reward;
  title: string;
  score: { correct: number; total: number } | null;
  busy: boolean;
  onContinue: () => void;
}) {
  const { progress } = reward;
  const goal = Math.max(progress.daily_goal_xp, 1);
  const reached = progress.xp_today >= goal;
  const played = useRef(false);

  useEffect(() => {
    if (played.current) return;
    played.current = true;
    playSound(reward.star_piece ? "star" : "done");
  }, [reward.star_piece]);

  return (
    <section className={`${cardClass} mx-auto max-w-lg text-center`} aria-label="레슨 완료">
      <div className="flex items-end justify-center">
        <Image
          src="/assets/chars/hero_happy_stand.png"
          alt="파이"
          width={640}
          height={640}
          unoptimized
          className="-mx-3 h-32 w-32 object-contain sm:h-36 sm:w-36"
        />
        <Image
          src="/assets/chars/buddy_happy_stand.png"
          alt="루트"
          width={640}
          height={640}
          unoptimized
          className="-mx-3 h-24 w-24 object-contain sm:h-28 sm:w-28"
        />
      </div>

      <h2 className={`${displayFont} text-3xl text-amber-500 [text-shadow:2px_2px_0_#1e293b] sm:text-4xl`}>
        레슨 완료!
      </h2>
      <p className="mt-1 text-sm break-keep text-slate-600">{title}</p>

      {reward.star_piece && (
        <div className="my-4 rounded-2xl border-[3px] border-amber-500 bg-amber-50 p-4" role="status">
          <span
            aria-hidden="true"
            className="mx-auto block h-16 w-16 animate-bounce bg-[url('/assets/fx/star.png')] bg-contain bg-center bg-no-repeat drop-shadow-[0_0_1px_#78350f]"
          />
          <p className={`${displayFont} text-2xl text-amber-600`}>
            {progress.star_pieces >= 4 ? "온전한 별 완성!" : "별 조각 획득!"}
          </p>
          <p className="mt-1 text-sm break-keep text-slate-700">
            {progress.star_pieces >= 4
              ? "네 조각을 모두 모아 온전한 별을 되찾았어요!"
              : "이 단원의 레슨을 모두 끝냈어요."}
          </p>
          <div className="mt-2">
            <StarPieces count={progress.star_pieces} />
          </div>
        </div>
      )}

      <div className="mt-4 grid grid-cols-2 gap-3">
        <div className="rounded-2xl border-[3px] border-slate-800 bg-amber-100 p-3">
          <p className="text-xs font-bold text-slate-600">얻은 XP</p>
          <p className={`${displayFont} text-3xl`} data-xp={reward.xp_earned}>
            +{reward.xp_earned}
          </p>
          {reward.perfect && <p className="text-xs font-bold text-amber-700">실수 없이 보너스!</p>}
        </div>
        <div className="rounded-2xl border-[3px] border-slate-800 bg-orange-100 p-3">
          <p className="text-xs font-bold text-slate-600">연속 학습</p>
          <p className={`${displayFont} text-3xl`}>🔥 {progress.streak_days}일</p>
        </div>
      </div>

      {score && (
        <p className="mt-3 font-bold break-keep text-slate-700">
          {score.total}문제 중 {score.correct}문제를 한 번에 맞혔어요!
        </p>
      )}

      <div className="mt-4 text-left">
        <p className={`${displayFont} text-base`}>{reached ? "오늘 목표 달성! 🎉" : "오늘의 목표"}</p>
        <div className="mt-1 h-4 overflow-hidden rounded-full border-2 border-slate-800 bg-slate-100">
          <div
            className="h-full bg-amber-400 transition-[width] duration-700"
            style={{ width: `${Math.min(100, (progress.xp_today * 100) / goal)}%` }}
          />
        </div>
        <p className="mt-1 text-sm text-slate-600">
          {progress.xp_today} / {goal} XP
        </p>
      </div>

      <button
        type="button"
        className={`${buttonClass} mt-5 w-full`}
        onClick={onContinue}
        disabled={busy}
        autoFocus
      >
        {busy ? "지도로 가는 중..." : "계속하기"}
      </button>
    </section>
  );
}

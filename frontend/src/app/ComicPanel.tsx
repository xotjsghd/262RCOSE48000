"use client";

import { useRef, useState } from "react";
import Image from "next/image";

export type ComicFractionValue = {
  whole: number;
  num: number;
  den: number;
};

export type ComicFractionInputValue = {
  whole: string;
  num: string;
  den: string;
};

export type ComicCharacter = {
  id: "hero" | "buddy";
  expression: "neutral" | "happy" | "surprised" | "confused";
  pose: "stand" | "point";
  position: "left" | "center" | "right";
};

export type ComicBubble = {
  speaker: "hero" | "buddy" | "narrator";
  text: string;
  style?: "normal" | "shout" | "thought";
};

export type ComicDiagram = {
  type?: "fraction_bar";
  den?: number;
  shaded?: number;
  label?: string | null;
};

export type ComicCut = {
  id: string;
  background:
    | "bg_dungeon_gate"
    | "bg_dungeon_hall"
    | "bg_potion_room"
    | "bg_shop_front"
    | "bg_shop_kitchen"
    | "bg_shop_storage"
    | "bg_school_classroom"
    | "bg_school_cafeteria"
    | "bg_school_playground";
  effect?: "shake" | "boom" | "sparkle" | "flash" | "bounce" | null;
  sfx?: string[];
  props?: string[];
  characters?: ComicCharacter[];
  bubbles?: ComicBubble[];
  diagrams?: ComicDiagram[];
};

export type ComicQuestion = {
  id: string;
  input_type: "fraction" | "integer";
};

export type ComicPanelProps = {
  cut: ComicCut;
  answers: Record<string, ComicFractionInputValue>;
  updateAnswer: (
    id: string,
    field: keyof ComicFractionInputValue,
    value: string
  ) => void;
  resolved: Record<string, ComicFractionValue | null>;
  questions: ComicQuestion[];
  feedback?: "correct" | "wrong" | null;
  feedbackKey?: number;
  onNavigate?: (direction: "previous" | "next") => void;
};

const emptyAnswer: ComicFractionInputValue = {
  whole: "",
  num: "",
  den: "",
};

const names: Record<ComicBubble["speaker"], string> = {
  hero: "파이",
  buddy: "루트",
  narrator: "이야기",
};

const backgrounds: Record<ComicCut["background"], string> = {
  bg_dungeon_gate: "linear-gradient(135deg,#172554,#334155)",
  bg_dungeon_hall: "linear-gradient(135deg,#1e293b,#312e81)",
  bg_potion_room: "linear-gradient(135deg,#312e81,#78350f)",
  bg_shop_front: "linear-gradient(135deg,#0f766e,#f59e0b)",
  bg_shop_kitchen: "linear-gradient(135deg,#9a3412,#facc15)",
  bg_shop_storage: "linear-gradient(135deg,#334155,#713f12)",
  bg_school_classroom: "linear-gradient(135deg,#1d4ed8,#0f766e)",
  bg_school_cafeteria: "linear-gradient(135deg,#be123c,#ea580c)",
  bg_school_playground: "linear-gradient(135deg,#15803d,#0ea5e9)",
};

const inputClass =
  "w-16 rounded-lg border-2 border-amber-400 " +
  "bg-white p-2 text-center text-lg font-bold " +
  "text-slate-900 disabled:bg-slate-200";

function FractionFields({
  value,
  onChange,
  disabled,
  integer,
}: {
  value: ComicFractionInputValue;
  onChange: (
    field: keyof ComicFractionInputValue,
    value: string
  ) => void;
  disabled: boolean;
  integer: boolean;
}) {
  function field(name: keyof ComicFractionInputValue, label: string) {
    return (
      <input
        aria-label={label}
        inputMode="numeric"
        value={value[name]}
        disabled={disabled}
        onChange={(event) => onChange(name, event.target.value)}
        className={inputClass}
      />
    );
  }

  return (
    <span className="mx-2 inline-flex items-center gap-2 rounded-xl bg-amber-100 p-2 align-middle text-slate-900">
      <span className="flex flex-col items-center gap-1 text-xs">
        자연수
        {field("whole", "Whole number")}
      </span>
      {!integer && (
        <span className="flex flex-col items-center gap-1">
          {field("num", "Numerator")}
          <span className="h-0.5 w-full bg-slate-900" />
          {field("den", "Denominator")}
        </span>
      )}
    </span>
  );
}

function CharacterArt({ character }: { character: ComicCharacter }) {
  const [imageFailed, setImageFailed] = useState(false);
  const imagePath =
    `/assets/chars/${character.id}_${character.expression}_stand.png`;
  const spriteSize = "clamp(6rem, 30vw, 14rem)";

  if (imageFailed) {
    return (
      <div
        className="flex items-center justify-center"
        aria-label={`${names[character.id]} 캐릭터`}
        style={{
          width: spriteSize,
          height: spriteSize,
          fontSize: "clamp(4rem, 12vw, 6rem)",
        }}
      >
        {character.id === "hero" ? "🧙" : "🏮"}
      </div>
    );
  }

  return (
    <Image
      src={imagePath}
      width={224}
      height={224}
      unoptimized
      alt={`${names[character.id]} 캐릭터`}
      className="mx-auto object-contain"
      style={{
        width: spriteSize,
        height: spriteSize,
        maxWidth: "none",
        filter: "drop-shadow(0 0.5rem 0.75rem rgba(15, 23, 42, 0.45))",
      }}
      onError={() => setImageFailed(true)}
    />
  );
}

export default function ComicPanel({
  cut,
  answers,
  updateAnswer,
  resolved,
  questions,
  feedback = null,
  feedbackKey = 0,
  onNavigate,
}: ComicPanelProps) {
  const touchStart = useRef<{
    x: number;
    y: number;
    interactive: boolean;
  } | null>(null);

  function startTouch(event: React.TouchEvent<HTMLElement>) {
    const target = event.target;
    const interactive =
      target instanceof HTMLElement &&
      !!target.closest("input, button, textarea, select, [contenteditable='true']");
    touchStart.current = {
      x: event.changedTouches[0].clientX,
      y: event.changedTouches[0].clientY,
      interactive,
    };
  }

  function finishTouch(event: React.TouchEvent<HTMLElement>) {
    const start = touchStart.current;
    touchStart.current = null;
    if (!start || start.interactive) return;

    const end = event.changedTouches[0];
    const deltaX = end.clientX - start.x;
    const deltaY = end.clientY - start.y;
    if (Math.abs(deltaX) < 55 || Math.abs(deltaX) < Math.abs(deltaY) * 1.25) {
      return;
    }

    onNavigate?.(deltaX < 0 ? "next" : "previous");
  }

  const backgroundImage =
    `url("/assets/bg/${cut.background}.png"), ${backgrounds[cut.background]}`;

  return (
    <section
      className={`comic-panel relative isolate overflow-hidden rounded-3xl border border-indigo-400/30 p-5 shadow-2xl sm:p-6 ${
        cut.effect ? `comic-effect-${cut.effect}` : ""
      } ${feedback === "wrong" ? "comic-panel-wrong" : ""}`}
      style={{ backgroundImage }}
      onTouchStart={startTouch}
      onTouchEnd={finishTouch}
    >
      <div aria-hidden="true" className="comic-background-overlay" />
      <div className="comic-content relative z-10">
        <div className="comic-sfx-stage" aria-label="효과음">
          {cut.sfx?.map((sound, index) => (
            <span className={`comic-sfx comic-sfx-${index % 2}`} key={`${sound}-${index}`}>
              {sound}
            </span>
          ))}
        </div>

        {!!cut.props?.length && (
          <div className="mb-3 flex justify-center gap-6 text-5xl">
            {cut.props.map((prop, index) => (
              <span className="comic-floating-prop" key={`${prop}-${index}`}>
                {prop}
              </span>
            ))}
          </div>
        )}

        <div className="grid min-h-52 grid-cols-3 items-end gap-3 sm:min-h-64">
          {(["left", "center", "right"] as const).map((position) => {
            const character = cut.characters?.find(
              (item) => item.position === position
            );

            return (
              <div className="text-center" key={position}>
                {character && (
                  <div className="flex flex-col items-center">
                    <CharacterArt
                      character={character}
                      key={`${character.id}-${character.expression}`}
                    />
                    <p className="comic-character-name mt-1 font-bold text-amber-100">
                      {names[character.id]}
                    </p>
                  </div>
                )}
              </div>
            );
          })}
        </div>

        <div className="mt-6 space-y-3">
          {(cut.bubbles ?? []).map((bubble, bubbleIndex) => {
            const containsAnswer = /\{\{q\d+\}\}/.test(bubble.text);
            const bubbleStyle =
              bubble.style === "thought" && containsAnswer
                ? "normal"
                : bubble.style ?? "normal";
            const bubbleClass =
              bubble.speaker === "narrator" &&
              bubbleStyle === "normal"
                ? "comic-bubble-narrator"
                : `comic-bubble-${bubbleStyle}`;

            return (
              <div
                key={`${bubble.speaker}-${bubbleIndex}`}
                className={`comic-bubble ${bubbleClass} ${
                  bubble.speaker === "narrator"
                    ? "comic-bubble-narrator-text"
                    : ""
                }`}
                style={{ animationDelay: `${Math.min(bubbleIndex * 130, 260)}ms` }}
              >
                {bubble.speaker !== "narrator" && (
                  <p className="mb-2 font-bold text-indigo-700">
                    {names[bubble.speaker]}
                  </p>
                )}
                <p className="text-lg leading-relaxed">
                  {bubble.text.split(/(\{\{q\d+\}\})/g).map((part, index) => {
                    const match = part.match(/^\{\{(q\d+)\}\}$/);
                    if (!match) return <span key={index}>{part}</span>;

                    const id = match[1];
                    const locked = Object.prototype.hasOwnProperty.call(
                      resolved,
                      id
                    );
                    const saved = resolved[id];
                    const value = saved
                      ? {
                          whole: saved.whole ? String(saved.whole) : "",
                          num: saved.num ? String(saved.num) : "",
                          den: saved.num ? String(saved.den) : "",
                        }
                      : answers[id] ?? emptyAnswer;

                    return (
                      <FractionFields
                        key={index}
                        value={value}
                        disabled={locked}
                        integer={
                          questions.find((question) => question.id === id)
                            ?.input_type === "integer"
                        }
                        onChange={(field, nextValue) =>
                          updateAnswer(id, field, nextValue)
                        }
                      />
                    );
                  })}
                </p>
              </div>
            );
          })}
        </div>

        {!!cut.diagrams?.length && (
          <div className="mt-5 space-y-3">
            {cut.diagrams.map((diagram, index) => {
              const den = diagram.den ?? 0;
              if (den < 1 || den > 24) return null;

              return (
                <div
                  className="rounded-xl bg-white p-3 text-slate-900"
                  key={`diagram-${index}`}
                >
                  {diagram.label && (
                    <p className="mb-2 text-sm">{diagram.label}</p>
                  )}
                  <div className="flex overflow-hidden rounded border border-slate-400">
                    {Array.from({ length: den }, (_, partIndex) => (
                      <span
                        className={
                          "h-8 flex-1 border-r border-slate-400 last:border-0 " +
                          (partIndex < (diagram.shaded ?? 0)
                            ? "bg-amber-400"
                            : "bg-white")
                        }
                        key={partIndex}
                      />
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {cut.effect && (
        <div
          aria-hidden="true"
          className={`comic-effect-overlay comic-overlay-${cut.effect}`}
        />
      )}

      {feedback && (
        <div
          aria-hidden="true"
          className={`comic-feedback comic-feedback-${feedback}`}
          key={feedbackKey}
        >
          {feedback === "correct" ? (
            <>
              <span className="comic-feedback-stars">✨ ⭐ ✨</span>
              <span className="comic-correct-stamp">정답!</span>
              <span className="comic-confetti">✦　✧　✦　✧　✦</span>
            </>
          ) : (
            <span className="comic-wrong-burst">💥</span>
          )}
        </div>
      )}

      <style jsx>{`
        .comic-panel {
          background-position: center, center;
          background-size: cover, cover;
          animation: comic-enter 440ms ease-out both;
          touch-action: pan-y;
        }

        .comic-background-overlay {
          position: absolute;
          z-index: 0;
          pointer-events: none;
          inset: 0;
          background: linear-gradient(
            180deg,
            rgba(15, 23, 42, 0.06) 0%,
            rgba(15, 23, 42, 0.04) 42%,
            rgba(15, 23, 42, 0.3) 100%
          );
        }

        .comic-character-name {
          text-shadow: 0 2px 6px rgba(15, 23, 42, 0.95);
        }

        .comic-effect-shake,
        .comic-panel-wrong {
          animation:
            comic-enter 440ms ease-out both,
            comic-panel-rattle 680ms ease-out both;
        }

        .comic-content {
          animation: comic-content-enter 440ms ease-out both;
        }

        .comic-sfx-stage {
          display: flex;
          min-height: 3.25rem;
          justify-content: flex-end;
          gap: 1.25rem;
          padding: 0 0.4rem;
        }

        .comic-sfx {
          align-self: flex-start;
          color: #fef08a;
          font-size: clamp(1.6rem, 6vw, 2.8rem);
          font-weight: 1000;
          line-height: 1;
          -webkit-text-stroke: 1.5px #7f1d1d;
          paint-order: stroke fill;
          text-shadow: 3px 4px 0 #7f1d1d, 5px 6px 0 #111827;
          transform: rotate(-9deg);
        }

        .comic-sfx-1 {
          color: #fff;
          transform: rotate(8deg) translateY(0.35rem);
        }

        .comic-floating-prop {
          display: inline-block;
          animation: comic-float 2.2s ease-in-out infinite;
        }

        .comic-floating-prop:nth-child(even) {
          animation-delay: -1.1s;
        }

        .comic-bubble {
          animation: comic-bubble-enter 380ms cubic-bezier(0.2, 0.8, 0.2, 1)
            both;
          border: 2px solid rgba(255, 255, 255, 0.45);
          padding: 1rem;
        }

        .comic-bubble-normal {
          border-radius: 1rem;
          background: #fff;
          color: #0f172a;
        }

        .comic-bubble-shout {
          border: 3px solid #fbbf24;
          border-radius: 2rem 0.65rem 2rem 0.65rem;
          background: #fff7ed;
          box-shadow: 0 5px 0 rgba(124, 45, 18, 0.35);
          color: #7c2d12;
        }

        .comic-bubble-thought {
          border: 2px dashed #c4b5fd;
          border-radius: 2rem;
          background: #f5f3ff;
          color: #312e81;
        }

        .comic-bubble-narrator {
          border-radius: 0.75rem;
          background: rgba(15, 23, 42, 0.8);
          color: white;
          text-align: center;
        }

        .comic-bubble-narrator-text {
          text-align: center;
        }

        .comic-effect-overlay {
          position: absolute;
          z-index: 20;
          pointer-events: none;
          inset: 0;
        }

        .comic-overlay-shake {
          animation: comic-shake 680ms ease-out both;
          background: radial-gradient(
            ellipse at center,
            transparent 45%,
            rgba(255, 255, 255, 0.55) 100%
          );
        }

        .comic-overlay-boom {
          animation: comic-boom 720ms ease-out both;
          background: radial-gradient(
            circle,
            rgba(251, 191, 36, 0.82) 0 10%,
            rgba(239, 68, 68, 0.5) 11% 22%,
            transparent 62%
          );
        }

        .comic-overlay-sparkle {
          animation: comic-sparkle 840ms ease-out both;
          background: radial-gradient(
              circle at 20% 30%,
              rgba(255, 255, 255, 0.95),
              transparent 12%
            ),
            radial-gradient(
              circle at 78% 24%,
              rgba(253, 224, 71, 0.9),
              transparent 15%
            ),
            radial-gradient(
              circle at 64% 76%,
              rgba(255, 255, 255, 0.85),
              transparent 14%
            );
        }

        .comic-overlay-flash {
          animation: comic-flash 540ms ease-out both;
          background: white;
        }

        .comic-overlay-bounce {
          animation: comic-bounce 720ms ease-out both;
          background: radial-gradient(
            ellipse at 50% 100%,
            rgba(251, 191, 36, 0.65),
            transparent 60%
          );
        }

        .comic-feedback {
          position: absolute;
          z-index: 30;
          inset: 0;
          display: flex;
          align-items: center;
          justify-content: center;
          flex-direction: column;
          overflow: hidden;
          pointer-events: none;
        }

        .comic-feedback-correct {
          animation: comic-correct-flash 850ms ease-out both;
          background: radial-gradient(
            circle,
            rgba(250, 204, 21, 0.16),
            rgba(255, 255, 255, 0.6)
          );
        }

        .comic-feedback-stars {
          color: #fef08a;
          font-size: clamp(2.5rem, 10vw, 5rem);
          text-shadow: 0 3px 8px #713f12;
          animation: comic-star-pop 800ms ease-out both;
        }

        .comic-correct-stamp {
          border: 5px solid #dc2626;
          border-radius: 0.5rem;
          background: rgba(255, 255, 255, 0.94);
          color: #b91c1c;
          font-size: clamp(2rem, 8vw, 3.5rem);
          font-weight: 1000;
          padding: 0.2rem 1rem;
          text-shadow: 1px 2px 0 #fecaca;
          transform: rotate(-9deg);
          animation: comic-stamp 800ms cubic-bezier(0.2, 1.5, 0.5, 1) both;
        }

        .comic-confetti {
          position: absolute;
          top: 0.5rem;
          color: #facc15;
          font-size: clamp(1.4rem, 6vw, 2.6rem);
          letter-spacing: 0.4rem;
          animation: comic-confetti 850ms ease-out both;
        }

        .comic-feedback-wrong {
          animation: comic-wrong-flash 700ms ease-out both;
          background: radial-gradient(
            circle,
            rgba(248, 113, 113, 0.22),
            rgba(127, 29, 29, 0.5)
          );
        }

        .comic-wrong-burst {
          font-size: clamp(5rem, 20vw, 9rem);
          filter: drop-shadow(0 5px 0 #7f1d1d);
          animation: comic-shake 680ms ease-out both;
        }

        @keyframes comic-enter {
          from {
            opacity: 0.65;
            transform: translateX(1rem) scale(0.98);
          }
          to {
            opacity: 1;
            transform: translateX(0) scale(1);
          }
        }

        @keyframes comic-content-enter {
          from {
            opacity: 0;
            transform: translateY(0.65rem);
          }
          to {
            opacity: 1;
            transform: translateY(0);
          }
        }

        @keyframes comic-bubble-enter {
          from {
            opacity: 0;
            transform: translateY(0.6rem) scale(0.97);
          }
          to {
            opacity: 1;
            transform: translateY(0) scale(1);
          }
        }

        @keyframes comic-float {
          0%,
          100% {
            transform: translateY(0);
          }
          50% {
            transform: translateY(-0.45rem);
          }
        }

        @keyframes comic-shake {
          0%,
          100% {
            transform: translateX(0);
          }
          20%,
          60% {
            transform: translateX(-0.55rem);
          }
          40%,
          80% {
            transform: translateX(0.55rem);
          }
        }

        @keyframes comic-panel-rattle {
          0%,
          100% {
            translate: 0;
          }
          20%,
          60% {
            translate: -0.5rem 0;
          }
          40%,
          80% {
            translate: 0.5rem 0;
          }
        }

        @keyframes comic-boom {
          0% {
            opacity: 0;
            transform: scale(0.2);
          }
          40% {
            opacity: 1;
            transform: scale(1.1);
          }
          100% {
            opacity: 0;
            transform: scale(1.4);
          }
        }

        @keyframes comic-sparkle {
          0%,
          100% {
            opacity: 0;
          }
          35%,
          70% {
            opacity: 1;
          }
        }

        @keyframes comic-flash {
          0%,
          100% {
            opacity: 0;
          }
          12%,
          36% {
            opacity: 0.8;
          }
        }

        @keyframes comic-bounce {
          0%,
          100% {
            opacity: 0;
            transform: translateY(0.8rem);
          }
          35%,
          70% {
            opacity: 1;
            transform: translateY(0);
          }
        }

        @keyframes comic-correct-flash {
          0% {
            opacity: 0;
          }
          20% {
            opacity: 1;
          }
          100% {
            opacity: 0;
          }
        }

        @keyframes comic-star-pop {
          0% {
            opacity: 0;
            transform: scale(0.2) rotate(-30deg);
          }
          45% {
            opacity: 1;
            transform: scale(1.15) rotate(8deg);
          }
          100% {
            opacity: 0;
            transform: scale(1) rotate(0);
          }
        }

        @keyframes comic-stamp {
          0% {
            opacity: 0;
            transform: scale(2) rotate(-20deg);
          }
          35% {
            opacity: 1;
            transform: scale(0.95) rotate(-9deg);
          }
          100% {
            opacity: 0;
            transform: scale(1) rotate(-9deg);
          }
        }

        @keyframes comic-confetti {
          0% {
            opacity: 0;
            transform: translateY(-2rem) rotate(-10deg);
          }
          35% {
            opacity: 1;
          }
          100% {
            opacity: 0;
            transform: translateY(16rem) rotate(18deg);
          }
        }

        @keyframes comic-wrong-flash {
          0%,
          100% {
            opacity: 0;
          }
          25%,
          70% {
            opacity: 1;
          }
        }

        @media (prefers-reduced-motion: reduce) {
          .comic-panel,
          .comic-content,
          .comic-bubble,
          .comic-floating-prop,
          .comic-effect-overlay,
          .comic-feedback,
          .comic-feedback *,
          .comic-wrong-burst {
            animation-duration: 0.01ms !important;
            animation-iteration-count: 1 !important;
          }
        }
      `}</style>
    </section>
  );
}

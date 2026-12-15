"use client";

import { useRef, useState, type ReactNode } from "react";
import Image from "next/image";
import FractionBars from "./FractionBars";
import { MathText } from "./MathText";
import { propIcon } from "./propIcons";
import { WhyBar, type WhyInput } from "./WhyBar";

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
  // Correct-answer picture shown under this cut (last cut of the correct scene).
  why?: WhyInput | null;
  whyDelay?: number;
  // Extra control after an open blank (the voice button).
  blankAddon?: (questionId: string, inputType: ComicQuestion["input_type"]) => ReactNode;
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

// Horizontal centre (%) of each character column in the 3-column grid.
const columnX: Record<ComicCharacter["position"], number> = {
  left: 100 / 6,
  center: 50,
  right: (100 * 5) / 6,
};

type Column = ComicCharacter["position"];
const COLUMNS: Column[] = ["left", "center", "right"];

// Emoji that are effects, not objects. Particles and sound words already show these, so
// they are not drawn as props ("✨" next to a door, "💨" lying on the floor).
const effectEmoji = new Set(["✨", "💫", "💨", "💦", "💤", "🌀", "🎵", "🎶", "♨", "💥"]);
const isObject = (prop: string) => !effectEmoji.has(prop.replace(/️/g, ""));

// Body reactions: always a character's, never a thing's ("모두 멍하니", "움찔").
const reactionWords = ["어라", "움찔", "멈칫", "흠칫", "뜨끔", "덜덜", "부들부들", "멍", "헉"];
const isReaction = (word: string) => reactionWords.some((item) => word.startsWith(item));

// Where a character's name is used as a name in narration: followed by a particle, so
// "파이가 미끄러졌다" counts and "생선 파이 냄새" does not. -1 if not found.
function nameAt(text: string, character: ComicCharacter) {
  const match = new RegExp(`${names[character.id]}(?=[가는를의와도랑야,!?]|에게|한테|$)`).exec(text);
  return match ? match.index : -1;
}

type Sound = { word: string; index: number; column: Column };

// Where things go on the stage.
// - Actor: the character the narration names first ("파이가 미끄러졌다"), else the first
//   speaker on screen, else the first character.
// - Thing spot: the free column nearest the actor. Props stand there.
// - A sound needs a reason to be drawn: the cut has an effect, the narration makes it
//   ("솥이 '꺼억' 하고"), or the panel has no text. Sounds on calm talk and hints are
//   dropped, and so are sounds only a speech bubble says (the bubble already shows them).
// - Each sound goes to its source, in this order:
//   1. the on-screen speaker who says it as an interjection ("콜록! 나 눈사람 됐어!")
//   2. the character the narration names right before it ("파이는 슬라임에 퐁당")
//   3. a body reaction (움찔, 덜덜): the actor
//   4. the narration says it about something else ("문이 스르륵"): the thing spot
//   5. unknown: the props if the cut is silent, a boom/sparkle, has a body reaction too
//      ("딸랑" next to "덜덜"), or narration about a thing only ("리본이 선반을 감았다") that
//      is not a bounce (bounce = characters hopping); else the actor.
function sceneLayout(cut: ComicCut) {
  const characters = cut.characters ?? [];
  const bubbles = cut.bubbles ?? [];
  const narration = bubbles
    .filter((item) => item.speaker === "narrator")
    .map((item) => item.text)
    .join(" ");
  const named = characters
    .map((character) => ({ character, at: nameAt(narration, character) }))
    .filter((item) => item.at >= 0)
    .sort((a, b) => a.at - b.at);
  let actor: ComicCharacter | undefined = named[0]?.character;
  if (!actor) {
    for (const bubble of bubbles) {
      actor = characters.find((character) => character.id === bubble.speaker);
      if (actor) break;
    }
  }
  actor ??= characters[0];

  const taken = new Set(characters.map((character) => character.position));
  const from = actor ? COLUMNS.indexOf(actor.position) : 1;
  const free = COLUMNS.filter((column) => !taken.has(column)).sort(
    (a, b) =>
      Math.abs(COLUMNS.indexOf(a) - from) - Math.abs(COLUMNS.indexOf(b) - from) ||
      COLUMNS.indexOf(b) - COLUMNS.indexOf(a)
  );
  const props = (cut.props ?? []).filter(isObject);
  const thingColumn: Column | null = free[0] ?? null;
  const propsColumn: Column | null = props.length ? thingColumn : null;
  const actorColumn: Column = actor?.position ?? "center";
  const silent = bubbles.length === 0;
  const thingStory = !!narration && named.length === 0;
  // With a body reaction in the cut ("덜덜"), the other sounds come from something else ("딸랑").
  const hasReaction = (cut.sfx ?? []).some(isReaction);

  const columnOf = (word: string): Column => {
    // Said as an interjection ("콜록! …", "…에취!"), not about something ("상자도 반짝이네").
    const spoken = bubbles.find(
      (bubble) =>
        bubble.speaker !== "narrator" &&
        (bubble.text.trim().startsWith(word) || new RegExp(`${word}[!~…]`).test(bubble.text))
    );
    const speaker = characters.find((character) => character.id === spoken?.speaker);
    if (speaker) return speaker.position;
    const at = narration.indexOf(word);
    const before = at >= 0 ? narration.slice(Math.max(0, at - 10), at) : "";
    const subject = characters.find((character) => nameAt(before, character) >= 0);
    if (subject) return subject.position;
    if (isReaction(word)) return actorColumn;
    if (at >= 0) return thingColumn ?? actorColumn;
    const thingCut =
      silent ||
      hasReaction ||
      cut.effect === "boom" ||
      cut.effect === "sparkle" ||
      (thingStory && cut.effect !== "bounce");
    return (thingCut && propsColumn) || actorColumn;
  };

  const sounds: Sound[] = (cut.sfx ?? [])
    .filter((word) => !!cut.effect || silent || narration.includes(word))
    .map((word, index) => ({ word, index, column: columnOf(word) }));
  // Boom and sparkle go off where the first sound is (or on the props, or the actor).
  const effectColumn: Column = sounds[0]?.column ?? propsColumn ?? actorColumn;
  return { actor, props, propsColumn, sounds, effectColumn };
}

// Sparkles around the effect's column (dx in % of the stage width, y in % of its height).
const sparkleSpots = [
  { dx: -11, y: 20 },
  { dx: 10, y: 8 },
  { dx: 13, y: 48 },
  { dx: -13, y: 60 },
  { dx: 2, y: 78 },
];

const inputClass =
  "w-12 rounded-lg border-2 border-amber-400 sm:w-16 " +
  "bg-white p-1.5 text-center text-base font-bold sm:p-2 sm:text-lg " +
  "text-slate-900 disabled:bg-slate-200";

function FractionFields({
  value,
  onChange,
  disabled,
  integer,
  addon,
}: {
  value: ComicFractionInputValue;
  onChange: (
    field: keyof ComicFractionInputValue,
    value: string
  ) => void;
  disabled: boolean;
  integer: boolean;
  addon?: ReactNode;
}) {
  function field(name: keyof ComicFractionInputValue, label: string) {
    return (
      <input
        aria-label={label}
        inputMode="numeric"
        autoComplete="off"
        maxLength={6} // the server takes at most 6 characters a box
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
        {integer ? "답" : "자연수"}
        {field("whole", integer ? "Answer" : "Whole number")}
      </span>
      {!integer && (
        <span className="flex flex-col items-center gap-1">
          {field("num", "Numerator")}
          <span className="h-0.5 w-full bg-slate-900" />
          {field("den", "Denominator")}
        </span>
      )}
      {addon}
    </span>
  );
}

function CharacterArt({ character }: { character: ComicCharacter }) {
  const [imageFailed, setImageFailed] = useState(false);
  const imagePath =
    `/assets/chars/${character.id}_${character.expression}_stand.png`;

  // A square sprite box, at most 14rem. It shrinks when sound effects above it need room,
  // so the panel never grows; on a busy cut the characters just get smaller.
  return (
    <div className="relative aspect-square min-h-0 w-full shrink" style={{ maxHeight: "14rem" }}>
      {imageFailed ? (
        <div
          className="absolute inset-0 flex items-end justify-center text-6xl"
          aria-label={`${names[character.id]} 캐릭터`}
        >
          {character.id === "hero" ? "🧙" : "🏮"}
        </div>
      ) : (
        <Image
          src={imagePath}
          fill
          sizes="224px"
          unoptimized
          alt={`${names[character.id]} 캐릭터`}
          style={{
            objectFit: "contain",
            objectPosition: "bottom",
            filter: "drop-shadow(0 0.5rem 0.75rem rgba(15, 23, 42, 0.45))",
          }}
          onError={() => setImageFailed(true)}
        />
      )}
    </div>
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
  why = null,
  whyDelay = 0,
  blankAddon,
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

  // A tap on the picture turns the page: the left third goes back, the rest goes on.
  // Taps on the answer boxes, the microphone, and other controls are left alone.
  function tapPanel(event: React.MouseEvent<HTMLElement>) {
    if (!onNavigate) return;
    const target = event.target;
    if (
      target instanceof HTMLElement &&
      target.closest("input, button, textarea, select, label, a, [contenteditable='true']")
    ) {
      return;
    }
    const box = event.currentTarget.getBoundingClientRect();
    onNavigate(event.clientX - box.left < box.width / 3 ? "previous" : "next");
  }

  const backgroundImage =
    `url("/assets/bg/${cut.background}.png"), ${backgrounds[cut.background]}`;
  const layout = sceneLayout(cut);
  const effectX = columnX[layout.effectColumn];
  // With the "why" picture, the first sound effect goes where the two pieces meet.
  const sceneSounds = why ? layout.sounds.slice(1) : layout.sounds;
  const captions = (cut.bubbles ?? []).filter((bubble) => bubble.speaker === "narrator");
  const speech = (cut.bubbles ?? []).filter((bubble) => bubble.speaker !== "narrator");

  // A prop is a Fluent Emoji 3D icon with a white die-cut outline; emoji text if not bundled.
  const propSticker = (prop: string, index: number) => {
    const icon = propIcon(prop);
    return (
      <span className="comic-floating-prop" key={`${prop}-${index}`}>
        {icon ? (
          <span
            className="comic-prop-icon"
            role="img"
            aria-label={prop}
            style={{ backgroundImage: `url("${icon}")` }}
          />
        ) : (
          <span className="comic-prop-sticker">{prop}</span>
        )}
      </span>
    );
  };

  return (
    <section
      className={`comic-panel relative isolate flex h-full flex-col overflow-hidden break-keep rounded-3xl border border-indigo-400/30 p-3 shadow-2xl sm:p-5 ${
        cut.effect ? `comic-effect-${cut.effect}` : ""
      } ${feedback === "wrong" ? "comic-panel-wrong" : ""} ${onNavigate ? "cursor-pointer select-none" : ""}`}
      style={{ backgroundImage }}
      onTouchStart={startTouch}
      onTouchEnd={finishTouch}
      onClick={tapPanel}
    >
      <div aria-hidden="true" className="comic-background-overlay" />
      <div className="comic-content relative z-10 flex min-h-0 flex-1 flex-col">
        {captions.map((bubble, index) => (
          <p className="comic-caption" key={`caption-${index}`}>
            <MathText text={bubble.text} />
          </p>
        ))}

        {/* Stage: three columns. Each stacks from the floor up (character or props, then the
            sound effects right above them), so icons, sounds and faces cannot overlap. */}
        <div className="relative mt-1 grid min-h-20 flex-1 grid-cols-3 grid-rows-1 gap-2 sm:gap-3">
          {/* Particles (Kenney Particle Pack) sit behind the columns, so sounds, faces and
              props stay readable on top of them. */}
          {cut.effect === "sparkle" &&
            sparkleSpots.map((spot, index) => (
              <span
                aria-hidden="true"
                className={`comic-twinkle ${index % 2 ? "comic-fx-twinkle" : "comic-fx-star"}`}
                key={index}
                style={{
                  left: `${effectX + spot.dx}%`,
                  top: `${spot.y}%`,
                  animationDelay: `${index * 120}ms`,
                }}
              />
            ))}

          {COLUMNS.map((position, column) => {
            const character = cut.characters?.find(
              (item) => item.position === position
            );
            const motion =
              cut.effect === "bounce"
                ? "comic-hop"
                : cut.effect === "shake" && character === layout.actor
                  ? "comic-wobble"
                  : "";
            const hasProps = layout.propsColumn === position;
            const sounds = sceneSounds.filter((sound) => sound.column === position);
            const boom = cut.effect === "boom" && layout.effectColumn === position;

            return (
              <div
                className="relative z-[1] flex min-h-0 min-w-0 flex-col items-center text-center"
                key={position}
              >
                <div className="comic-air" aria-label={sounds.length ? "효과음" : undefined}>
                  {/* The explosion goes off right under the sound, behind it and the props. */}
                  {boom && (
                    <span aria-hidden="true" className="comic-boom">
                      <span className="comic-boom-smoke" />
                      <span className="comic-boom-ring" />
                      <span className="comic-boom-core" />
                    </span>
                  )}
                  {[...sounds]
                    .reverse()
                    .map(({ word: sound, index }) => {
                      const letters = Array.from(sound);
                      const start = (cut.effect === "flash" ? 380 : 220) + index * 260;
                      const tilt = index % 2 ? 8 : -9;
                      const size = letters.length <= 2 ? "s" : letters.length === 3 ? "m" : "l";
                      return (
                        <span
                          className={`comic-sfx comic-sfx-${index % 2} comic-sfx-${size}`}
                          key={`${sound}-${index}`}
                        >
                          {letters.map((letter, letterIndex) => (
                            <span
                              className="comic-sfx-letter"
                              key={letterIndex}
                              style={
                                {
                                  "--tilt": `${tilt + (letterIndex % 2 ? 7 : -5)}deg`,
                                  "--dy": letterIndex % 2 ? "0.12em" : "-0.08em",
                                  animationDelay: `${start + letterIndex * 70}ms`,
                                } as React.CSSProperties
                              }
                            >
                              {letter}
                            </span>
                          ))}
                        </span>
                      );
                    })}
                </div>

                {hasProps && <div className="comic-props">{layout.props.map(propSticker)}</div>}

                {character ? (
                  <div
                    className={`comic-actor ${motion}`}
                    style={{ animationDelay: `${column * 110}ms` }}
                  >
                    <CharacterArt
                      character={character}
                      key={`${character.id}-${character.expression}`}
                    />
                    <p className="comic-character-name mt-1 font-bold text-amber-100">
                      {names[character.id]}
                    </p>
                  </div>
                ) : hasProps ? (
                  <div className="comic-floor" />
                ) : (
                  // A sound made by something not drawn (a cauldron, a door in the
                  // background) floats at about head height, not on the floor.
                  (sounds.length > 0 || boom) && <div className="comic-floor-raised" />
                )}
              </div>
            );
          })}

          {/* Rare: three characters leave no free column, so props float along the top. */}
          {!layout.propsColumn && layout.props.length > 0 && (
            <div className="comic-props pointer-events-none absolute inset-x-0 top-0 z-[6]">
              {layout.props.map(propSticker)}
            </div>
          )}
        </div>

        {/* Bottom: bubbles, diagrams, the "why" picture. Text comes first: the stage above gives up
            room down to its minimum, and the bottom scrolls inside only as a last resort. */}
        <div className="comic-bottom">
        <div className="comic-speech">
          {speech.map((bubble, bubbleIndex) => {
            const containsAnswer = /\{\{q\d+\}\}/.test(bubble.text);
            const bubbleStyle =
              bubble.style === "thought" && containsAnswer
                ? "normal"
                : bubble.style ?? "normal";
            // The tail points at the speaker's column; no tail when the speaker is off screen.
            const side =
              cut.characters?.find((character) => character.id === bubble.speaker)
                ?.position ?? "none";

            return (
              <div
                key={`${bubble.speaker}-${bubbleIndex}`}
                className={`comic-bubble comic-bubble-${bubbleStyle} comic-side-${side}`}
                style={{ animationDelay: `${Math.min(bubbleIndex * 130, 260)}ms` }}
              >
                <p className="comic-bubble-name mb-0.5 text-xs font-bold text-indigo-700 sm:text-sm">
                  {names[bubble.speaker]}
                </p>
                <p className="text-base leading-snug sm:text-lg sm:leading-relaxed">
                  {bubble.text.split(/(\{\{q\d+\}\})/g).map((part, index) => {
                    const match = part.match(/^\{\{(q\d+)\}\}$/);
                    if (!match) {
                      return (
                        <span key={index}>
                          <MathText text={part} />
                        </span>
                      );
                    }

                    const id = match[1];
                    const locked = Object.prototype.hasOwnProperty.call(
                      resolved,
                      id
                    );
                    const saved = resolved[id];
                    const inputType =
                      questions.find((question) => question.id === id)?.input_type ?? "fraction";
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
                        integer={inputType === "integer"}
                        addon={locked ? null : blankAddon?.(id, inputType)}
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
          <div className="mt-3">
            <FractionBars bars={cut.diagrams} />
          </div>
        )}

        {why && (
          <div className="comic-why">
            <WhyBar {...why} sfx={layout.sounds[0]?.word} delay={whyDelay} />
          </div>
        )}
        </div>
      </div>

      {/* Whole-panel light only for shake (edge flash) and flash. Boom and sparkle are drawn
          where they happen; bounce is the characters hopping. */}
      {(cut.effect === "shake" || cut.effect === "flash") && (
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
              <span className="comic-feedback-stars">
                <span className="comic-fx-star" />
                <span className="comic-fx-twinkle" />
                <span className="comic-fx-star" />
              </span>
              <span className="comic-correct-stamp">정답!</span>
            </>
          ) : null}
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
        .comic-effect-boom,
        .comic-panel-wrong {
          animation:
            comic-enter 440ms ease-out both,
            comic-panel-rattle 680ms ease-out both;
        }

        .comic-content {
          animation: comic-content-enter 440ms ease-out both;
        }

        .comic-air {
          position: relative;
          display: flex;
          min-height: 0;
          flex: 1 0 auto;
          flex-direction: column;
          align-items: center;
          justify-content: flex-end;
          gap: 0.15rem;
          padding-bottom: 0.2rem;
        }

        .comic-props {
          display: flex;
          max-width: 100%;
          flex-shrink: 0;
          flex-wrap: wrap;
          justify-content: center;
          gap: 0.4rem;
          font-size: clamp(1.5rem, 6vw, 2.6rem);
        }

        .comic-floor {
          height: 1.75rem;
          flex-shrink: 0;
        }

        .comic-floor-raised {
          flex: 0 0 35%;
        }

        .comic-actor {
          display: flex;
          width: 100%;
          min-height: 0;
          flex: 0 1 auto;
          flex-direction: column;
          align-items: center;
        }

        .comic-sfx {
          position: relative;
          display: flex;
          gap: 0.02em;
          color: #fef08a;
          font-weight: 1000;
          line-height: 1.05;
          white-space: nowrap;
          -webkit-text-stroke: 2px #7f1d1d;
          paint-order: stroke fill;
          text-shadow: 3px 4px 0 #7f1d1d, 5px 7px 0 #111827;
          transform: translateX(var(--shift, 0));
        }

        .comic-sfx-0 {
          --shift: 12%;
        }

        .comic-sfx-1 {
          --shift: -14%;
          color: #fff;
        }

        .comic-sfx-s {
          font-size: clamp(1.9rem, 7vw, 3.4rem);
        }

        .comic-sfx-m {
          font-size: clamp(1.6rem, 5.8vw, 3rem);
        }

        .comic-sfx-l {
          font-size: clamp(1.25rem, 4.6vw, 2.5rem);
        }

        .comic-sfx-letter {
          display: inline-block;
          animation: comic-sfx-pop 420ms cubic-bezier(0.2, 1.5, 0.45, 1) both;
        }

        .comic-hop {
          animation: comic-hop 900ms ease-out both;
        }

        .comic-wobble {
          transform-origin: 50% 100%;
          animation: comic-wobble 700ms ease-out both;
        }

        /* Particle images (Kenney Particle Pack, CC0), tinted in public/assets/fx. */
        .comic-fx-star,
        .comic-fx-twinkle,
        .comic-boom-smoke,
        .comic-boom-ring,
        .comic-boom-core {
          display: inline-block;
          background: center / contain no-repeat;
          pointer-events: none;
        }

        .comic-fx-star {
          background-image: url("/assets/fx/star.png");
        }

        .comic-fx-twinkle {
          background-image: url("/assets/fx/twinkle.png");
        }

        .comic-fx-star,
        .comic-fx-twinkle {
          filter: drop-shadow(0 0 1px rgba(120, 53, 15, 0.9))
            drop-shadow(0 0 4px rgba(120, 53, 15, 0.45));
        }

        .comic-boom {
          position: absolute;
          z-index: -1;
          bottom: 0;
          left: 50%;
          width: clamp(7rem, 24vw, 12rem);
          aspect-ratio: 1;
          translate: -50% 35%;
          pointer-events: none;
        }

        .comic-boom-smoke,
        .comic-boom-ring,
        .comic-boom-core {
          position: absolute;
          inset: 0;
        }

        .comic-boom-smoke {
          background-image: url("/assets/fx/smoke.png");
          animation: comic-boom-smoke 1500ms ease-out both;
        }

        .comic-boom-ring {
          background-image: url("/assets/fx/ring.png");
          animation: comic-boom-ring 750ms ease-out 60ms both;
        }

        .comic-boom-core {
          background-image: url("/assets/fx/burst.png");
          animation: comic-boom-core 950ms ease-out both;
        }

        .comic-twinkle {
          position: absolute;
          z-index: 0;
          width: clamp(2.2rem, 7vw, 3.6rem);
          aspect-ratio: 1;
          animation: comic-twinkle 1100ms ease-in-out both;
        }

        /* These elements come from propSticker(), outside the returned tree, so they need
           :global() under the scoped .comic-props. */
        .comic-props :global(.comic-floating-prop) {
          display: inline-block;
          animation: comic-float 2.2s ease-in-out infinite;
        }

        .comic-props :global(.comic-floating-prop:nth-child(even)) {
          animation-delay: -1.1s;
        }

        .comic-bottom {
          flex: 0 1 auto;
          min-height: 0;
          overflow-y: auto;
          padding-top: 0.75rem;
          scrollbar-width: thin;
        }

        .comic-caption {
          flex-shrink: 0;
          width: fit-content;
          max-width: 92%;
          margin-bottom: 0.5rem;
          padding: 0.55rem 0.95rem;
          border: 3px solid #0f172a;
          border-radius: 0.4rem;
          background: #fffbeb;
          box-shadow: 4px 4px 0 rgba(15, 23, 42, 0.6);
          color: #0f172a;
          /* Read first: larger than the speech bubbles (1rem / 1.125rem). */
          font-size: 1.1rem;
          font-weight: 800;
          line-height: 1.4;
          animation: comic-bubble-enter 380ms cubic-bezier(0.2, 0.8, 0.2, 1)
            both;
        }

        @media (min-width: 640px) {
          .comic-caption {
            padding: 0.7rem 1.2rem;
            font-size: 1.35rem;
          }
        }

        @media (min-width: 1024px) {
          .comic-caption {
            font-size: 1.5rem;
          }
        }

        .comic-props :global(.comic-prop-icon) {
          display: inline-block;
          width: 1.6em;
          height: 1.6em;
          background: center / contain no-repeat;
          filter: drop-shadow(0 0 1px #fff) drop-shadow(0 0 1px #fff)
            drop-shadow(0 0 1.5px #fff) drop-shadow(0 6px 6px rgba(15, 23, 42, 0.5));
        }

        .comic-props :global(.comic-prop-sticker) {
          display: inline-flex;
          width: 1.6em;
          height: 1.6em;
          align-items: center;
          justify-content: center;
          border-radius: 9999px;
          background: rgba(255, 255, 255, 0.93);
          box-shadow:
            0 0 0 3px #fbbf24,
            0 6px 12px rgba(15, 23, 42, 0.45);
          line-height: 1;
        }

        .comic-why {
          margin-top: 0.75rem;
        }

        .comic-speech {
          container-type: inline-size;
          display: flex;
          flex-direction: column;
          gap: 0.9rem;
        }

        .comic-bubble {
          position: relative;
          width: fit-content;
          min-width: min(100%, calc(33.4cqw + 1rem));
          max-width: 92%;
          animation: comic-bubble-enter 380ms cubic-bezier(0.2, 0.8, 0.2, 1)
            both;
          border: 2px solid #0f172a;
          padding: 0.55rem 0.85rem 0.65rem;
          box-shadow: 0 4px 0 rgba(15, 23, 42, 0.35);
          transform-origin: 50% 0;
        }

        @media (min-width: 640px) {
          .comic-bubble {
            padding: 0.75rem 1rem 0.9rem;
          }
        }

        /* Short screens (small phones, short laptops): tighter bottom so the "why" picture and
           two bubbles fit next to the characters. The tail already points at the speaker, whose
           name is under the character, so the bubble's own name line goes. */
        @media (max-height: 720px) {
          .comic-bottom {
            padding-top: 0.5rem;
          }
          .comic-why {
            margin-top: 0.5rem;
          }
          .comic-bubble {
            padding: 0.4rem 0.75rem 0.5rem;
          }
          .comic-bubble:not(.comic-side-none) .comic-bubble-name {
            display: none;
          }
        }

        .comic-bubble::before {
          content: "";
          position: absolute;
          top: -0.62rem;
          left: 16.67cqw;
          width: 1.1rem;
          height: 1.1rem;
          background: inherit;
          border-top: inherit;
          border-left: inherit;
          transform: translateX(-50%) rotate(45deg);
        }

        .comic-side-left {
          align-self: flex-start;
        }

        .comic-side-right {
          align-self: flex-end;
        }

        .comic-side-right::before {
          right: 16.67cqw;
          left: auto;
          transform: translateX(50%) rotate(45deg);
        }

        .comic-side-center {
          align-self: center;
        }

        .comic-side-center::before {
          left: 50%;
        }

        .comic-side-none {
          align-self: flex-start;
        }

        .comic-side-none::before {
          display: none;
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

        .comic-overlay-flash {
          animation: comic-flash 540ms ease-out both;
          background: white;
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
          display: flex;
          gap: 0.5rem;
          align-items: center;
          animation: comic-star-pop 800ms ease-out both;
        }

        .comic-feedback-stars > span {
          width: clamp(4.5rem, 18vw, 8rem);
          aspect-ratio: 1;
        }

        .comic-feedback-stars > span:nth-child(2) {
          width: clamp(5.5rem, 22vw, 10rem);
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

        .comic-feedback-wrong {
          animation: comic-wrong-flash 700ms ease-out both;
          background: radial-gradient(
            circle,
            rgba(248, 113, 113, 0.22),
            rgba(127, 29, 29, 0.5)
          );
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

        /* Scale only, from the top edge (where the tail is): a shrunk box stays inside its own
           layout box, so the bottom area never overflows while bubbles appear. */
        @keyframes comic-bubble-enter {
          from {
            opacity: 0;
            transform: scale(0.92);
          }
          to {
            opacity: 1;
            transform: scale(1);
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

        @keyframes comic-sfx-pop {
          0% {
            opacity: 0;
            transform: translateY(var(--dy)) rotate(var(--tilt)) scale(0.2);
          }
          55% {
            opacity: 1;
            transform: translateY(var(--dy)) rotate(var(--tilt)) scale(1.45);
          }
          100% {
            opacity: 1;
            transform: translateY(var(--dy)) rotate(var(--tilt)) scale(1);
          }
        }

        @keyframes comic-hop {
          0%,
          50%,
          85%,
          100% {
            transform: translateY(0);
          }
          25% {
            transform: translateY(-1.4rem);
          }
          68% {
            transform: translateY(-0.6rem);
          }
        }

        @keyframes comic-wobble {
          0%,
          100% {
            transform: rotate(0);
          }
          20% {
            transform: rotate(-7deg);
          }
          45% {
            transform: rotate(6deg);
          }
          70% {
            transform: rotate(-3deg);
          }
        }

        @keyframes comic-boom-core {
          0% {
            opacity: 0;
            transform: scale(0.2) rotate(0);
          }
          25% {
            opacity: 1;
            transform: scale(1.35) rotate(20deg);
          }
          70% {
            opacity: 1;
            transform: scale(1.15) rotate(35deg);
          }
          100% {
            opacity: 0;
            transform: scale(1.4) rotate(45deg);
          }
        }

        @keyframes comic-boom-ring {
          0% {
            opacity: 1;
            transform: scale(0.2);
          }
          100% {
            opacity: 0;
            transform: scale(1.7);
          }
        }

        @keyframes comic-boom-smoke {
          0% {
            opacity: 0;
            transform: translateY(0) scale(0.6);
          }
          30% {
            opacity: 0.85;
          }
          100% {
            opacity: 0;
            transform: translateY(-18%) scale(1.5);
          }
        }

        @keyframes comic-twinkle {
          0%,
          100% {
            opacity: 0;
            transform: translateX(-50%) scale(0.2) rotate(0);
          }
          40%,
          60% {
            opacity: 1;
            transform: translateX(-50%) scale(1.15) rotate(25deg);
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
          .comic-props :global(.comic-floating-prop),
          .comic-effect-overlay,
          .comic-sfx-letter,
          .comic-hop,
          .comic-wobble,
          .comic-boom-smoke,
          .comic-boom-ring,
          .comic-boom-core,
          .comic-twinkle,
          .comic-feedback,
          .comic-feedback * {
            animation-duration: 0.01ms !important;
            animation-iteration-count: 1 !important;
          }
        }
      `}</style>
    </section>
  );
}

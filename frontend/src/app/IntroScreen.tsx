"use client";

import Image from "next/image";
import { buttonBase, cardBase, displayFont } from "./ui";

// First screen after login: who Pi and Root are, the one rule of the story, and one button to start.
// Everything has to fit on the first screen (phones and short laptop screens), so the two cards sit
// side by side and the pictures follow the screen height.

type Character = {
  name: string;
  image: string;
  about: string;
  line: string;
  role: string;
  tint: string;
};

const characters: Character[] = [
  {
    name: "파이",
    image: "/assets/chars/hero_happy_stand.png",
    about: "호기심 많고 겁 없는 견습 모험가",
    line: "정답은 네가 외쳐 줘!",
    role: "말풍선 빈칸에 답을 넣으면 파이가 외쳐요",
    tint: "bg-sky-50",
  },
  {
    name: "루트",
    image: "/assets/chars/buddy_happy_stand.png",
    about: "지도 속에 사는 손바닥만 한 랜턴 정령. 겁은 많지만 아는 게 많아",
    line: "틀려도 괜찮아, 내가 힌트 줄게!",
    role: "틀리면 힌트, 맞히면 이유를 알려 줘요",
    tint: "bg-amber-50",
  },
];

export default function IntroScreen({ onStart }: { onStart: () => void }) {
  return (
    <section className={`${cardBase} p-3.5 sm:p-6`}>
      <h2 className={`${displayFont} mb-3 text-center text-2xl sm:mb-4 sm:text-3xl`}>
        파이와 루트를 소개할게!
      </h2>

      <div className="grid grid-cols-2 gap-2.5 sm:gap-4">
        {characters.map((character, index) => (
          <article
            key={character.name}
            className={`flex flex-col items-center rounded-2xl border-[3px] border-slate-800 p-2.5 text-center sm:flex-row sm:gap-4 sm:p-4 sm:text-left ${character.tint}`}
          >
            <span
              className="intro-pop block aspect-square h-[clamp(4.5rem,14vh,10rem)] shrink-0 sm:h-[clamp(6rem,24vh,11rem)]"
              style={{ animationDelay: `${index * 140}ms` }}
            >
              <Image
                src={character.image}
                alt=""
                width={640}
                height={640}
                unoptimized
                priority
                className="h-full w-full object-contain"
              />
            </span>

            <div className="flex min-w-0 flex-col items-center sm:items-start">
            <h3 className={`${displayFont} text-xl leading-tight sm:text-3xl`}>{character.name}</h3>
            <p className="mt-0.5 break-keep text-xs leading-snug text-slate-600 sm:text-sm">
              {character.about}
            </p>
            <p
              className={`${displayFont} relative mt-2 break-keep rounded-2xl border-2 border-slate-800 bg-white px-2 py-1 text-sm leading-snug sm:px-3 sm:text-lg ` +
                "before:absolute before:-top-[7px] before:left-1/2 before:-ml-1.5 sm:before:left-6 sm:before:ml-0 before:h-3 before:w-3 before:rotate-45 " +
                "before:border-l-2 before:border-t-2 before:border-slate-800 before:bg-white before:content-['']"}
            >
              {character.line}
            </p>
            <p className="mt-1.5 break-keep text-xs font-bold leading-snug text-slate-700 sm:text-sm">
              {character.role}
            </p>
            </div>
          </article>
        ))}
      </div>

      <p
        className={`${displayFont} mt-3 break-keep rounded-2xl border-2 border-amber-400 bg-amber-100 px-3 py-2 text-center text-base sm:mt-4 sm:text-xl`}
      >
        외친 수가 맞으면 길이 열리고, 틀리면 엉뚱한 일이 벌어져요!
      </p>

      <div className="mt-3 text-center sm:mt-5">
        <button onClick={onStart} className={`${buttonBase} px-10 py-3 text-xl sm:px-12 sm:text-2xl`}>
          모험 시작!
        </button>
      </div>

      <style jsx>{`
        .intro-pop {
          animation: intro-pop 0.55s cubic-bezier(0.34, 1.56, 0.64, 1) both;
        }
        @keyframes intro-pop {
          from {
            opacity: 0;
            transform: translateY(30%) scale(0.6);
          }
          to {
            opacity: 1;
            transform: none;
          }
        }
        @media (prefers-reduced-motion: reduce) {
          .intro-pop {
            animation: none;
          }
        }
      `}</style>
    </section>
  );
}

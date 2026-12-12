"use client";

import { StackedFraction } from "./MathText";

export type Fraction = { whole: number; num: number; den: number };
export type WhyInput = {
  operands: Fraction[];
  operation: "add" | "sub";
  answer: Fraction | null;
};

function gcd(a: number, b: number): number {
  return b ? gcd(b, a % b) : a;
}

const lcm = (a: number, b: number) => (a / gcd(a, b)) * b;

// Number of 1/L cells in a fraction.
const cellsOf = (value: Fraction, unit: number) =>
  (value.whole * value.den + value.num) * (unit / value.den);

const pct = (part: number, total: number) => `${(part * 100) / total}%`;

function Cells({ count }: { count: number }) {
  return (
    <>
      {Array.from({ length: count }, (_, index) => (
        <span className="h-full flex-1 border-r border-slate-900/30 last:border-r-0" key={index} />
      ))}
    </>
  );
}

function FractionOf({ value }: { value: Fraction }) {
  return value.num === 0 ? (
    <span>{value.whole}</span>
  ) : (
    <StackedFraction whole={value.whole || undefined} num={value.num} den={value.den} />
  );
}

// "1 m보다 1칸 더" style sentence from the cell counts.
function reason(total: number, unit: number) {
  const wholes = Math.floor(total / unit);
  const rest = total % unit;
  if (wholes === 0) return `${unit}칸이 1이니까 ${rest}칸은 1보다 작아.`;
  if (rest === 0) return `${unit}칸이 1이니까 딱 ${wholes}!`;
  return `${unit}칸이 1이니까 ${wholes}보다 ${rest}칸 더!`;
}

// The correct-answer picture: two pieces on the same 1/L grid join (add) or one piece is
// taken away (sub). It stays on screen after the animation. Numbers come from the question.
export function WhyBar({
  operands,
  operation,
  answer,
  sfx,
  delay = 0,
}: WhyInput & { sfx?: string; delay?: number }) {
  const [a, b] = operands;
  const unit = lcm(a.den, b.den);
  const cellsA = cellsOf(a, unit);
  const cellsB = cellsOf(b, unit);
  const add = operation === "add";
  const result = add ? cellsA + cellsB : cellsA - cellsB;
  const total = add ? cellsA + cellsB : cellsA;
  const joint = add ? cellsA : result;
  const units = Array.from({ length: Math.floor(total / unit) + 1 }, (_, index) => index);
  const resultFraction = {
    whole: Math.floor(result / unit),
    num: result % unit,
    den: unit,
  };
  const at = (ms: number) => ({ animationDelay: `${delay + ms}ms` });

  return (
    <div className="why-card rounded-2xl bg-white/95 p-3 text-slate-900 shadow-xl sm:p-4" style={at(0)}>
      <p className="text-center text-base font-bold sm:text-lg">
        왜 {answer ? <FractionOf value={answer} /> : "?"}일까?
      </p>

      <div className="why-track relative mx-auto mt-9 mb-7 h-8 max-w-xl sm:h-10">
        {/* piece labels */}
        {add ? (
          <>
            <span className="why-label" style={{ left: pct(cellsA / 2, total), ...at(150) }}>
              <FractionOf value={a} />
            </span>
            <span className="why-label" style={{ left: pct(cellsA + cellsB / 2, total), ...at(350) }}>
              <FractionOf value={b} />
            </span>
          </>
        ) : (
          <>
            <span className="why-label why-label-start" style={at(150)}>
              <FractionOf value={a} />
            </span>
            <span className="why-label why-label-low" style={{ left: pct(result + cellsB / 2, total), ...at(650) }}>
              − <FractionOf value={b} />
            </span>
          </>
        )}

        {/* the bar */}
        <div className="flex h-full">
          <div
            className={`why-piece ${add ? "why-from-left" : ""} bg-amber-300`}
            style={{ width: pct(add ? cellsA : result, total), ...at(0) }}
          >
            <Cells count={add ? cellsA : result} />
          </div>
          <div
            className={`why-piece ${add ? "why-from-right bg-teal-300" : "why-taken bg-rose-300"}`}
            style={{ width: pct(cellsB, total), ...at(add ? 200 : 450) }}
          >
            <Cells count={cellsB} />
          </div>
        </div>

        {/* whole-number marks under the bar: 0, 1, 2, ... */}
        {units.map((index) => (
          <span key={index}>
            <span
              className="absolute -top-1 h-10 w-[3px] -translate-x-1/2 bg-slate-900 sm:h-12"
              style={{ left: pct(index * unit, total) }}
            />
            <span
              className="absolute top-10 -translate-x-1/2 text-xs font-bold sm:top-12 sm:text-sm"
              style={{ left: pct(index * unit, total) }}
            >
              {index}
            </span>
          </span>
        ))}

        {/* where the pieces meet */}
        <span
          aria-hidden="true"
          className="why-spark"
          style={{ left: pct(joint, total), ...at(add ? 650 : 900) }}
        />
        {sfx && (
          <span className="why-sfx" style={{ left: pct(joint, total), ...at(add ? 700 : 950) }}>
            {sfx}
          </span>
        )}
      </div>

      <div className="why-caption space-y-1 text-center" style={at(add ? 950 : 1150)}>
        <p className="text-base font-bold sm:text-lg">
          <StackedFraction num={cellsA} den={unit} /> {add ? "+" : "−"}{" "}
          <StackedFraction num={cellsB} den={unit} /> ={" "}
          <StackedFraction num={result} den={unit} />
          {result >= unit && (
            <>
              {" "}= <FractionOf value={resultFraction} />
            </>
          )}
        </p>
        <p className="text-sm sm:text-base">
          <b>{cellsA}칸</b> {add ? "+" : "−"} <b>{cellsB}칸</b> = <b>{result}칸</b>.{" "}
          {reason(result, unit)}
        </p>
      </div>

      <style jsx>{`
        .why-card {
          animation: why-fade 300ms ease-out both;
        }
        .why-piece {
          display: flex;
          height: 100%;
          border: 2px solid #0f172a;
        }
        .why-from-left {
          border-radius: 0.5rem 0 0 0.5rem;
          animation: why-left 600ms cubic-bezier(0.2, 0.9, 0.3, 1.2) both;
        }
        .why-from-right {
          border-left: 0;
          border-radius: 0 0.5rem 0.5rem 0;
          animation: why-right 650ms cubic-bezier(0.2, 0.9, 0.3, 1.2) both;
        }
        .why-taken {
          border-left: 0;
          border-style: dashed;
          animation: why-take 700ms ease-in-out both;
        }
        .why-label {
          position: absolute;
          bottom: calc(100% + 0.35rem);
          transform: translateX(-50%);
          font-weight: 700;
          white-space: nowrap;
          animation: why-fade 300ms ease-out both;
        }
        .why-label-start {
          left: 0;
          transform: none;
        }
        .why-label-low {
          color: #be123c;
        }
        .why-spark {
          position: absolute;
          top: 50%;
          width: 3.2rem;
          height: 3.2rem;
          background: url("/assets/fx/star.png") center / contain no-repeat;
          filter: drop-shadow(0 0 1px rgba(120, 53, 15, 0.9))
            drop-shadow(0 0 4px rgba(120, 53, 15, 0.45));
          transform: translate(-50%, -50%);
          animation: why-pop 500ms cubic-bezier(0.2, 1.5, 0.45, 1) both;
        }
        .why-sfx {
          position: absolute;
          bottom: calc(100% + 0.2rem);
          color: #fde047;
          font-size: 1.6rem;
          font-weight: 1000;
          white-space: nowrap;
          -webkit-text-stroke: 1.5px #7f1d1d;
          paint-order: stroke fill;
          text-shadow: 2px 3px 0 #7f1d1d;
          transform: translateX(-50%) rotate(-8deg);
          animation: why-pop 450ms cubic-bezier(0.2, 1.5, 0.45, 1) both;
        }
        .why-caption {
          animation: why-fade 400ms ease-out both;
        }
        /* Short screens: less air around the bar (the whole-number labels need 1.5rem). */
        @media (max-height: 720px) {
          .why-card {
            padding: 0.5rem 0.75rem;
          }
          .why-track {
            margin-bottom: 1.5rem;
          }
        }
        @keyframes why-fade {
          from {
            opacity: 0;
          }
          to {
            opacity: 1;
          }
        }
        @keyframes why-left {
          from {
            opacity: 0;
            transform: translateX(-40%);
          }
          to {
            opacity: 1;
            transform: translateX(0);
          }
        }
        @keyframes why-right {
          from {
            opacity: 0;
            transform: translateX(60%);
          }
          to {
            opacity: 1;
            transform: translateX(0);
          }
        }
        @keyframes why-take {
          from {
            opacity: 1;
            transform: translateY(0);
          }
          to {
            opacity: 0.5;
            transform: translateY(0.5rem);
          }
        }
        @keyframes why-pop {
          0% {
            opacity: 0;
            scale: 0.2;
          }
          60% {
            opacity: 1;
            scale: 1.4;
          }
          100% {
            opacity: 1;
            scale: 1;
          }
        }
        @media (prefers-reduced-motion: reduce) {
          .why-card,
          .why-card * {
            animation-duration: 0.01ms !important;
            animation-delay: 0ms !important;
          }
        }
      `}</style>
    </div>
  );
}

// Retry hint: the fraction parts of both numbers on the same 1/L grid, without the answer.
export function HintBars({ operands }: { operands: Fraction[] }) {
  const unit = operands.reduce((acc, value) => lcm(acc, value.den), 1);
  const parts = operands.filter((value) => value.num > 0);
  return (
    <div className="space-y-2">
      {parts.map((value, index) => (
        <div className="flex items-center gap-3" key={index}>
          <span className="w-12 shrink-0 text-right text-lg">
            <StackedFraction num={value.num} den={value.den} />
          </span>
          <div className="flex h-7 flex-1 overflow-hidden rounded border-2 border-slate-900 bg-white">
            {Array.from({ length: unit }, (_, cell) => (
              <span
                className={`h-full flex-1 border-r border-slate-900/30 last:border-r-0 ${
                  cell < (value.num * unit) / value.den ? "bg-amber-300" : ""
                }`}
                key={cell}
              />
            ))}
          </div>
        </div>
      ))}
      <p className="text-sm text-slate-600">
        한 칸 = <StackedFraction num={1} den={unit} /> · 칸 수를 세어 봐!
      </p>
    </div>
  );
}

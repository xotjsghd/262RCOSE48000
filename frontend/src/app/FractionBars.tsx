import { Fragment } from "react";
import type { FractionBar } from "./api";
import { MathText } from "./MathText";

// Fraction bars stacked in one box, one per row. Labels share a left column, so every bar
// starts at the same x and has the same length: equal amounts end at the same spot.

export default function FractionBars({
  bars,
  size = "md",
}: {
  bars: FractionBar[];
  size?: "sm" | "md";
}) {
  const shown = bars.filter((bar) => (bar.den ?? 0) >= 1 && (bar.den ?? 0) <= 24);
  if (!shown.length) return null;
  const labelled = shown.some((bar) => bar.label);
  const cell = size === "sm" ? "h-5" : "h-6 sm:h-7";
  const text = size === "sm" ? "text-xs" : "text-xs sm:text-sm";

  return (
    <div
      className={`grid items-center gap-x-2 gap-y-1.5 rounded-xl bg-white px-3 py-2 text-slate-900 ${
        labelled ? "grid-cols-[auto_minmax(0,1fr)]" : "grid-cols-1"
      }`}
      data-bars={shown.length}
    >
      {shown.map((bar, index) => (
        <Fragment key={index}>
          {labelled && (
            <span className={`max-w-[7.5rem] leading-tight break-keep ${text}`}>
              {bar.label ? <MathText text={bar.label} /> : null}
            </span>
          )}
          <div className="flex overflow-hidden rounded border border-slate-400" data-bar-den={bar.den}>
            {Array.from({ length: bar.den ?? 0 }, (_, part) => (
              <span
                key={part}
                className={`${cell} flex-1 border-r border-slate-400 last:border-0 ${
                  part < (bar.shaded ?? 0) ? "bg-amber-400" : "bg-white"
                }`}
              />
            ))}
          </div>
        </Fragment>
      ))}
    </div>
  );
}

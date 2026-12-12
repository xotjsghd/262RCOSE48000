import type { ReactNode } from "react";

// "1 1/6" (mixed) or "3/6" (simple) inside ordinary text; "□/12" is a fraction with a blank on top.
const FRACTION = /(\d+)\s+(\d+)\/(\d+)|(\d+|□)\/(\d+)/g;

export function StackedFraction({
  whole,
  num,
  den,
}: {
  whole?: number | string;
  num: number | string;
  den: number | string;
}) {
  const hasWhole = whole !== undefined && whole !== "" && Number(whole) !== 0;
  return (
    <span
      className="mx-[0.08em] inline-flex items-center align-middle"
      aria-label={`${hasWhole ? `${whole}과 ` : ""}${den}분의 ${num === "□" ? "빈칸" : num}`}
    >
      {hasWhole && <span className="mr-[0.12em]">{whole}</span>}
      <span
        aria-hidden="true"
        className="inline-flex flex-col items-center text-[0.74em] leading-[1.05] font-bold"
      >
        <span className="px-[0.18em] pb-[0.06em]">{num}</span>
        <span className="border-t-[0.1em] border-current px-[0.18em] pt-[0.06em]">
          {den}
        </span>
      </span>
    </span>
  );
}

// Text with every fraction drawn as numerator over denominator. A unit or particle right
// after a fraction ("1 1/6m!", "1/2과") stays on the same line as the fraction.
export function MathText({ text }: { text: string }) {
  const parts: ReactNode[] = [];
  let last = 0;
  for (const match of text.matchAll(FRACTION)) {
    const at = match.index ?? 0;
    if (at < last) continue;
    if (at > last) parts.push(text.slice(last, at));
    const end = at + match[0].length;
    const tail = /^[^\s\d]+/.exec(text.slice(end))?.[0] ?? "";
    parts.push(
      <span className="whitespace-nowrap" key={at}>
        {match[1] ? (
          <StackedFraction whole={match[1]} num={match[2]} den={match[3]} />
        ) : (
          <StackedFraction num={match[4]} den={match[5]} />
        )}
        {tail}
      </span>
    );
    last = end + tail.length;
  }
  if (last < text.length) parts.push(text.slice(last));
  return <>{parts}</>;
}

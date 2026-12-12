import type { SolutionStep } from "./api";
import FractionBars from "./FractionBars";
import { MathText } from "./MathText";

// A worked solution made by code: one line per step, with fraction bars under a step when it has them.

export default function SolutionSteps({ steps }: { steps: SolutionStep[] }) {
  return (
    <ol className="space-y-2" aria-label="풀이">
      {steps.map((step, index) => (
        <li key={index} className="flex gap-2">
          <span className="mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full bg-slate-800 text-xs font-bold text-white">
            {index + 1}
          </span>
          <div className="min-w-0 flex-1">
            <p className="text-base leading-relaxed break-keep">
              <MathText text={step.text} />
            </p>
            {step.diagrams.length > 0 && (
              <div className="mt-1">
                <FractionBars bars={step.diagrams} size="sm" />
              </div>
            )}
          </div>
        </li>
      ))}
    </ol>
  );
}

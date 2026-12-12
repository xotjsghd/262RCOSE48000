// Shared look for the student screens: bright storybook tone (sky to cream, bold outlines, yellow buttons).

export const displayFont = "font-display";

export const kidBackground =
  "bg-gradient-to-b from-[#e0f2fe] to-[#fff8e7] text-slate-800";

// cardBase has no padding; cardClass adds the usual padding.
export const cardBase =
  "rounded-3xl border-[3px] border-slate-800 bg-white shadow-[5px_5px_0_#1e293b]";

export const cardClass = `${cardBase} p-5 sm:p-7`;

const pressable =
  "rounded-2xl border-[3px] border-slate-800 shadow-[3px_3px_0_#1e293b] " +
  "transition active:translate-y-0.5 active:shadow-none " +
  "disabled:cursor-not-allowed disabled:opacity-40 disabled:active:translate-y-0 " +
  "disabled:active:shadow-[3px_3px_0_#1e293b]";

// Bases carry no padding or text size; add them at the call site (two px-* classes on one element conflict).
export const buttonBase =
  `${pressable} ${displayFont} bg-amber-300 text-slate-900 hover:bg-amber-200`;

export const softButtonBase =
  `${pressable} ${displayFont} bg-white text-slate-800 hover:bg-sky-50`;

export const buttonClass = `${buttonBase} px-5 py-3 text-lg`;

export const softButtonClass = `${softButtonBase} px-4 py-2.5`;

// Short sounds made with WebAudio (no sound files). Muting is remembered on this device.

export type SoundName = "correct" | "wrong" | "done" | "star";

const MUTE_KEY = "mathtoon_muted";

// [frequency Hz, start s, length s] per note.
const tunes: Record<SoundName, { wave: OscillatorType; notes: [number, number, number][] }> = {
  correct: { wave: "triangle", notes: [[784, 0, 0.12], [1047, 0.1, 0.22]] },
  wrong: { wave: "sine", notes: [[330, 0, 0.16], [247, 0.14, 0.26]] },
  done: {
    wave: "triangle",
    notes: [[523, 0, 0.14], [659, 0.12, 0.14], [784, 0.24, 0.14], [1047, 0.36, 0.34]],
  },
  star: {
    wave: "sine",
    notes: [[1047, 0, 0.1], [1319, 0.08, 0.1], [1568, 0.16, 0.1], [2093, 0.24, 0.4]],
  },
};

let context: AudioContext | null = null;

export function isMuted(): boolean {
  try {
    return window.localStorage.getItem(MUTE_KEY) === "1";
  } catch {
    return false;
  }
}

export function setMuted(muted: boolean) {
  try {
    window.localStorage.setItem(MUTE_KEY, muted ? "1" : "0");
  } catch {
    // Storage blocked: the choice lasts until the page reloads.
  }
}

export function playSound(name: SoundName) {
  if (typeof window === "undefined" || isMuted()) return;
  const Context =
    window.AudioContext ??
    (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Context) return;
  try {
    context ??= new Context();
    if (context.state === "suspended") void context.resume();
    const now = context.currentTime + 0.02;
    const { wave, notes } = tunes[name];
    for (const [frequency, start, length] of notes) {
      const oscillator = context.createOscillator();
      const gain = context.createGain();
      oscillator.type = wave;
      oscillator.frequency.value = frequency;
      gain.gain.setValueAtTime(0.0001, now + start);
      gain.gain.exponentialRampToValueAtTime(0.18, now + start + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + start + length);
      oscillator.connect(gain).connect(context.destination);
      oscillator.start(now + start);
      oscillator.stop(now + start + length + 0.05);
    }
  } catch {
    // No sound is fine; the screen already shows the result.
  }
}

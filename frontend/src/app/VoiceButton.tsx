"use client";

import { useEffect, useRef, useState } from "react";
import { api, type InputType, type RawAnswer, type SpokenAnswer } from "./api";

// Answer by voice: the browser's recognizer (Korean, up to 5 guesses) hears the student, the
// backend reads the guesses as answer boxes (POST /speech/parse), and the boxes are filled in.
// The student still presses "정답 확인". Browsers without a recognizer show no button.

type Recognition = {
  lang: string;
  maxAlternatives: number;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  abort: () => void;
};

type RecognitionClass = new () => Recognition;

function recognizer(): RecognitionClass | null {
  if (typeof window === "undefined") return null;
  const scope = window as unknown as {
    SpeechRecognition?: RecognitionClass;
    webkitSpeechRecognition?: RecognitionClass;
  };
  return scope.SpeechRecognition ?? scope.webkitSpeechRecognition ?? null;
}

const errorText: Record<string, string> = {
  "not-allowed": "마이크를 쓸 수 없어요. 마이크 권한을 확인해 주세요.",
  "service-not-allowed": "마이크를 쓸 수 없어요. 마이크 권한을 확인해 주세요.",
  "no-speech": "아무 말도 안 들렸어요. 다시 눌러 말해 줘!",
  "audio-capture": "마이크를 찾을 수 없어요.",
  network: "음성 인식이 연결되지 않았어요. 손으로 입력해 줘!",
};

export default function VoiceButton({
  token,
  inputType,
  onAnswer,
  disabled = false,
  size = "md",
}: {
  token: string;
  inputType: InputType;
  onAnswer: (answer: RawAnswer) => void;
  disabled?: boolean;
  size?: "sm" | "md";
}) {
  const [supported, setSupported] = useState(false);
  const [listening, setListening] = useState(false);
  const [message, setMessage] = useState("");
  const active = useRef<Recognition | null>(null);
  const hideTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    void Promise.resolve().then(() => setSupported(recognizer() !== null));
    return () => {
      active.current?.abort();
      if (hideTimer.current) clearTimeout(hideTimer.current);
    };
  }, []);

  function say(text: string) {
    setMessage(text);
    if (hideTimer.current) clearTimeout(hideTimer.current);
    hideTimer.current = setTimeout(() => setMessage(""), 4000);
  }

  async function read(texts: string[]) {
    try {
      const spoken = await api<SpokenAnswer>("/speech/parse", token, "POST", {
        texts,
        input_type: inputType,
      });
      if (spoken.answer) {
        onAnswer(spoken.answer);
        say(`🎤 들은 말: “${spoken.heard}”`);
      } else {
        say(`“${spoken.heard}” — 숫자를 못 알아들었어요. 다시 말해 줘!`);
      }
    } catch (error) {
      say(error instanceof Error ? error.message : "음성을 읽지 못했어요.");
    }
  }

  function listen() {
    const Recognition = recognizer();
    if (!Recognition || disabled) return;
    if (listening) {
      active.current?.abort();
      return;
    }
    const recognition = new Recognition();
    recognition.lang = "ko-KR";
    recognition.maxAlternatives = 5;
    recognition.interimResults = false;
    recognition.continuous = false;
    recognition.onresult = (event) => {
      const first = event.results[0];
      const texts: string[] = [];
      for (let index = 0; first && index < first.length; index += 1) {
        const text = first[index].transcript.trim().slice(0, 200);
        if (text && !texts.includes(text)) texts.push(text);
      }
      if (texts.length) void read(texts.slice(0, 10));
      else say(errorText["no-speech"]);
    };
    recognition.onerror = (event) => {
      if (event.error !== "aborted") say(errorText[event.error] ?? "다시 한 번 말해 줘!");
    };
    recognition.onend = () => {
      setListening(false);
      active.current = null;
    };
    active.current = recognition;
    setListening(true);
    say("듣고 있어요… 답을 말해 줘!");
    try {
      recognition.start();
    } catch {
      setListening(false);
      active.current = null;
      say("다시 한 번 눌러 줘!");
    }
  }

  if (!supported) return null;

  const box = size === "sm" ? "h-9 w-9 text-lg" : "h-12 w-12 text-2xl";

  return (
    <span className="relative inline-flex align-middle">
      <button
        type="button"
        onClick={listen}
        disabled={disabled}
        aria-label={listening ? "듣기 멈추기" : "말로 답하기"}
        aria-pressed={listening}
        className={`${box} grid shrink-0 place-items-center rounded-full border-[3px] border-slate-800 shadow-[2px_2px_0_#1e293b] transition active:translate-y-0.5 active:shadow-none disabled:opacity-40 ${
          listening ? "animate-pulse bg-rose-400" : "bg-sky-200 hover:bg-sky-100"
        }`}
      >
        <span aria-hidden="true">🎤</span>
      </button>
      {message && (
        <span
          role="status"
          className="absolute right-0 bottom-full z-[60] mb-2 w-max max-w-[16rem] break-keep rounded-xl border-2 border-slate-800 bg-white px-3 py-1.5 text-sm font-bold text-slate-800 shadow-[2px_2px_0_#1e293b]"
        >
          {message}
        </span>
      )}
    </span>
  );
}

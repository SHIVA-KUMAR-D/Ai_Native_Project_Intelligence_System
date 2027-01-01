"use client";

import { FormEvent, useEffect, useRef, useState } from "react";

import { apiRequest, type Citation } from "@/lib/api";

type Slide = {
  slide_number: number;
  title: string;
  bullets: string[];
  speaker_notes: string;
};
type GeneratedPresentation = {
  document_id: string;
  slides: Slide[];
};
type ChatResult = {
  answer: string;
  citations: Citation[];
  requires_approval: boolean;
};
type RecognitionResult = { results: ArrayLike<{ 0: { transcript: string } }> };
type Recognition = {
  continuous: boolean;
  interimResults: boolean;
  onresult: ((event: RecognitionResult) => void) | null;
  onend: (() => void) | null;
  onerror: (() => void) | null;
  start: () => void;
  stop: () => void;
};
type RecognitionConstructor = new () => Recognition;

export function Presenter({ projectId }: { projectId: string }) {
  const [slides, setSlides] = useState<Slide[]>([]);
  const [index, setIndex] = useState(0);
  const [phase, setPhase] = useState<"idle" | "narrating" | "paused" | "confirming">("idle");
  const [token, setToken] = useState("");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [citations, setCitations] = useState<Citation[]>([]);
  const [language, setLanguage] = useState("English");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const phaseRef = useRef(phase);
  const recognitionRef = useRef<Recognition | null>(null);

  useEffect(() => {
    phaseRef.current = phase;
  }, [phase]);

  useEffect(() => {
    const authToken = window.localStorage.getItem("access_token") ?? "";
    Promise.resolve().then(() => setToken(authToken));
    return () => {
      window.speechSynthesis?.cancel();
      recognitionRef.current?.stop();
    };
  }, []);

  function pauseForQuestion() {
    window.speechSynthesis?.cancel();
    recognitionRef.current?.stop();
    phaseRef.current = "paused";
    setPhase("paused");
    setNotice("");
  }

  function speakSlide(slideIndex: number) {
    const slide = slides[slideIndex];
    if (!slide) {
      setPhase("idle");
      return;
    }
    setIndex(slideIndex);
    phaseRef.current = "narrating";
    setPhase("narrating");
    const utterance = new SpeechSynthesisUtterance(slide.speaker_notes);
    utterance.lang = speechLang(language);
    utterance.onend = () => {
      if (phaseRef.current !== "narrating") return;
      if (slideIndex + 1 < slides.length) speakSlide(slideIndex + 1);
      else setPhase("idle");
    };
    utterance.onerror = () => setPhase("paused");
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
  }

  function startPresenter() {
    if (!slides.length) return;
    setError("");
    speakSlide(index);
    const speechWindow = window as Window & {
      SpeechRecognition?: RecognitionConstructor;
      webkitSpeechRecognition?: RecognitionConstructor;
    };
    const RecognitionApi =
      speechWindow.SpeechRecognition ?? speechWindow.webkitSpeechRecognition;
    if (!RecognitionApi) {
      setNotice("Voice interruption is not available in this browser. Use Ask a Doubt.");
      return;
    }
    const recognition = new RecognitionApi();
    recognition.continuous = true;
    recognition.interimResults = false;
    recognition.onresult = (event) => {
      const transcript = Array.from(event.results)
        .map((result) => result[0]?.transcript ?? "")
        .join(" ");
      if (/\b(stop|i have a doubt|I have a question)\b/i.test(transcript)) {
        pauseForQuestion();
      }
    };
    recognition.onerror = () => setNotice("Voice recognition stopped. You can still ask a typed question.");
    recognition.onend = () => {
      if (phaseRef.current === "narrating") {
        try { recognition.start(); } catch { /* The browser may already be restarting recognition. */ }
      }
    };
    recognitionRef.current = recognition;
    try {
      recognition.start();
    } catch {
      setNotice("Voice recognition could not start. Use Ask a Doubt.");
    }
  }

  async function askQuestion(event: FormEvent<HTMLFormElement>, simpler = false) {
    event.preventDefault();
    if (!token) {
      setError("Sign in to ask the project assistant.");
      return;
    }
    const submittedQuestion = simpler
      ? `Explain this more simply, using plain language: ${question}`
      : question;
    if (!submittedQuestion.trim()) return;
    setBusy(true);
    setError("");
    setPhase("paused");
    window.speechSynthesis.cancel();
    recognitionRef.current?.stop();
    try {
      const result = await apiRequest<ChatResult>(
        `/projects/${projectId}/chat`,
        token,
        {
          method: "POST",
          body: JSON.stringify({ message: submittedQuestion, language }),
        },
      );
      setAnswer(result.answer);
      setCitations(result.citations);
      setPhase("confirming");
      const utterance = new SpeechSynthesisUtterance(result.answer);
      utterance.lang = speechLang(language);
      window.speechSynthesis.speak(utterance);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not get an answer.");
    } finally {
      setBusy(false);
    }
  }

  async function generatePresentation() {
    if (!token) return;
    setBusy(true);
    setError("");
    try {
      const generated = await apiRequest<GeneratedPresentation>(
        `/projects/${projectId}/generate-presentation`,
        token,
        {
          method: "POST",
          body: JSON.stringify({ audience: "EXECUTIVE", language }),
        },
      );
      setSlides(generated.slides);
      setIndex(0);
      setAnswer("");
      setPhase("idle");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not generate slides.");
    } finally {
      setBusy(false);
    }
  }

  async function requestReexplanation(event: FormEvent<HTMLFormElement>) {
    await askQuestion(event, true);
  }

  const slide = slides[index];

  return (
    <section className="mx-auto max-w-4xl">
      <p className="text-sm font-semibold uppercase tracking-[0.2em] text-cyan-700">Interactive presenter</p>
      <h1 className="mt-3 text-3xl font-semibold">Project presentation</h1>
      <div className="mt-5 flex flex-wrap items-center gap-3">
        <label className="text-sm font-medium">Language<select className="ml-2 rounded-lg border border-slate-300 p-2" onChange={(event) => setLanguage(event.target.value)} value={language}>{["English", "Hindi", "Telugu", "German"].map((item) => <option key={item}>{item}</option>)}</select></label>
        <button className="rounded-lg border border-slate-300 px-4 py-2 font-medium disabled:opacity-50" disabled={busy || !token} onClick={() => void generatePresentation()} type="button">{busy ? "Working..." : "Generate slides"}</button>
        {slides.length > 0 && phase !== "narrating" && phase !== "paused" && phase !== "confirming" && (
          <button className="rounded-lg bg-cyan-800 px-4 py-2 font-semibold text-white" onClick={startPresenter} type="button">Start AI Presenter</button>
        )}
        {slides.length > 0 && phase === "idle" && (
          <button className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-2 font-semibold text-amber-900" onClick={pauseForQuestion} type="button">Ask a Doubt</button>
        )}
        {phase === "narrating" && (
          <button className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-2 font-semibold text-amber-900" onClick={pauseForQuestion} type="button">Ask a Doubt</button>
        )}
      </div>
      {notice && <p className="mt-4 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{notice}</p>}
      {error && <p className="mt-4 rounded-lg bg-rose-50 p-3 text-sm text-rose-800">{error}</p>}
      {slide ? (
        <article className="mt-8 flex min-h-[26rem] flex-col justify-between rounded-3xl bg-slate-950 p-8 text-white shadow-2xl sm:p-12">
          <div>
            <p className="text-sm uppercase tracking-[0.2em] text-cyan-300">Slide {index + 1} of {slides.length}</p>
            <h2 className="mt-6 text-3xl font-semibold sm:text-4xl">{slide.title}</h2>
            <ul className="mt-8 space-y-4 text-lg leading-7 text-slate-200">
              {slide.bullets.map((bullet, bulletIndex) => <li className="flex gap-3" key={`${slide.slide_number}-${bulletIndex}`}><span className="text-cyan-300">•</span><span>{bullet}</span></li>)}
            </ul>
          </div>
          <div className="mt-8 flex justify-between">
            <button className="rounded-lg border border-slate-600 px-4 py-2 disabled:opacity-40" disabled={index === 0 || phase === "narrating"} onClick={() => setIndex((value) => value - 1)} type="button">Previous</button>
            <button className="rounded-lg border border-slate-600 px-4 py-2 disabled:opacity-40" disabled={index === slides.length - 1 || phase === "narrating"} onClick={() => setIndex((value) => value + 1)} type="button">Next</button>
          </div>
        </article>
      ) : <p className="mt-8 rounded-2xl border border-slate-200 bg-white p-6 text-slate-600">Generate a six-slide presentation to begin.</p>}
      {phase === "paused" && (
        <form className="mt-6 rounded-2xl border border-amber-200 bg-amber-50 p-5" onSubmit={(event) => void askQuestion(event)}>
          <label className="block font-semibold" htmlFor="presenter-question">Ask about this slide</label>
          <textarea className="mt-3 min-h-24 w-full rounded-lg border border-amber-200 bg-white p-3" id="presenter-question" onChange={(event) => setQuestion(event.target.value)} placeholder="Type your question; this also works when voice input is unavailable." value={question} />
          <div className="mt-3 flex flex-wrap gap-3">
            <button className="rounded-lg bg-slate-950 px-4 py-2 font-semibold text-white disabled:opacity-50" disabled={busy || !question.trim()} type="submit">{busy ? "Asking..." : "Ask AI Assistant"}</button>
            <button className="rounded-lg border border-amber-300 px-4 py-2 font-medium" onClick={() => listenForQuestion(setQuestion)} type="button">Use voice input</button>
          </div>
        </form>
      )}
      {phase === "confirming" && (
        <section className="mt-6 rounded-2xl border border-cyan-200 bg-cyan-50 p-5">
          <p className="font-semibold">Did that clear your doubt?</p>
          <p className="mt-3 leading-7 text-slate-700">{answer}</p>
          {citations.length > 0 && <div className="mt-3 flex flex-wrap gap-2">{citations.map((citation, citationIndex) => <Citation key={`${citation.source_id}-${citationIndex}`} citation={citation} />)}</div>}
          <div className="mt-5 flex flex-wrap gap-3">
            <button className="rounded-lg bg-emerald-700 px-4 py-2 font-semibold text-white" onClick={() => { setQuestion(""); setAnswer(""); speakSlide(index); }} type="button">Yes, Resume</button>
            <form onSubmit={(event) => void requestReexplanation(event)}><button className="rounded-lg border border-cyan-300 px-4 py-2 font-semibold text-cyan-950" disabled={busy} type="submit">No, Re-explain</button></form>
          </div>
        </section>
      )}
    </section>
  );
}

function listenForQuestion(onQuestion: (value: string) => void) {
  const speechWindow = window as Window & {
    SpeechRecognition?: RecognitionConstructor;
    webkitSpeechRecognition?: RecognitionConstructor;
  };
  const RecognitionApi =
    speechWindow.SpeechRecognition ?? speechWindow.webkitSpeechRecognition;
  if (!RecognitionApi) return;
  const recognition = new RecognitionApi();
  recognition.onresult = (event) => {
    const transcript = Array.from(event.results)
      .map((result) => result[0]?.transcript ?? "")
      .join(" ");
    onQuestion(transcript);
  };
  recognition.start();
}

function speechLang(language: string) {
  return {
    English: "en-US",
    Hindi: "hi-IN",
    Telugu: "te-IN",
    German: "de-DE",
  }[language] ?? "en-US";
}

function Citation({ citation }: { citation: Citation }) {
  const [open, setOpen] = useState(false);
  return (
    <div>
      <button className="rounded-full border border-cyan-300 bg-white px-3 py-1 text-xs font-medium text-cyan-950" onClick={() => setOpen((value) => !value)} type="button">{citation.source_type}: {citation.title}</button>
      {open && <p className="mt-1 max-w-sm rounded-lg bg-white p-2 text-xs text-slate-700">{citation.snippet}</p>}
    </div>
  );
}

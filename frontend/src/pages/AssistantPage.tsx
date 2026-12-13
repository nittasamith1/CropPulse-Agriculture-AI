import React, { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import {
  BookOpenCheck,
  Camera,
  ChevronDown,
  ChevronUp,
  Info,
  MessageCircleHeart,
  Send,
  ShieldCheck,
  User,
} from "lucide-react";
import { apiClient, ApiError, isTransientWakeError } from "../api/client";
import { CropPulseMark } from "../components/CropPulseLogo";
import { FormattedAnswer } from "../components/FormattedAnswer";
import { SpeakButton } from "../components/SpeakButton";
import type { AssistantCitation, ChatTurn, DiseasePrediction } from "../types/api";

interface UiMessage {
  role: "user" | "assistant";
  content: string;
  intentDisplay?: string;
  evidenceAvailable?: boolean;
  citations?: AssistantCitation[];
  notice?: string | null;
  disclaimer?: string;
}

const QUICK_QUESTIONS = [
  { emoji: "🍂", label: "Why tomato leaves yellow?", query: "Why are my tomato leaves turning yellow?" },
  { emoji: "🌧️", label: "Stop blight before rain", query: "How can I prevent blight before rain?" },
  { emoji: "💧", label: "How often to water?", query: "How often should I water my vegetable crop?" },
  { emoji: "🛡️", label: "Control white mildew", query: "What safe steps control powdery mildew?" },
];

export function AssistantPage() {
  const location = useLocation();
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const navState = (location.state || {}) as {
    diagnosisContext?: DiseasePrediction;
    initialQuestion?: string;
  };

  const [diagnosisCtx] = useState<DiseasePrediction | undefined>(navState.diagnosisContext);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [input, setInput] = useState<string>(navState.initialQuestion || "");
  const [messages, setMessages] = useState<UiMessage[]>([
    {
      role: "assistant",
      content:
        "Hello! Ask me any simple question about spotted leaves, watering, or protecting your crops.\n\n1. Tap one of the quick buttons on the left, or\n2. Type your own crop question below.",
    },
  ]);
  const [busy, setBusy] = useState(false);
  const [busyLabel, setBusyLabel] = useState("Finding simple farm advice for you...");
  const [error, setError] = useState("");
  const [failedQuestion, setFailedQuestion] = useState<string | null>(null);
  const [openSourcesIdx, setOpenSourcesIdx] = useState<number | null>(null);

  useEffect(() => {
    void apiClient.wakeUpServer();
  }, []);

  useEffect(() => {
    if (navState.initialQuestion) {
      setInput(navState.initialQuestion);
    }
  }, [navState.initialQuestion]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, busy]);

  const sendQuestion = async (questionText: string, reuseLastBubble = false) => {
    const trimmed = questionText.trim();
    if (!trimmed || busy) return;

    const historyTurns: ChatTurn[] = messages
      .filter((m) => m.role === "user" || m.role === "assistant")
      .slice(-6)
      .map((m) => ({ role: m.role, content: m.content }));

    if (!reuseLastBubble) {
      setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
      setInput("");
    }
    setError("");
    setFailedQuestion(null);
    setBusyLabel("Finding simple farm advice for you...");
    setBusy(true);

    try {
      const payload = {
        query: trimmed,
        session_id: sessionId,
        crop_type: diagnosisCtx?.crop_type || undefined,
        diagnosis_id: diagnosisCtx?.prediction_id || undefined,
        disease_context: diagnosisCtx
          ? {
              prediction_status: diagnosisCtx.prediction_status,
              disease_name: diagnosisCtx.disease_name,
              crop_type: diagnosisCtx.crop_type,
              confidence: diagnosisCtx.confidence,
              explanation_available: diagnosisCtx.explanation_available,
              uncertainty_reason: diagnosisCtx.uncertainty_reason,
            }
          : undefined,
        conversation_history: historyTurns,
      };

      const retryDelaysMs = [2000, 3500, 5000, 6500];
      let res;
      let lastErr: unknown = null;
      for (let attempt = 0; attempt <= retryDelaysMs.length; attempt++) {
        try {
          res = await apiClient.askAssistant(payload);
          lastErr = null;
          break;
        } catch (err) {
          lastErr = err;
          if (!isTransientWakeError(err) || attempt === retryDelaysMs.length) {
            throw err;
          }
          setBusyLabel("Waking up Farm Helper server… almost ready");
          void apiClient.wakeUpServer();
          await new Promise((r) => setTimeout(r, retryDelaysMs[attempt]));
        }
      }
      if (!res) throw lastErr;

      if (res.session_id) setSessionId(res.session_id);

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.answer,
          intentDisplay: res.intent.intent_display,
          evidenceAvailable: res.evidence_available,
          citations: res.citations,
          notice: res.notice,
          disclaimer: res.disclaimer,
        },
      ]);
    } catch (err) {
      setFailedQuestion(trimmed);
      setError(
        err instanceof ApiError && !isTransientWakeError(err)
          ? err.message
          : "Farm Helper server took a moment to wake up. Tap Try Again below."
      );
    } finally {
      setBusy(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    sendQuestion(input);
  };

  return (
    <div className="space-y-5">
      {/* Clean Page Banner */}
      <div className="rounded-3xl border border-crop-200 bg-white p-5 shadow-card sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-crop-100 px-3 py-1 text-xs font-extrabold text-crop-800">
              <MessageCircleHeart className="h-3.5 w-3.5" /> FARM HELPER CHAT
            </span>
            <h1 className="mt-2 text-2xl font-extrabold text-soil-900 sm:text-3xl">
              Ask About Your Crops
            </h1>
            <p className="mt-1 text-sm font-medium text-soil-700">
              Simple step-by-step answers backed by university agricultural guides.
            </p>
          </div>
          <Link
            to="/detect"
            className="inline-flex items-center gap-2 rounded-2xl border-2 border-crop-200 bg-crop-50 px-4 py-2.5 text-sm font-extrabold text-crop-800 transition hover:bg-crop-100"
          >
            <Camera className="h-4 w-4" />
            <span>Check Leaf Photo</span>
          </Link>
        </div>
      </div>

      {/* Linked Leaf Scan Context */}
      {diagnosisCtx && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border-2 border-crop-200 bg-crop-50 px-4 py-3 text-sm">
          <div>
            <span className="font-extrabold text-crop-800">Attached Leaf Check: </span>
            <span className="font-bold text-soil-900">
              {diagnosisCtx.disease_name} ({diagnosisCtx.prediction_status})
            </span>
          </div>
          <span className="rounded-full bg-white px-3 py-1 text-xs font-extrabold text-crop-800">
            {Math.round(diagnosisCtx.confidence * 100)}% certainty
          </span>
        </div>
      )}

      {/* Responsive 2-Column Clean Layout */}
      <div className="grid gap-5 lg:grid-cols-12 lg:items-start">
        {/* Left Sidebar: Quick Tap Cards */}
        <aside className="space-y-3 rounded-3xl border border-oat-200 bg-white p-4 shadow-card lg:col-span-4">
          <h2 className="text-sm font-extrabold uppercase tracking-wide text-soil-800">
            Tap a Common Question
          </h2>
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-1">
            {QUICK_QUESTIONS.map((q) => (
              <button
                key={q.query}
                type="button"
                disabled={busy}
                onClick={() => sendQuestion(q.query)}
                className="flex items-center gap-3 rounded-2xl border-2 border-oat-200 bg-oat-50/70 px-3.5 py-3 text-left transition hover:border-crop-600 hover:bg-crop-50 disabled:opacity-50"
              >
                <span className="text-2xl leading-none">{q.emoji}</span>
                <span className="text-sm font-bold text-soil-900">{q.label}</span>
              </button>
            ))}
          </div>
        </aside>

        {/* Right Main Chat Feed & Composer */}
        <section className="flex flex-col rounded-3xl border border-oat-200 bg-white shadow-card lg:col-span-8">
          <div className="space-y-5 p-4 sm:p-6">
            {messages.map((msg, idx) =>
              msg.role === "user" ? (
                <div key={idx} className="flex items-end justify-end gap-2.5">
                  <div className="max-w-[80%] rounded-3xl rounded-br-sm bg-crop-700 px-5 py-3 text-sm font-semibold text-white shadow-sm sm:text-base">
                    {msg.content}
                  </div>
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-crop-100 text-crop-800">
                    <User className="h-4 w-4" />
                  </div>
                </div>
              ) : (
                <div key={idx} className="flex items-start gap-3">
                  <CropPulseMark size="sm" />

                  <div className="min-w-0 flex-1 space-y-3 rounded-3xl rounded-tl-sm border border-oat-200 bg-oat-50/40 p-4 sm:p-5">
                    {/* Clear Badges & Voice Button */}
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        {msg.intentDisplay && (
                          <span className="rounded-full bg-sky-100 px-3 py-1 text-xs font-extrabold text-sky-900">
                            {msg.intentDisplay}
                          </span>
                        )}
                        {msg.evidenceAvailable && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-3 py-1 text-xs font-extrabold text-emerald-900">
                            <BookOpenCheck className="h-3.5 w-3.5" />
                            Verified Farm Guide
                          </span>
                        )}
                      </div>
                      <SpeakButton text={msg.content} label="Hear Answer" />
                    </div>

                    {/* Clean Rich Formatted Answer (Zero raw ** or * characters) */}
                    <FormattedAnswer text={msg.content} />

                    {/* Collapsible Verified Sources */}
                    {msg.citations && msg.citations.length > 0 && (
                      <div className="rounded-2xl border border-crop-200 bg-white p-3">
                        <button
                          type="button"
                          onClick={() => setOpenSourcesIdx(openSourcesIdx === idx ? null : idx)}
                          className="flex w-full items-center justify-between text-xs font-extrabold text-crop-800"
                        >
                          <span>📚 Farm Extension Sources ({msg.citations.length})</span>
                          {openSourcesIdx === idx ? (
                            <ChevronUp className="h-4 w-4" />
                          ) : (
                            <ChevronDown className="h-4 w-4" />
                          )}
                        </button>
                        {openSourcesIdx === idx && (
                          <ul className="mt-2.5 space-y-2 border-t border-oat-200 pt-2.5 text-xs text-soil-800">
                            {msg.citations.map((c, cIdx) => (
                              <li key={cIdx}>
                                <p className="font-bold text-soil-900">{c.source_title}</p>
                                <p className="text-soil-700">
                                  {c.institution} · Match: {Math.round(c.top_similarity * 100)}%
                                </p>
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    )}

                    {msg.notice && (
                      <p className="flex items-start gap-1.5 text-xs font-semibold text-harvest-600">
                        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                        <span>{msg.notice}</span>
                      </p>
                    )}

                    {msg.disclaimer && (
                      <p className="flex items-start gap-1.5 border-t border-oat-200 pt-2.5 text-[11px] font-medium text-soil-700">
                        <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-crop-700" />
                        <span>{msg.disclaimer}</span>
                      </p>
                    )}
                  </div>
                </div>
              )
            )}

            {busy && (
              <div className="flex items-center gap-3">
                <CropPulseMark size="sm" className="animate-pulse" />
                <div className="rounded-2xl bg-oat-100 px-4 py-2.5 text-sm font-bold text-soil-800">
                  {busyLabel}
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          {error && (
            <div className="mx-4 mb-3 flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm font-bold text-red-800 sm:mx-6">
              <span>{error}</span>
              {failedQuestion && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => sendQuestion(failedQuestion, true)}
                  className="rounded-xl bg-red-700 px-3 py-1.5 text-xs font-extrabold text-white transition hover:bg-red-800 disabled:opacity-50"
                >
                  Try Again
                </button>
              )}
            </div>
          )}

          {/* Sticky Clean Input Bar */}
          <form
            onSubmit={handleSubmit}
            className="flex gap-2.5 border-t border-oat-200 bg-oat-50/70 p-4 rounded-b-3xl sm:px-6"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask in simple words (e.g., How do I water tomatoes?)"
              className="flex-1 rounded-2xl border border-oat-300 bg-white px-4 py-3 text-base font-medium outline-none focus:border-crop-600"
            />
            <button
              type="submit"
              disabled={busy || !input.trim()}
              className="inline-flex items-center gap-2 rounded-2xl bg-crop-700 px-5 py-3 text-base font-extrabold text-white shadow-soft transition hover:bg-crop-800 disabled:opacity-50"
            >
              <Send className="h-5 w-5" />
              <span>Ask</span>
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}

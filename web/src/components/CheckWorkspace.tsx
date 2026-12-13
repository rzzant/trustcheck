"use client";

import {
  Clock,
  FileImage,
  Globe,
  Loader2,
  MessageSquareText,
  ShieldAlert,
  Upload,
  WifiOff,
} from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { VerdictView } from "@/components/VerdictView";
import {
  ensureGuestSession,
  fetchCheckDetail,
  fetchCheckHistory,
  submitImageCheck,
  submitTextCheck,
  submitUrlCheck,
} from "@/lib/api";
import type {
  CheckResultResponse,
  CheckSummaryOut,
  LanguageCode,
  UserOut,
} from "@/types/api";

type CheckMode = "text" | "url" | "image";

const TEXT_PRESETS = [
  {
    label: "SBI KYC Block",
    text: "Dear SBI Customer, your YONO account will be blocked today because KYC expired. Update at https://sbi-kyc-alert.xyz or call +919876543210.",
  },
  {
    label: "Digital Arrest",
    text: "URGENT: Mumbai Police & CBI notice. Your Aadhaar was used in money laundering. You are under digital arrest. Stay on video call.",
  },
  {
    label: "Fake Job Fee (Hinglish)",
    text: "Ghar baithe part time job se roz Rs 2000 kamaye. Joining ke liye sirf Rs 500 registration fee bhejein upi_hr@ybl par.",
  },
  {
    label: "Lottery Fee (Hinglish)",
    text: "Congratulations! Aapne KBC lucky draw mein 25 lakh lottery jeeta hai. Claim karne ke liye WhatsApp +919988776655 par processing fee bhejein.",
  },
  {
    label: "Benign Bank SMS",
    text: "Dear Customer, Rs 1,250.00 is debited from A/c XX4321 on 13-12-26 via UPI. Avl Bal Rs 24,500.00.",
  },
];

export function CheckWorkspace() {
  const [mode, setMode] = useState<CheckMode>("text");
  const [language, setLanguage] = useState<LanguageCode>("en");
  const [user, setUser] = useState<UserOut | null>(null);
  const [isOnline, setIsOnline] = useState(true);

  const [textInput, setTextInput] = useState("");
  const [contribute, setContribute] = useState(false);
  const [urlInput, setUrlInput] = useState("");
  const [imageFile, setImageFile] = useState<File | null>(null);

  const [submitting, setSubmitting] = useState(false);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [processingStatus, setProcessingStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<CheckResultResponse | null>(null);
  const [recentChecks, setRecentChecks] = useState<CheckSummaryOut[]>([]);
  const [historyLoading, setHistoryLoading] = useState(true);

  const pollTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadHistory = useCallback(async () => {
    try {
      const data = await fetchCheckHistory(6);
      setRecentChecks(data.items);
    } catch {
      // ignore initial empty/offline history error
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  useEffect(() => {
    setIsOnline(typeof navigator !== "undefined" ? navigator.onLine : true);
    const goOnline = () => setIsOnline(true);
    const goOffline = () => setIsOnline(false);
    window.addEventListener("online", goOnline);
    window.addEventListener("offline", goOffline);

    ensureGuestSession("en")
      .then((u) => {
        setUser(u);
        void loadHistory();
      })
      .catch((err: unknown) => {
        setHistoryLoading(false);
        setError(
          err instanceof Error
            ? err.message
            : "Could not connect to TrustCheck backend."
        );
      });

    return () => {
      window.removeEventListener("online", goOnline);
      window.removeEventListener("offline", goOffline);
      if (pollTimerRef.current) clearTimeout(pollTimerRef.current);
    };
  }, [loadHistory]);

  const pollImageResult = useCallback(
    async (checkId: string, delayMs: number, startedAt = Date.now()) => {
      if (Date.now() - startedAt > 60_000) {
        setSubmitting(false);
        setProcessingStatus(null);
        setError(
          "Screenshot processing is taking longer than expected. Check History in a moment."
        );
        return;
      }
      pollTimerRef.current = setTimeout(async () => {
        try {
          const detail = await fetchCheckDetail(checkId);
          if (detail.status === "completed") {
            setResult(detail);
            setSubmitting(false);
            setProcessingStatus(null);
            void loadHistory();
          } else if (detail.status === "failed") {
            setSubmitting(false);
            setProcessingStatus(null);
            setError("Screenshot processing failed. Please try a clearer image.");
          } else {
            setProcessingStatus(`Running OCR & rule checks (${detail.status})...`);
            void pollImageResult(checkId, delayMs, startedAt);
          }
        } catch (err: unknown) {
          setSubmitting(false);
          setProcessingStatus(null);
          setError(
            err instanceof Error ? err.message : "Failed to fetch check status"
          );
        }
      }, delayMs);
    },
    [loadHistory]
  );

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isOnline) {
      setError("You appear to be offline. Reconnect to analyze.");
      return;
    }

    if (pollTimerRef.current) clearTimeout(pollTimerRef.current);
    setError(null);
    setSubmitting(true);

    try {
      if (mode === "text") {
        setProcessingStatus("Normalizing text & running detection rules...");
        const res = await submitTextCheck({
          text: textInput,
          language,
          contribute,
        });
        setResult(res);
        setSubmitting(false);
        setProcessingStatus(null);
        void loadHistory();
      } else if (mode === "url") {
        setProcessingStatus(
          "Checking typosquatting, TLS & safe redirect chain..."
        );
        const res = await submitUrlCheck({ url: urlInput.trim(), language });
        setResult(res);
        setSubmitting(false);
        setProcessingStatus(null);
        void loadHistory();
      } else {
        if (!imageFile) {
          setSubmitting(false);
          setProcessingStatus(null);
          setError("Select a JPEG, PNG, or WEBP screenshot first.");
          return;
        }
        if (imageFile.size > 5 * 1024 * 1024) {
          setSubmitting(false);
          setProcessingStatus(null);
          setError("Screenshot exceeds the 5 MB upload limit.");
          return;
        }
        setProcessingStatus("Uploading screenshot & queuing OCR worker...");
        const queued = await submitImageCheck({ file: imageFile, language });
        setProcessingStatus("Queued for Tesseract OCR (eng + hin)...");
        void pollImageResult(queued.check_id, queued.poll_after_ms, Date.now());
      }
    } catch (err: unknown) {
      setSubmitting(false);
      setProcessingStatus(null);
      setError(
        err instanceof Error ? err.message : "Analysis request failed"
      );
    }
  };

  const handleLoadHistoryItem = async (id: string) => {
    setError(null);
    setLoadingDetail(true);
    try {
      const detail = await fetchCheckDetail(id);
      setResult(detail);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Could not load past check"
      );
    } finally {
      setLoadingDetail(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-12">
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-950 sm:text-3xl">
            Check before you trust
          </h1>
          <p className="mt-1.5 text-sm text-zinc-600">
            Analyze SMS/WhatsApp forwards, suspicious URLs, or screenshots with
            evidence-backed verdicts.
          </p>
        </div>

        <div className="flex items-center gap-3">
          {user ? (
            <Link
              href="/profile"
              className="rounded-lg border border-zinc-200 bg-white px-3 py-1.5 text-xs font-medium text-zinc-700 hover:bg-zinc-50"
            >
              {user.is_guest ? "Guest Session" : user.email}
            </Link>
          ) : null}

          <div
            role="group"
            aria-label="Explanation language"
            className="inline-flex rounded-lg border border-zinc-200 bg-white p-0.5"
          >
            {(
              [
                { code: "en", label: "English" },
                { code: "hi", label: "हिन्दी" },
                { code: "hinglish", label: "Hinglish" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.code}
                type="button"
                onClick={() => setLanguage(opt.code)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                  language === opt.code
                    ? "bg-zinc-950 text-white"
                    : "text-zinc-600 hover:text-zinc-950"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {!isOnline ? (
        <div className="mb-6 flex items-center gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <WifiOff className="h-4 w-4 shrink-0" />
          <span>You are offline. Connect to the internet to run checks.</span>
        </div>
      ) : null}

      <div className="grid gap-8 lg:grid-cols-12">
        {/* Main Check Panel */}
        <div className="space-y-6 lg:col-span-8">
          <form
            onSubmit={handleSubmit}
            className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs sm:p-6"
          >
            {/* Mode Switcher */}
            <div className="flex flex-wrap gap-2 border-b border-zinc-100 pb-4">
              {(
                [
                  { id: "text", label: "Message / Offer", icon: MessageSquareText },
                  { id: "url", label: "Website Link", icon: Globe },
                  { id: "image", label: "Screenshot (OCR)", icon: FileImage },
                ] as const
              ).map((tab) => {
                const TabIcon = tab.icon;
                const active = mode === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => {
                      setMode(tab.id);
                      setError(null);
                    }}
                    className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors sm:text-sm ${
                      active
                        ? "bg-zinc-950 text-white"
                        : "bg-zinc-100 text-zinc-700 hover:bg-zinc-200"
                    }`}
                  >
                    <TabIcon className="h-4 w-4" />
                    {tab.label}
                  </button>
                );
              })}
            </div>

            {mode === "text" ? (
              <div className="mt-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <label
                    htmlFor="check-text-input"
                    className="text-xs font-medium text-zinc-700"
                  >
                    Paste suspicious SMS, WhatsApp forward, or job offer
                  </label>
                  <span className="font-mono text-[11px] text-zinc-400">
                    {textInput.length}/5000
                  </span>
                </div>

                <textarea
                  id="check-text-input"
                  rows={5}
                  maxLength={5000}
                  value={textInput}
                  onChange={(e) => setTextInput(e.target.value)}
                  placeholder="Paste message here (English, हिन्दी, or Hinglish)..."
                  className="w-full rounded-xl border border-zinc-200 bg-zinc-50/50 p-3.5 text-sm leading-relaxed text-zinc-900 outline-none focus:border-zinc-400 focus:bg-white"
                />

                <div className="flex flex-wrap gap-1.5">
                  {TEXT_PRESETS.map((preset) => (
                    <button
                      key={preset.label}
                      type="button"
                      onClick={() => setTextInput(preset.text)}
                      className="rounded-md border border-zinc-200 bg-zinc-50 px-2.5 py-1 text-xs text-zinc-600 transition-colors hover:bg-zinc-100 hover:text-zinc-950"
                    >
                      Try: {preset.label}
                    </button>
                  ))}
                </div>

                <label className="flex items-start gap-2 pt-1 text-xs text-zinc-600">
                  <input
                    type="checkbox"
                    checked={contribute}
                    onChange={(e) => setContribute(e.target.checked)}
                    className="mt-0.5 rounded border-zinc-300"
                  />
                  <span>
                    Opt in to record contribution flag for improving scam
                    rules (raw text is still never stored by default).
                  </span>
                </label>
              </div>
            ) : null}

            {mode === "url" ? (
              <div className="mt-4 space-y-3">
                <label
                  htmlFor="check-url-input"
                  className="block text-xs font-medium text-zinc-700"
                >
                  Enter full website URL (including http:// or https://)
                </label>
                <input
                  id="check-url-input"
                  type="text"
                  inputMode="url"
                  value={urlInput}
                  onChange={(e) => setUrlInput(e.target.value)}
                  placeholder="https://sbi-kyc-update.xyz/login"
                  maxLength={2048}
                  className="w-full rounded-xl border border-zinc-200 bg-zinc-50/50 px-3.5 py-2.5 font-mono text-sm text-zinc-900 outline-none focus:border-zinc-400 focus:bg-white"
                />
                <div className="flex flex-wrap gap-1.5">
                  {[
                    "https://sbi-kyc-update.xyz/login",
                    "https://hdfc-verify.top/pan",
                    "https://www.onlinesbi.sbi/",
                  ].map((sample) => (
                    <button
                      key={sample}
                      type="button"
                      onClick={() => setUrlInput(sample)}
                      className="rounded-md border border-zinc-200 bg-zinc-50 px-2.5 py-1 font-mono text-[11px] text-zinc-600 hover:bg-zinc-100"
                    >
                      {sample}
                    </button>
                  ))}
                </div>
                <p className="text-xs text-zinc-500">
                  Checked for Indian bank/UPI typosquatting, punycode
                  homoglyphs, suspicious TLDs, TLS issues, and SSRF-safe
                  redirect chains.
                </p>
              </div>
            ) : null}

            {mode === "image" ? (
              <div className="mt-4 space-y-3">
                <label
                  htmlFor="check-image-input"
                  className="flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-zinc-300 bg-zinc-50/70 px-6 py-8 text-center transition-colors hover:border-zinc-400 hover:bg-zinc-100/60"
                >
                  <Upload className="h-6 w-6 text-zinc-500" />
                  <span className="mt-2 break-all text-sm font-medium text-zinc-800">
                    {imageFile
                      ? `${imageFile.name} (${Math.max(1, Math.round(imageFile.size / 1024))} KB)`
                      : "Choose a screenshot (JPEG, PNG, or WEBP · max 5 MB)"}
                  </span>
                  <span className="mt-1 text-xs text-zinc-500">
                    EXIF metadata is stripped and the image is deleted immediately
                    after OCR completes.
                  </span>
                  <input
                    ref={fileInputRef}
                    id="check-image-input"
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    onChange={(e) =>
                      setImageFile(e.target.files?.[0] ?? null)
                    }
                    className="sr-only"
                  />
                </label>
                {imageFile ? (
                  <div className="flex justify-end">
                    <button
                      type="button"
                      onClick={() => {
                        setImageFile(null);
                        if (fileInputRef.current) fileInputRef.current.value = "";
                      }}
                      className="text-xs font-medium text-zinc-600 underline underline-offset-2 hover:text-zinc-950"
                    >
                      Remove selected screenshot
                    </button>
                  </div>
                ) : null}
              </div>
            ) : null}

            <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-zinc-100 pt-4">
              <div className="text-xs text-zinc-500">
                {processingStatus ? (
                  <span className="inline-flex items-center gap-2 font-medium text-zinc-800">
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    {processingStatus}
                  </span>
                ) : (
                  <span>Privacy-first · Encrypted in transit · Never guarantees safety</span>
                )}
              </div>

              <button
                type="submit"
                disabled={
                  submitting ||
                  (mode === "text" && textInput.trim().length === 0) ||
                  (mode === "url" && urlInput.trim().length === 0) ||
                  (mode === "image" && !imageFile)
                }
                className="inline-flex h-10 items-center justify-center gap-2 rounded-xl bg-zinc-950 px-5 text-sm font-semibold text-white transition-colors hover:bg-zinc-800 disabled:opacity-45"
              >
                {submitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Analyzing...
                  </>
                ) : (
                  "Analyze now"
                )}
              </button>
            </div>
          </form>

          {error ? (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900"
            >
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <p className="font-semibold">Check could not be completed</p>
                <p className="mt-0.5 text-red-800">{error}</p>
              </div>
            </div>
          ) : null}

          {submitting || loadingDetail ? (
            <div
              aria-live="polite"
              aria-label="Loading analysis result"
              className="space-y-4 rounded-2xl border border-zinc-200 bg-white p-6 shadow-xs"
            >
              <div className="flex items-center justify-between">
                <div className="h-6 w-36 animate-pulse rounded-full bg-zinc-200" />
                <div className="h-4 w-24 animate-pulse rounded bg-zinc-100" />
              </div>
              <div className="h-6 w-3/4 animate-pulse rounded bg-zinc-200" />
              <div className="h-4 w-full animate-pulse rounded bg-zinc-100" />
              <div className="h-24 animate-pulse rounded-xl bg-zinc-100" />
            </div>
          ) : result ? (
            <VerdictView result={result} />
          ) : null}
        </div>

        {/* Recent Checks Sidebar */}
        <aside className="space-y-4 lg:col-span-4">
          <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs">
            <div className="flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-sm font-semibold text-zinc-950">
                <Clock className="h-4 w-4 text-zinc-500" />
                Recent Checks
              </h2>
              <Link
                href="/history"
                className="text-xs font-medium text-zinc-600 hover:text-zinc-950"
              >
                View all
              </Link>
            </div>

            {historyLoading ? (
              <div className="mt-4 space-y-2.5">
                <div className="h-14 animate-pulse rounded-xl bg-zinc-100" />
                <div className="h-14 animate-pulse rounded-xl bg-zinc-100" />
              </div>
            ) : recentChecks.length === 0 ? (
              <p className="mt-4 rounded-xl border border-dashed border-zinc-200 bg-zinc-50 px-3.5 py-4 text-xs leading-relaxed text-zinc-500">
                No checks yet in this session. Results appear here without
                storing your raw messages.
              </p>
            ) : (
              <ul className="mt-4 space-y-2">
                {recentChecks.map((item) => (
                  <li key={item.id}>
                    <button
                      type="button"
                      onClick={() => handleLoadHistoryItem(item.id)}
                      className="w-full rounded-xl border border-zinc-200 bg-zinc-50/60 p-3 text-left transition-colors hover:bg-zinc-100"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[11px] font-semibold text-zinc-800">
                          {item.verdict ?? item.status.toUpperCase()}
                        </span>
                        <span className="font-mono text-[10px] uppercase text-zinc-500">
                          {item.input_type}
                        </span>
                      </div>
                      <p className="mt-1 truncate text-xs text-zinc-600">
                        {item.headline ?? "Processing check..."}
                      </p>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-2xl border border-zinc-200 bg-white p-5 text-xs leading-relaxed text-zinc-600">
            <p className="font-semibold text-zinc-900">
              Need help with an active fraud?
            </p>
            <p className="mt-1.5">
              If money has already been debited or you shared an OTP/PIN, call{" "}
              <strong className="text-zinc-950">1930</strong> immediately or
              report at{" "}
              <a
                href="https://cybercrime.gov.in"
                target="_blank"
                rel="noreferrer"
                className="font-medium text-zinc-900 underline underline-offset-2"
              >
                cybercrime.gov.in
              </a>
              .
            </p>
          </div>
        </aside>
      </div>
    </div>
  );
}

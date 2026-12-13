"use client";

import { ArrowRight, Loader2, ShieldAlert } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { VerdictView } from "@/components/VerdictView";
import { submitTextCheck } from "@/lib/api";
import type { CheckResultResponse } from "@/types/api";

const EXAMPLES = [
  {
    label: "Fake KYC Alert",
    text: "Dear SBI Customer, your YONO account will be blocked today because KYC expired. Update immediately at https://sbi-kyc-alert.xyz or call +919876543210.",
  },
  {
    label: "UPI Cashback Trap",
    text: "Congratulations! Your Rs 4,500 cashback is ready. Approve the UPI collect request from rewards@okaxis and enter your UPI PIN to receive money.",
  },
  {
    label: "Legitimate Bank Debit",
    text: "Dear Customer, Rs 1,250.00 is debited from A/c XX4321 on 13-12-26 via UPI. Avl Bal Rs 24,500.00. If not done by you, call 1800-11-2211.",
  },
];

export function InteractivePreview() {
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [inputText, setInputText] = useState(EXAMPLES[0].text);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<CheckResultResponse | null>(null);

  const runLiveCheck = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await submitTextCheck({
        text: inputText,
        language: "en",
      });
      setResult(res);
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to reach the TrustCheck FastAPI backend."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-sm sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-100 pb-4">
        <div className="flex items-center gap-2">
          <span className="h-2 w-2 rounded-full bg-emerald-600" />
          <span className="text-xs font-medium text-zinc-700">
            Live FastAPI Inspection Preview
          </span>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {EXAMPLES.map((example, idx) => (
            <button
              key={example.label}
              type="button"
              onClick={() => {
                setSelectedIdx(idx);
                setInputText(example.text);
                setError(null);
              }}
              className={`rounded-lg px-2.5 py-1 text-xs font-medium transition-colors ${
                selectedIdx === idx
                  ? "bg-zinc-950 text-white"
                  : "bg-zinc-100 text-zinc-700 hover:bg-zinc-200"
              }`}
            >
              {example.label}
            </button>
          ))}
        </div>
      </div>

      <div className="mt-4">
        <label htmlFor="hero-preview-input" className="sr-only">
          Message to inspect
        </label>
        <textarea
          id="hero-preview-input"
          rows={3}
          value={inputText}
          onChange={(e) => setInputText(e.target.value)}
          maxLength={5000}
          className="w-full resize-none rounded-xl border border-zinc-200 bg-zinc-50/60 p-3.5 text-sm leading-relaxed text-zinc-900 outline-none transition-colors focus:border-zinc-400 focus:bg-white"
          placeholder="Paste any suspicious SMS, WhatsApp forward, or job offer..."
        />

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <p className="text-xs text-zinc-500">
            Runs live against FastAPI (<code className="font-mono">POST /v1/checks/text</code>). Raw message is not stored.
          </p>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={runLiveCheck}
              disabled={loading || inputText.trim().length === 0}
              className="inline-flex h-9 items-center gap-2 rounded-lg bg-zinc-950 px-4 text-xs font-semibold text-white transition-colors hover:bg-zinc-800 disabled:opacity-50"
            >
              {loading ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  Analyzing...
                </>
              ) : (
                <>
                  Run Live Check
                  <ArrowRight className="h-3.5 w-3.5" />
                </>
              )}
            </button>
          </div>
        </div>
      </div>

      {error ? (
        <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-900">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <p className="font-medium">Could not complete live check</p>
            <p className="mt-0.5 text-red-800">{error}</p>
          </div>
        </div>
      ) : null}

      {result ? (
        <div className="mt-5">
          <VerdictView result={result} />
        </div>
      ) : (
        <div className="mt-4 flex items-center justify-between rounded-xl border border-dashed border-zinc-200 bg-zinc-50/70 px-4 py-3 text-xs text-zinc-500">
          <span>
            Click <strong>Run Live Check</strong> to inspect the selected sample
            or open the full workspace for URLs &amp; screenshots.
          </span>
          <Link
            href="/app"
            className="shrink-0 font-medium text-zinc-900 underline underline-offset-4"
          >
            Open workspace
          </Link>
        </div>
      )}
    </div>
  );
}

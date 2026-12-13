"use client";

import {
  AlertOctagon,
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  HelpCircle,
  Info,
  ShieldAlert,
} from "lucide-react";
import { useState } from "react";

import type { CheckResultResponse, Verdict } from "@/types/api";

const VERDICT_CONFIG: Record<
  Verdict,
  {
    label: string;
    containerClass: string;
    badgeClass: string;
    icon: typeof AlertOctagon;
  }
> = {
  HIGH_RISK: {
    label: "HIGH RISK",
    containerClass: "border-red-200 bg-red-50/40",
    badgeClass: "border-red-200 bg-red-100/80 text-red-900",
    icon: AlertOctagon,
  },
  LOOKS_SUSPICIOUS: {
    label: "LOOKS SUSPICIOUS",
    containerClass: "border-amber-200 bg-amber-50/40",
    badgeClass: "border-amber-200 bg-amber-100/80 text-amber-900",
    icon: AlertTriangle,
  },
  NO_OBVIOUS_RED_FLAGS: {
    label: "NO OBVIOUS RED FLAGS",
    containerClass: "border-emerald-200 bg-emerald-50/40",
    badgeClass: "border-emerald-200 bg-emerald-100/80 text-emerald-900",
    icon: CheckCircle2,
  },
  UNABLE_TO_DETERMINE: {
    label: "UNABLE TO DETERMINE",
    containerClass: "border-zinc-200 bg-zinc-50/60",
    badgeClass: "border-zinc-200 bg-zinc-100 text-zinc-800",
    icon: HelpCircle,
  },
};

const SEVERITY_BADGE: Record<string, string> = {
  critical: "border-red-200 bg-red-50 text-red-800",
  high: "border-orange-200 bg-orange-50 text-orange-800",
  medium: "border-amber-200 bg-amber-50 text-amber-800",
  low: "border-zinc-200 bg-zinc-100 text-zinc-700",
};

export function VerdictView({ result }: { result: CheckResultResponse }) {
  const [copied, setCopied] = useState(false);

  const verdict = result.verdict ?? "UNABLE_TO_DETERMINE";
  const cfg = VERDICT_CONFIG[verdict];
  const Icon = cfg.icon;

  const handleCopyFamilySummary = async () => {
    const lines = [
      `TrustCheck Result: ${cfg.label}`,
      result.headline ?? "",
      "",
      ...(result.findings.length > 0
        ? [
            "Why this matters:",
            ...result.findings
              .slice(0, 3)
              .map((f) => `- ${f.explanation} (Evidence: ${f.evidence_masked})`),
            "",
          ]
        : []),
      "What to do next:",
      ...result.next_steps.map((s, idx) => `${idx + 1}. ${s}`),
      "",
      result.disclaimer ?? "",
    ].filter(Boolean);

    try {
      await navigator.clipboard.writeText(lines.join("\n"));
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // clipboard permission unavailable
    }
  };

  return (
    <section
      aria-label="Analysis result"
      className="rounded-2xl border border-zinc-200 bg-white shadow-xs"
    >
      {/* Verdict Header */}
      <div className={`rounded-t-2xl border-b p-5 sm:p-6 ${cfg.containerClass}`}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span
            className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-semibold tracking-wide ${cfg.badgeClass}`}
          >
            <Icon className="h-3.5 w-3.5" aria-hidden="true" />
            {cfg.label}
          </span>

          <div className="flex items-center gap-2 text-xs text-zinc-500">
            <span className="font-mono uppercase">{result.input_type}</span>
            {result.processing_ms !== null ? (
              <span>· {result.processing_ms} ms</span>
            ) : null}
            {typeof result.ocr_confidence === "number" ? (
              <span>
                · OCR confidence {Math.round(result.ocr_confidence * 100)}%
              </span>
            ) : null}
          </div>
        </div>

        <h2 className="mt-3 text-lg font-semibold tracking-tight text-zinc-950 sm:text-xl">
          {result.headline ?? "Check completed"}
        </h2>
        {result.explanation ? (
          <p className="mt-2 text-sm leading-relaxed text-zinc-700">
            {result.explanation}
          </p>
        ) : null}

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleCopyFamilySummary}
            className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-200 bg-white px-3 py-1.5 text-xs font-medium text-zinc-700 transition-colors hover:bg-zinc-50"
          >
            {copied ? (
              <>
                <Check className="h-3.5 w-3.5 text-emerald-700" />
                Copied masked summary
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" />
                Copy safe summary for family
              </>
            )}
          </button>
        </div>
      </div>

      <div className="space-y-6 p-5 sm:p-6">
        {/* Concrete Findings */}
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
            Evidence Found ({result.findings.length})
          </h3>
          {result.findings.length === 0 ? (
            <p className="mt-2 rounded-xl border border-zinc-200 bg-zinc-50 px-4 py-3 text-sm text-zinc-600">
              No specific scam indicators matched in the automated checks that
              ran.
            </p>
          ) : (
            <ul className="mt-3 space-y-3">
              {result.findings.map((finding, idx) => (
                <li
                  key={`${finding.indicator}-${idx}`}
                  className="rounded-xl border border-zinc-200 bg-zinc-50/60 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span
                        className={`inline-flex rounded-md border px-2 py-0.5 text-[11px] font-semibold uppercase ${
                          SEVERITY_BADGE[finding.severity] ?? SEVERITY_BADGE.low
                        }`}
                      >
                        {finding.severity}
                      </span>
                      <span className="text-xs font-medium text-zinc-700">
                        {finding.category.replace(/_/g, " ")}
                      </span>
                    </div>
                    <span className="font-mono text-[11px] text-zinc-500">
                      source: {finding.source}
                    </span>
                  </div>

                  <p className="mt-2.5 text-sm leading-relaxed text-zinc-900">
                    <span className="font-medium text-zinc-700">
                      Why this matters:{" "}
                    </span>
                    {finding.explanation}
                  </p>

                  <div className="mt-2.5 break-all rounded-lg border border-zinc-200/80 bg-white px-3 py-2 font-mono text-xs text-zinc-600">
                    Matched fragment: &ldquo;{finding.evidence_masked}&rdquo;
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Safe Next Steps */}
        {result.next_steps.length > 0 ? (
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
              Safe Next Steps
            </h3>
            <ol className="mt-3 space-y-2">
              {result.next_steps.map((step, idx) => (
                <li
                  key={idx}
                  className="flex items-start gap-3 rounded-xl border border-zinc-200 bg-white px-4 py-3 text-sm text-zinc-800"
                >
                  <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-zinc-900 text-xs font-semibold text-white">
                    {idx + 1}
                  </span>
                  <span className="leading-relaxed">{step}</span>
                </li>
              ))}
            </ol>
          </div>
        ) : null}

        {/* Checks Performed vs Not Performed */}
        <div className="grid gap-4 rounded-xl border border-zinc-200 bg-zinc-50/70 p-4 sm:grid-cols-2">
          <div>
            <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-zinc-700">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700" />
              Checks Performed
            </h4>
            <ul className="mt-2 space-y-1 font-mono text-xs text-zinc-600">
              {result.checks_performed.length > 0 ? (
                result.checks_performed.map((item) => (
                  <li key={item}>• {item}</li>
                ))
              ) : (
                <li>• none</li>
              )}
            </ul>
          </div>

          <div>
            <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-zinc-700">
              <ShieldAlert className="h-3.5 w-3.5 text-zinc-500" />
              Checks Not Performed
            </h4>
            <ul className="mt-2 space-y-1 font-mono text-xs text-zinc-500">
              {result.checks_not_performed.length > 0 ? (
                result.checks_not_performed.map((item) => (
                  <li key={item}>• {item}</li>
                ))
              ) : (
                <li>• none</li>
              )}
            </ul>
          </div>
        </div>

        {/* Honest Disclaimer */}
        {result.disclaimer ? (
          <div className="flex items-start gap-2.5 rounded-xl border border-zinc-200 bg-white px-4 py-3 text-xs leading-relaxed text-zinc-600">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-zinc-400" />
            <p>{result.disclaimer}</p>
          </div>
        ) : null}
      </div>
    </section>
  );
}

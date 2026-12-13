import {
  ArrowRight,
  CheckCircle2,
  EyeOff,
  FileSearch,
  Lock,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import Link from "next/link";

import { InteractivePreview } from "@/components/InteractivePreview";

const SCAM_CATEGORIES = [
  {
    title: "Fake KYC & Bank Block",
    desc: "Urgent alerts claiming your SBI, HDFC, ICICI, or Paytm account will be frozen unless you open a link.",
  },
  {
    title: "UPI Collect & PIN Fraud",
    desc: "Requests tricking you into entering your UPI PIN or approving a collect request to 'receive' cashback.",
  },
  {
    title: "QR Payment Deception",
    desc: "Buyers on marketplaces asking you to scan a QR code to get an advance payment or refund.",
  },
  {
    title: "Digital Arrest & Authority Coercion",
    desc: "Impersonation of CBI, TRAI, Narcotics, or Cyber Police threatening arrest over video calls.",
  },
  {
    title: "Courier & Customs Scams",
    desc: "Fake FedEx, DHL, or India Post messages claiming a parcel is seized and demanding clearance fees.",
  },
  {
    title: "Fake Jobs & Task Scams",
    desc: "Work-from-home offers or YouTube/Amazon task scams asking for registration or security deposits.",
  },
  {
    title: "Electricity Disconnection",
    desc: "Threats that power will be cut tonight unless you call a personal mobile number immediately.",
  },
  {
    title: "APK & Remote-Access Traps",
    desc: "Support messages pushing .apk downloads or AnyDesk/TeamViewer screen sharing.",
  },
];

const HOW_IT_WORKS_STEPS = [
  {
    step: "01",
    title: "Normalize & Extract Indicators",
    desc: "Invisible characters, obfuscated URLs (hxxp, [.]), phone numbers, UPI IDs, and INR amounts are normalized safely in memory.",
  },
  {
    step: "02",
    title: "Run Concurrent Analyzers",
    desc: "India-specific YAML detection rules, SSRF-hardened URL intelligence, and Tesseract OCR run with strict timeouts.",
  },
  {
    step: "03",
    title: "Deterministic Evidence Verdict",
    desc: "A side-effect-free aggregator weighs structured findings into HIGH_RISK, LOOKS_SUSPICIOUS, NO_OBVIOUS_RED_FLAGS, or UNABLE_TO_DETERMINE.",
  },
  {
    step: "04",
    title: "Plain-Language Next Steps",
    desc: "Results are explained clearly in English, Hindi, or Hinglish—with checks performed, checks not performed, and safe next steps.",
  },
];

export default function HomePage() {
  return (
    <div>
      {/* Hero */}
      <section className="border-b border-zinc-200 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-24">
          <div className="max-w-3xl">
            <span className="inline-flex items-center gap-2 rounded-full border border-zinc-200 bg-zinc-50 px-3 py-1 text-xs font-medium text-zinc-700">
              <ShieldCheck className="h-3.5 w-3.5 text-teal-700" />
              India-First Scam Verification · English, हिन्दी &amp; Hinglish
            </span>

            <h1 className="mt-6 text-4xl font-semibold tracking-tight text-zinc-950 sm:text-5xl lg:text-6xl">
              Think before you trust.
            </h1>

            <p className="mt-5 text-base leading-relaxed text-zinc-600 sm:text-lg">
              Check suspicious messages, links and online offers before they put
              your money or personal information at risk.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link
                href="/app"
                className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-zinc-950 px-6 text-sm font-semibold text-white transition-colors hover:bg-zinc-800"
              >
                Check Something
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                href="/how-it-works"
                className="inline-flex h-11 items-center justify-center rounded-xl border border-zinc-200 bg-white px-6 text-sm font-semibold text-zinc-800 transition-colors hover:bg-zinc-50"
              >
                How It Works
              </Link>
            </div>
          </div>

          {/* Interactive Product Preview */}
          <div className="mt-12">
            <InteractivePreview />
          </div>
        </div>
      </section>

      {/* Evidence over scores */}
      <section className="border-b border-zinc-200 bg-[#FAFAFA] py-16 sm:py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="grid gap-10 lg:grid-cols-12 lg:items-center">
            <div className="lg:col-span-5">
              <p className="text-xs font-semibold uppercase tracking-wider text-teal-700">
                Evidence Over Opaque Scores
              </p>
              <h2 className="mt-2 text-2xl font-semibold tracking-tight text-zinc-950 sm:text-3xl">
                Understand exactly why something looks risky.
              </h2>
              <p className="mt-4 text-sm leading-relaxed text-zinc-600">
                A standalone percentage like &ldquo;84% suspicious&rdquo; helps
                nobody—especially a parent deciding whether to click a bank
                link. TrustCheck breaks down every verdict into concrete, masked
                findings, explains why each indicator matters, and tells you
                what to do next without claiming false certainty.
              </p>
            </div>

            <div className="grid gap-4 sm:grid-cols-2 lg:col-span-7">
              <div className="rounded-2xl border border-zinc-200 bg-white p-5">
                <FileSearch className="h-5 w-5 text-zinc-900" />
                <h3 className="mt-3 text-sm font-semibold text-zinc-950">
                  Every finding is inspectable
                </h3>
                <p className="mt-1.5 text-xs leading-relaxed text-zinc-600">
                  Each card cites the matched pattern or lookalike domain, its
                  source analyzer, and a plain-language reason.
                </p>
              </div>

              <div className="rounded-2xl border border-zinc-200 bg-white p-5">
                <CheckCircle2 className="h-5 w-5 text-zinc-900" />
                <h3 className="mt-3 text-sm font-semibold text-zinc-950">
                  Honest about limitations
                </h3>
                <p className="mt-1.5 text-xs leading-relaxed text-zinc-600">
                  TrustCheck never claims anything is &ldquo;100% safe&rdquo;.
                  When no red flags are found, it lists which checks ran and
                  which external checks were not performed.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Supported India Scam Categories */}
      <section className="border-b border-zinc-200 bg-white py-16 sm:py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
              Built For Indian Threats
            </p>
            <h2 className="mt-2 text-2xl font-semibold tracking-tight text-zinc-950 sm:text-3xl">
              Scam categories covered out of the box
            </h2>
          </div>

          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {SCAM_CATEGORIES.map((item) => (
              <div
                key={item.title}
                className="rounded-2xl border border-zinc-200 bg-[#FAFAFA] p-5"
              >
                <h3 className="text-sm font-semibold text-zinc-950">
                  {item.title}
                </h3>
                <p className="mt-2 text-xs leading-relaxed text-zinc-600">
                  {item.desc}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Privacy-First */}
      <section className="border-b border-zinc-200 bg-[#FAFAFA] py-16 sm:py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-teal-700">
              Privacy-First Architecture
            </p>
            <h2 className="mt-2 text-2xl font-semibold tracking-tight text-zinc-950 sm:text-3xl">
              Your messages are never stored by default.
            </h2>
          </div>

          <div className="mt-10 grid gap-6 md:grid-cols-3">
            <div className="rounded-2xl border border-zinc-200 bg-white p-6">
              <EyeOff className="h-5 w-5 text-zinc-900" />
              <h3 className="mt-3 text-sm font-semibold text-zinc-950">
                In-memory inspection
              </h3>
              <p className="mt-2 text-xs leading-relaxed text-zinc-600">
                Submitted text is analyzed in memory and discarded. Uploaded
                screenshots have EXIF stripped and are deleted immediately after
                OCR completes.
              </p>
            </div>

            <div className="rounded-2xl border border-zinc-200 bg-white p-6">
              <Lock className="h-5 w-5 text-zinc-900" />
              <h3 className="mt-3 text-sm font-semibold text-zinc-950">
                Peppered HMAC &amp; masked indicators
              </h3>
              <p className="mt-2 text-xs leading-relaxed text-zinc-600">
                Only peppered HMAC-SHA256 hashes and masked fragments like{" "}
                <code className="font-mono">+91******3210</code> or{" "}
                <code className="font-mono">sc***@okaxis</code> are persisted.
              </p>
            </div>

            <div className="rounded-2xl border border-zinc-200 bg-white p-6">
              <Sparkles className="h-5 w-5 text-zinc-900" />
              <h3 className="mt-3 text-sm font-semibold text-zinc-950">
                Guest first, delete anytime
              </h3>
              <p className="mt-2 text-xs leading-relaxed text-zinc-600">
                Start checking immediately with a guest session. Delete any
                check or permanently delete your entire account in one click.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section className="border-b border-zinc-200 bg-white py-16 sm:py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
                System Pipeline
              </p>
              <h2 className="mt-2 text-2xl font-semibold tracking-tight text-zinc-950 sm:text-3xl">
                How TrustCheck reaches a verdict
              </h2>
            </div>
            <Link
              href="/how-it-works"
              className="text-sm font-medium text-zinc-900 underline underline-offset-4"
            >
              Read technical details
            </Link>
          </div>

          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {HOW_IT_WORKS_STEPS.map((item) => (
              <div
                key={item.step}
                className="rounded-2xl border border-zinc-200 bg-[#FAFAFA] p-5"
              >
                <span className="font-mono text-xs font-semibold text-zinc-400">
                  {item.step}
                </span>
                <h3 className="mt-2 text-sm font-semibold text-zinc-950">
                  {item.title}
                </h3>
                <p className="mt-2 text-xs leading-relaxed text-zinc-600">
                  {item.desc}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Final CTA */}
      <section className="bg-[#FAFAFA] py-16 sm:py-20">
        <div className="mx-auto max-w-4xl px-4 text-center sm:px-6">
          <h2 className="text-2xl font-semibold tracking-tight text-zinc-950 sm:text-3xl">
            Got a message or link that feels off?
          </h2>
          <p className="mt-3 text-sm text-zinc-600 sm:text-base">
            Verify it in seconds before you click, call back, or enter your UPI
            PIN.
          </p>
          <div className="mt-7 flex justify-center gap-3">
            <Link
              href="/app"
              className="inline-flex h-11 items-center gap-2 rounded-xl bg-zinc-950 px-6 text-sm font-semibold text-white transition-colors hover:bg-zinc-800"
            >
              Check Something Now
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}

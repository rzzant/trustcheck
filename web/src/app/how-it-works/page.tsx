import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "How It Works",
  description:
    "How TrustCheck normalizes messages, inspects links safely against SSRF, runs OCR, and computes deterministic evidence-backed verdicts.",
};

const PIPELINE = [
  {
    title: "1. Pure-Python Normalization & Entity Extraction",
    body: "Before any check runs, TrustCheck applies Unicode NFKC normalization, strips zero-width/bidi evasion characters, and de-obfuscates common link tricks (hxxps, [.]). It extracts URLs, Indian mobile numbers, UPI handles, INR amounts, brand names, and urgency phrases in memory.",
  },
  {
    title: "2. India-Specific Rule Engine",
    body: "Rules are validated YAML definitions covering fake KYC/account-block threats, UPI PIN/collect deception, QR payment scams, digital arrest coercion, courier/customs fees, fake job registration fees, electricity disconnection threats, and APK/remote-access traps across English, Hindi, and Hinglish. Benign-context rules dampen false positives on real bank debit/OTP SMS alerts.",
  },
  {
    title: "3. SSRF-Hardened URL Intelligence",
    body: "Links are validated for http/https schemes and ports 80/443, converted via IDNA punycode, and checked for lookalike Indian bank/UPI/government domains, confusable digits/letters, shorteners, and suspicious TLDs. Redirect unrolling resolves DNS first and blocks private, loopback, link-local, IPv6 internal, and cloud-metadata IP ranges at every hop.",
  },
  {
    title: "4. Async Screenshot OCR Pipeline",
    body: "Uploaded screenshots are checked strictly by magic bytes (JPEG/PNG/WEBP), capped at 5 MB, guarded against decompression bombs, re-encoded to strip EXIF metadata, queued in Redis via arq, and read with Tesseract (eng + hin). Image bytes are deleted immediately once OCR completes.",
  },
  {
    title: "5. Deterministic Evidence Aggregator",
    body: "A side-effect-free aggregator combines findings into HIGH_RISK, LOOKS_SUSPICIOUS, NO_OBVIOUS_RED_FLAGS, or UNABLE_TO_DETERMINE. Unconfigured external reputation APIs are reported honestly as not_checked—never pretended to be clean.",
  },
];

export default function HowItWorksPage() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6">
      <p className="text-xs font-semibold uppercase tracking-wider text-teal-700">
        Architecture &amp; Detection
      </p>
      <h1 className="mt-2 text-3xl font-semibold tracking-tight text-zinc-950">
        How TrustCheck works
      </h1>
      <p className="mt-3 text-sm leading-relaxed text-zinc-600 sm:text-base">
        TrustCheck is engineered as a modular-monolith cybersecurity service—not
        an opaque AI wrapper. Every verdict is reproducible and backed by
        explicit findings.
      </p>

      <div className="mt-10 space-y-5">
        {PIPELINE.map((item) => (
          <section
            key={item.title}
            className="rounded-2xl border border-zinc-200 bg-white p-6"
          >
            <h2 className="text-base font-semibold text-zinc-950">
              {item.title}
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-zinc-600">
              {item.body}
            </p>
          </section>
        ))}
      </div>

      <div className="mt-10 rounded-2xl border border-zinc-200 bg-zinc-50 p-6">
        <h2 className="text-sm font-semibold text-zinc-950">
          Honest Limitations
        </h2>
        <p className="mt-2 text-xs leading-relaxed text-zinc-600">
          Automated detection is heuristic and cannot catch every novel social
          engineering tactic. Screenshot accuracy depends on image clarity, and
          no automated check can guarantee safety. Always verify financial
          requests through official bank apps or helplines.
        </p>
        <Link
          href="/app"
          className="mt-4 inline-flex h-9 items-center rounded-lg bg-zinc-950 px-4 text-xs font-semibold text-white"
        >
          Try the Check Workspace
        </Link>
      </div>
    </div>
  );
}

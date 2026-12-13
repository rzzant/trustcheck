import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "About TrustCheck",
  description:
    "Why TrustCheck exists and the engineering principles behind evidence-based scam verification.",
};

export default function AboutPage() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
      <p className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
        About
      </p>
      <h1 className="mt-2 text-3xl font-semibold tracking-tight text-zinc-950">
        Built so anyone can pause and verify in under 10 seconds
      </h1>

      <div className="mt-6 space-y-4 text-sm leading-relaxed text-zinc-600 sm:text-base">
        <p>
          Digital fraud in India—from UPI collect tricks and fake KYC blocks to
          &ldquo;digital arrest&rdquo; intimidation calls—works by creating
          panic before a victim has time to ask a family member or look up an
          official helpline.
        </p>
        <p>
          TrustCheck was engineered to answer one everyday question clearly:{" "}
          <strong className="text-zinc-950">&ldquo;Is this legit?&rdquo;</strong>{" "}
          Instead of showing a mysterious percentage or asking users to trust an
          unexplained AI chat, TrustCheck relies on deterministic evidence rules,
          SSRF-hardened URL checks, and plain-language explanations in English,
          Hindi, and Hinglish.
        </p>
      </div>

      <div className="mt-8 rounded-2xl border border-zinc-200 bg-white p-6">
        <h2 className="text-sm font-semibold text-zinc-950">
          Engineering Principles
        </h2>
        <ul className="mt-3 list-disc space-y-2 pl-5 text-xs leading-relaxed text-zinc-600 sm:text-sm">
          <li>Modular monolith backend (FastAPI, PostgreSQL 16, Redis, arq).</li>
          <li>Deterministic aggregator decides every verdict—never an LLM.</li>
          <li>Privacy-first storage using peppered HMAC-SHA256 digests.</li>
          <li>Honest limitations: never claims certainty or &ldquo;100% safe&rdquo;.</li>
        </ul>
        <Link
          href="/app"
          className="mt-5 inline-flex h-9 items-center rounded-lg bg-zinc-950 px-4 text-xs font-semibold text-white"
        >
          Open Check Workspace
        </Link>
      </div>
    </div>
  );
}

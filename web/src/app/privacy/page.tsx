import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Privacy Policy",
  description:
    "How TrustCheck handles submitted messages, screenshots, hashed indicators, and account deletion.",
};

export default function PrivacyPage() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
      <p className="text-xs font-semibold uppercase tracking-wider text-teal-700">
        Privacy Policy
      </p>
      <h1 className="mt-2 text-3xl font-semibold tracking-tight text-zinc-950">
        Privacy by default, not as an afterthought
      </h1>

      <div className="mt-8 space-y-6 text-sm leading-relaxed text-zinc-700">
        <section className="rounded-2xl border border-zinc-200 bg-white p-6">
          <h2 className="text-base font-semibold text-zinc-950">
            1. Raw Messages &amp; Screenshots
          </h2>
          <p className="mt-2">
            Submitted text messages are normalized and inspected in memory and
            are <strong>not stored</strong> in PostgreSQL or application logs.
            Uploaded screenshots are stripped of EXIF metadata, processed by OCR
            in our worker, and deleted immediately from temporary Redis storage
            once text extraction finishes.
          </p>
        </section>

        <section className="rounded-2xl border border-zinc-200 bg-white p-6">
          <h2 className="text-base font-semibold text-zinc-950">
            2. Hashed &amp; Masked Indicators
          </h2>
          <p className="mt-2">
            To show your check history without retaining raw messages, we
            persist: a peppered HMAC-SHA256 digest of normalized input (
            <code className="font-mono">text_hash</code>), masked indicator
            values (such as <code className="font-mono">+91******3210</code> or{" "}
            <code className="font-mono">sc***@okaxis</code>), and structured
            findings.
          </p>
        </section>

        <section className="rounded-2xl border border-zinc-200 bg-white p-6">
          <h2 className="text-base font-semibold text-zinc-950">
            3. Retention &amp; Deletion Controls
          </h2>
          <p className="mt-2">
            Check summaries carry a default 90-day expiration timestamp. You can
            delete any individual check from History or permanently hard-delete
            your entire account and all associated rows from the Account page at
            any time.
          </p>
        </section>
      </div>
    </div>
  );
}

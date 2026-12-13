import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Contact",
  description:
    "How to report security issues, share feedback, or reach the TrustCheck engineering team.",
};

export default function ContactPage() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
      <p className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
        Contact
      </p>
      <h1 className="mt-2 text-3xl font-semibold tracking-tight text-zinc-950">
        Get in touch
      </h1>
      <p className="mt-3 text-sm leading-relaxed text-zinc-600">
        TrustCheck is an open-source portfolio engineering project focused on
        consumer scam protection in India.
      </p>

      <div className="mt-8 grid gap-4 sm:grid-cols-2">
        <div className="rounded-2xl border border-zinc-200 bg-white p-6">
          <h2 className="text-sm font-semibold text-zinc-950">
            Security &amp; Bug Reports
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-zinc-600">
            Found a false positive, missed Indian scam pattern, or security
            edge case? Open an issue or pull request in the project repository
            with a sanitized example (never include personal PII).
          </p>
        </div>

        <div className="rounded-2xl border border-zinc-200 bg-white p-6">
          <h2 className="text-sm font-semibold text-zinc-950">
            Active Financial Fraud Help
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-zinc-600">
            TrustCheck cannot freeze accounts or reverse transactions. For active
            fraud in India, dial <strong>1930</strong> immediately or file a
            report at{" "}
            <a
              href="https://cybercrime.gov.in"
              target="_blank"
              rel="noreferrer"
              className="font-medium text-zinc-900 underline"
            >
              cybercrime.gov.in
            </a>
            .
          </p>
        </div>
      </div>
    </div>
  );
}

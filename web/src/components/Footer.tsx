import Link from "next/link";
import { ShieldCheck } from "lucide-react";

export function Footer() {
  return (
    <footer className="border-t border-zinc-200 bg-white">
      <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
        <div className="grid gap-10 md:grid-cols-4">
          <div className="md:col-span-1">
            <Link href="/" className="flex items-center gap-2 text-zinc-950">
              <span className="flex h-7 w-7 items-center justify-center rounded-md bg-zinc-950 text-white">
                <ShieldCheck className="h-4 w-4" />
              </span>
              <span className="text-sm font-semibold tracking-tight">
                TrustCheck
              </span>
            </Link>
            <p className="mt-3 text-xs leading-relaxed text-zinc-500">
              Evidence-backed scam verification for Indian messages, links, and
              screenshots. Automated checks assist judgment and never replace
              official verification.
            </p>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-900">
              Product
            </h3>
            <ul className="mt-3 space-y-2 text-sm text-zinc-600">
              <li>
                <Link href="/app" className="hover:text-zinc-950">
                  Check Workspace
                </Link>
              </li>
              <li>
                <Link href="/how-it-works" className="hover:text-zinc-950">
                  How It Works
                </Link>
              </li>
              <li>
                <Link href="/history" className="hover:text-zinc-950">
                  Check History
                </Link>
              </li>
              <li>
                <Link href="/profile" className="hover:text-zinc-950">
                  Account &amp; Data
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-900">
              Safety
            </h3>
            <ul className="mt-3 space-y-2 text-sm text-zinc-600">
              <li>
                <Link href="/resources" className="hover:text-zinc-950">
                  India Scam Guide
                </Link>
              </li>
              <li>
                <span className="text-zinc-500">
                  National Helpline: <strong className="text-zinc-800">1930</strong>
                </span>
              </li>
              <li>
                <a
                  href="https://cybercrime.gov.in"
                  target="_blank"
                  rel="noreferrer"
                  className="hover:text-zinc-950"
                >
                  cybercrime.gov.in
                </a>
              </li>
            </ul>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-900">
              Company
            </h3>
            <ul className="mt-3 space-y-2 text-sm text-zinc-600">
              <li>
                <Link href="/about" className="hover:text-zinc-950">
                  About TrustCheck
                </Link>
              </li>
              <li>
                <Link href="/privacy" className="hover:text-zinc-950">
                  Privacy Policy
                </Link>
              </li>
              <li>
                <Link href="/contact" className="hover:text-zinc-950">
                  Contact
                </Link>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-10 flex flex-col items-start justify-between gap-3 border-t border-zinc-100 pt-6 text-xs text-zinc-500 sm:flex-row sm:items-center">
          <p>© 2026 TrustCheck. Built for transparent verification.</p>
          <p>
            No raw messages stored by default · Deterministic verdict architecture
          </p>
        </div>
      </div>
    </footer>
  );
}

"use client";

import { Loader2, Trash2, UserCheck, WifiOff } from "lucide-react";
import { useEffect, useState } from "react";

import {
  clearSession,
  deleteMyAccount,
  ensureGuestSession,
  loginAccount,
  registerOrUpgradeAccount,
} from "@/lib/api";
import type { LanguageCode, UserOut } from "@/types/api";

export default function ProfilePage() {
  const [user, setUser] = useState<UserOut | null>(null);
  const [mode, setMode] = useState<"register" | "login">("register");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [language, setLanguage] = useState<LanguageCode>("en");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [isOnline, setIsOnline] = useState(true);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setIsOnline(typeof navigator !== "undefined" ? navigator.onLine : true);
    const goOnline = () => setIsOnline(true);
    const goOffline = () => setIsOnline(false);
    window.addEventListener("online", goOnline);
    window.addEventListener("offline", goOffline);

    ensureGuestSession("en")
      .then((u) => {
        setUser(u);
        if (u.preferred_language === "hi" || u.preferred_language === "hinglish") {
          setLanguage(u.preferred_language);
        }
      })
      .catch((err: unknown) => {
        setError(
          err instanceof Error ? err.message : "Could not load account state"
        );
      })
      .finally(() => setLoading(false));

    return () => {
      window.removeEventListener("online", goOnline);
      window.removeEventListener("offline", goOffline);
    };
  }, []);

  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setMessage(null);
    try {
      const updated =
        mode === "register"
          ? await registerOrUpgradeAccount({ email, password, language })
          : await loginAccount({ email, password });
      setUser(updated);
      setPassword("");
      setMessage(
        mode === "register"
          ? "Account saved. Your existing guest check history is preserved."
          : "Signed in successfully."
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleSignOut = async () => {
    clearSession();
    setMessage(null);
    setError(null);
    const guest = await ensureGuestSession("en");
    setUser(guest);
    setMessage("Signed out and started a clean guest session.");
  };

  const handleDeleteAccount = async () => {
    setSubmitting(true);
    setError(null);
    setMessage(null);
    try {
      await deleteMyAccount();
      const guest = await ensureGuestSession("en");
      setUser(guest);
      setMessage("All account data and checks have been permanently deleted.");
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to delete account"
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <h1 className="text-2xl font-semibold tracking-tight text-zinc-950 sm:text-3xl">
        Account &amp; Privacy Controls
      </h1>
      <p className="mt-1.5 text-sm text-zinc-600">
        Upgrade your guest session to keep history across devices, or delete your
        data permanently.
      </p>

      {!isOnline ? (
        <div className="mt-6 flex items-center gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <WifiOff className="h-4 w-4 shrink-0" />
          <span>You are offline. Reconnect to manage your account or delete data.</span>
        </div>
      ) : null}

      {error ? (
        <div
          role="alert"
          className="mt-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900"
        >
          {error}
        </div>
      ) : null}

      {message ? (
        <div className="mt-6 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
          {message}
        </div>
      ) : null}

      <div className="mt-8 space-y-6">
        <section className="rounded-2xl border border-zinc-200 bg-white p-6">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-zinc-950">
            <UserCheck className="h-4 w-4 text-zinc-600" />
            Current Session
          </h2>
          {loading ? (
            <div className="mt-4 h-12 animate-pulse rounded-xl bg-zinc-100" />
          ) : user ? (
            <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
              <div className="rounded-xl border border-zinc-100 bg-zinc-50 p-3">
                <dt className="text-xs text-zinc-500">Status</dt>
                <dd className="mt-0.5 font-medium text-zinc-900">
                  {user.is_guest ? "Guest Session" : "Registered Account"}
                </dd>
              </div>
              <div className="rounded-xl border border-zinc-100 bg-zinc-50 p-3">
                <dt className="text-xs text-zinc-500">Email</dt>
                <dd className="mt-0.5 font-medium text-zinc-900">
                  {user.email ?? "Not linked yet"}
                </dd>
              </div>
            </dl>
          ) : null}
        </section>

        {user?.is_guest ? (
          <section className="rounded-2xl border border-zinc-200 bg-white p-6">
            <div className="flex gap-2 border-b border-zinc-100 pb-4">
              <button
                type="button"
                onClick={() => setMode("register")}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                  mode === "register"
                    ? "bg-zinc-950 text-white"
                    : "bg-zinc-100 text-zinc-700"
                }`}
              >
                Upgrade Guest Account
              </button>
              <button
                type="button"
                onClick={() => setMode("login")}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                  mode === "login"
                    ? "bg-zinc-950 text-white"
                    : "bg-zinc-100 text-zinc-700"
                }`}
              >
                Sign In to Existing
              </button>
            </div>

            <form onSubmit={handleAuthSubmit} className="mt-4 space-y-4">
              <div>
                <label
                  htmlFor="auth-email"
                  className="block text-xs font-medium text-zinc-700"
                >
                  Email address
                </label>
                <input
                  id="auth-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-zinc-200 px-3.5 py-2 text-sm outline-none focus:border-zinc-400"
                />
              </div>

              <div>
                <label
                  htmlFor="auth-password"
                  className="block text-xs font-medium text-zinc-700"
                >
                  Password (min 8 characters, with letters and digits)
                </label>
                <input
                  id="auth-password"
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-zinc-200 px-3.5 py-2 text-sm outline-none focus:border-zinc-400"
                />
              </div>

              {mode === "register" ? (
                <div>
                  <label
                    htmlFor="auth-lang"
                    className="block text-xs font-medium text-zinc-700"
                  >
                    Preferred Explanation Language
                  </label>
                  <select
                    id="auth-lang"
                    value={language}
                    onChange={(e) =>
                      setLanguage(e.target.value as LanguageCode)
                    }
                    className="mt-1 w-full rounded-xl border border-zinc-200 bg-white px-3.5 py-2 text-sm outline-none focus:border-zinc-400"
                  >
                    <option value="en">English</option>
                    <option value="hi">Hindi (Devanagari)</option>
                    <option value="hinglish">Hinglish</option>
                  </select>
                </div>
              ) : null}

              <button
                type="submit"
                disabled={submitting}
                className="inline-flex h-10 items-center justify-center gap-2 rounded-xl bg-zinc-950 px-5 text-sm font-semibold text-white hover:bg-zinc-800 disabled:opacity-50"
              >
                {submitting ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : mode === "register" ? (
                  "Save Account & Keep History"
                ) : (
                  "Sign In"
                )}
              </button>
            </form>
          </section>
        ) : (
          <section className="rounded-2xl border border-zinc-200 bg-white p-6">
            <h2 className="text-sm font-semibold text-zinc-950">Session</h2>
            <p className="mt-1 text-xs text-zinc-600">
              Sign out of your registered account on this browser.
            </p>
            <button
              type="button"
              onClick={handleSignOut}
              className="mt-4 inline-flex h-9 items-center rounded-lg border border-zinc-200 px-4 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
            >
              Sign Out
            </button>
          </section>
        )}

        <section className="rounded-2xl border border-red-200 bg-red-50/40 p-6">
          <h2 className="text-sm font-semibold text-red-950">
            Delete All My Data
          </h2>
          <p className="mt-1 text-xs leading-relaxed text-red-900/80">
            Permanently deletes your user record, check summaries, findings,
            hashed indicators, and refresh tokens from PostgreSQL.
          </p>
          {confirmDelete ? (
            <div className="mt-4 flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={async () => {
                  setConfirmDelete(false);
                  await handleDeleteAccount();
                }}
                disabled={submitting || !user || !isOnline}
                className="inline-flex h-9 items-center gap-2 rounded-lg bg-red-700 px-4 text-xs font-semibold text-white hover:bg-red-800 disabled:opacity-50"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Confirm Permanent Deletion
              </button>
              <button
                type="button"
                onClick={() => setConfirmDelete(false)}
                className="inline-flex h-9 items-center rounded-lg border border-zinc-200 bg-white px-4 text-xs font-medium text-zinc-700 hover:bg-zinc-50"
              >
                Cancel
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => setConfirmDelete(true)}
              disabled={submitting || !user || !isOnline}
              className="mt-4 inline-flex h-9 items-center gap-2 rounded-lg bg-red-700 px-4 text-xs font-semibold text-white hover:bg-red-800 disabled:opacity-50"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Delete Account &amp; History
            </button>
          )}
        </section>
      </div>
    </div>
  );
}

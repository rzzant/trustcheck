"use client";

import { Loader2, Trash2, WifiOff } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { VerdictView } from "@/components/VerdictView";
import {
  deleteCheckById,
  ensureGuestSession,
  fetchCheckDetail,
  fetchCheckHistory,
} from "@/lib/api";
import type { CheckResultResponse, CheckSummaryOut } from "@/types/api";

export default function HistoryPage() {
  const [items, setItems] = useState<CheckSummaryOut[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [isOnline, setIsOnline] = useState(true);
  const [selected, setSelected] = useState<CheckResultResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadInitial = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      await ensureGuestSession("en");
      const res = await fetchCheckHistory(20);
      setItems(res.items);
      setNextCursor(res.next_cursor);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to load check history"
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setIsOnline(typeof navigator !== "undefined" ? navigator.onLine : true);
    const goOnline = () => setIsOnline(true);
    const goOffline = () => setIsOnline(false);
    window.addEventListener("online", goOnline);
    window.addEventListener("offline", goOffline);
    void loadInitial();
    return () => {
      window.removeEventListener("online", goOnline);
      window.removeEventListener("offline", goOffline);
    };
  }, [loadInitial]);

  const handleLoadMore = async () => {
    if (!nextCursor) return;
    setLoadingMore(true);
    try {
      const res = await fetchCheckHistory(20, nextCursor);
      setItems((prev) => [...prev, ...res.items]);
      setNextCursor(res.next_cursor);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load more");
    } finally {
      setLoadingMore(false);
    }
  };

  const handleInspect = async (id: string) => {
    setError(null);
    setLoadingDetail(true);
    try {
      const detail = await fetchCheckDetail(id);
      setSelected(detail);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load check");
    } finally {
      setLoadingDetail(false);
    }
  };

  const handleDelete = async (id: string) => {
    setError(null);
    setDeletingId(id);
    try {
      await deleteCheckById(id);
      setItems((prev) => prev.filter((x) => x.id !== id));
      if (selected?.id === id) setSelected(null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to delete check");
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-950 sm:text-3xl">
            Check History
          </h1>
          <p className="mt-1 text-sm text-zinc-600">
            Summaries of your past checks. Raw messages and screenshots are
            never shown or retained here.
          </p>
        </div>

        <Link
          href="/app"
          className="inline-flex h-9 items-center rounded-lg bg-zinc-950 px-4 text-xs font-semibold text-white hover:bg-zinc-800"
        >
          New Check
        </Link>
      </div>

      {!isOnline ? (
        <div className="mb-6 flex items-center gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <WifiOff className="h-4 w-4 shrink-0" />
          <span>You are offline. Reconnect to sync or delete history.</span>
        </div>
      ) : null}

      {error ? (
        <div
          role="alert"
          className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900"
        >
          <span>{error}</span>
          <button
            type="button"
            onClick={() => void loadInitial()}
            className="rounded-lg border border-red-200 bg-white px-3 py-1 text-xs font-semibold text-red-900 hover:bg-red-100"
          >
            Retry
          </button>
        </div>
      ) : null}

      {loading ? (
        <div className="space-y-3">
          <div className="h-20 animate-pulse rounded-2xl bg-zinc-200/70" />
          <div className="h-20 animate-pulse rounded-2xl bg-zinc-200/70" />
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-zinc-300 bg-white p-10 text-center">
          <p className="text-sm font-medium text-zinc-900">
            No checks recorded yet
          </p>
          <p className="mt-1 text-xs text-zinc-500">
            Run a message, URL, or screenshot check to see structured results
            here.
          </p>
          <Link
            href="/app"
            className="mt-4 inline-flex h-9 items-center rounded-lg bg-zinc-950 px-4 text-xs font-semibold text-white"
          >
            Go to Check Workspace
          </Link>
        </div>
      ) : (
        <div className="grid gap-8 lg:grid-cols-12">
          <div className="space-y-3 lg:col-span-5">
            {items.map((item) => (
              <div
                key={item.id}
                className={`flex items-center justify-between gap-3 rounded-2xl border bg-white p-4 transition-colors ${
                  selected?.id === item.id
                    ? "border-zinc-900"
                    : "border-zinc-200 hover:border-zinc-300"
                }`}
              >
                <button
                  type="button"
                  onClick={() => handleInspect(item.id)}
                  className="min-w-0 flex-1 text-left"
                >
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-zinc-900">
                      {item.verdict ?? item.status.toUpperCase()}
                    </span>
                    <span className="rounded bg-zinc-100 px-1.5 py-0.5 font-mono text-[10px] uppercase text-zinc-600">
                      {item.input_type}
                    </span>
                  </div>
                  <p className="mt-1 truncate text-xs text-zinc-600">
                    {item.headline ?? "Queued for processing"}
                  </p>
                  <p className="mt-1 text-[11px] text-zinc-400">
                    {new Date(item.created_at).toLocaleString()} ·{" "}
                    {item.finding_count} finding(s)
                  </p>
                </button>

                <button
                  type="button"
                  aria-label="Delete check"
                  disabled={deletingId === item.id}
                  onClick={() => handleDelete(item.id)}
                  className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-zinc-200 text-zinc-500 transition-colors hover:border-red-200 hover:bg-red-50 hover:text-red-700 disabled:opacity-50"
                >
                  {deletingId === item.id ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Trash2 className="h-4 w-4" />
                  )}
                </button>
              </div>
            ))}

            {nextCursor ? (
              <button
                type="button"
                onClick={handleLoadMore}
                disabled={loadingMore}
                className="inline-flex h-10 w-full items-center justify-center gap-2 rounded-xl border border-zinc-200 bg-white text-xs font-semibold text-zinc-700 hover:bg-zinc-50"
              >
                {loadingMore ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  "Load older checks"
                )}
              </button>
            ) : null}
          </div>

          <div className="lg:col-span-7">
            {loadingDetail ? (
              <div className="space-y-4 rounded-2xl border border-zinc-200 bg-white p-6">
                <div className="h-6 w-36 animate-pulse rounded-full bg-zinc-200" />
                <div className="h-6 w-3/4 animate-pulse rounded bg-zinc-200" />
                <div className="h-24 animate-pulse rounded-xl bg-zinc-100" />
              </div>
            ) : selected ? (
              <VerdictView result={selected} />
            ) : (
              <div className="rounded-2xl border border-dashed border-zinc-300 bg-white p-10 text-center text-xs text-zinc-500">
                Select any check on the left to inspect its findings, next
                steps, and audit trail.
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

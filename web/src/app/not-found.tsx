import Link from "next/link";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-xl px-4 py-20 text-center">
      <p className="font-mono text-xs font-semibold text-zinc-400">404</p>
      <h1 className="mt-2 text-2xl font-semibold text-zinc-950">
        Page not found
      </h1>
      <p className="mt-2 text-sm text-zinc-600">
        The page you requested does not exist.
      </p>
      <Link
        href="/app"
        className="mt-6 inline-flex h-10 items-center rounded-xl bg-zinc-950 px-5 text-xs font-semibold text-white"
      >
        Open Check Workspace
      </Link>
    </div>
  );
}

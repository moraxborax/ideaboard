"use client";

import Link from "next/link";
import { Sparkles } from "lucide-react";

interface AuthShellProps {
  title: string;
  subtitle: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
}

export function AuthShell({ title, subtitle, children, footer }: AuthShellProps) {
  const isDev = process.env.NODE_ENV === "development";

  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center overflow-hidden bg-[#070b14] px-4 py-12">
      {/* Subtle coordinate dot backdrop */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 opacity-35"
        style={{
          backgroundImage:
            "radial-gradient(rgba(148, 163, 184, 0.25) 1px, transparent 1px)",
          backgroundSize: "28px 28px",
        }}
      />

      <div className="relative z-10 w-full max-w-md">
        <Link
          href="/"
          className="mb-8 inline-flex items-center gap-2.5 text-slate-100 transition-opacity hover:opacity-85 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-sky-400"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-sky-400/30 bg-sky-500/10 text-sky-400">
            <Sparkles className="h-4.5 w-4.5" strokeWidth={1.75} />
          </span>
          <span className="text-lg font-semibold tracking-tight">Ideaboard</span>
        </Link>

        <div className="rounded-2xl border border-slate-800/90 bg-[#0e1525] p-7 shadow-[0_20px_50px_rgba(0,0,0,0.55)]">
          <h1 className="text-2xl font-semibold tracking-tight text-slate-100">{title}</h1>
          <p className="mt-1.5 text-sm leading-relaxed text-slate-400">{subtitle}</p>

          <div className="mt-6">{children}</div>

          {footer && (
            <div className="mt-6 border-t border-slate-800/80 pt-5 text-sm text-slate-400">
              {footer}
            </div>
          )}
        </div>

        {isDev && (
          <p className="mt-5 text-center text-xs text-slate-500">
            Local dev email inbox:{" "}
            <a
              href="http://localhost:8025"
              target="_blank"
              rel="noreferrer"
              className="font-mono text-sky-400 underline underline-offset-4 hover:text-sky-300"
            >
              localhost:8025 (Mailpit)
            </a>
          </p>
        )}
      </div>
    </div>
  );
}

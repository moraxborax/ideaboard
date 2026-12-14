"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Loader2, LogIn } from "lucide-react";

import { AuthShell } from "@/components/AuthShell";
import { ApiError, authApi } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [needsVerify, setNeedsVerify] = useState(false);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setNeedsVerify(false);
    setLoading(true);
    try {
      await authApi.login({ email, password });
      router.push("/board");
      router.refresh();
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
        if (err.status === 403) {
          setNeedsVerify(true);
        }
      } else {
        setError("Could not reach the server. Check that the backend is running.");
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthShell
      title="Sign in to Ideaboard"
      subtitle="Enter your email and password to open the constellation whiteboard."
      footer={
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span>
            New here?{" "}
            <Link
              href="/signup"
              className="font-medium text-sky-400 hover:text-sky-300 underline underline-offset-4"
            >
              Create an account
            </Link>
          </span>
          <Link
            href="/forgot-password"
            className="text-slate-400 hover:text-slate-200 underline underline-offset-4"
          >
            Forgot password?
          </Link>
        </div>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div
            role="alert"
            className="rounded-lg border border-rose-500/40 bg-rose-950/40 px-3.5 py-2.5 text-sm text-rose-200"
          >
            <p>{error}</p>
            {needsVerify && (
              <Link
                href={`/verify?email=${encodeURIComponent(email)}`}
                className="mt-1.5 inline-block font-medium text-sky-300 underline underline-offset-4"
              >
                Verify your email with OTP
              </Link>
            )}
          </div>
        )}

        <div>
          <label htmlFor="email" className="block text-sm font-medium text-slate-200">
            Email
          </label>
          <input
            id="email"
            type="email"
            required
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            className="mt-1.5 w-full rounded-lg border border-slate-700/80 bg-[#070b14] px-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-500 focus:border-sky-400 focus:outline-none"
          />
        </div>

        <div>
          <label htmlFor="password" className="block text-sm font-medium text-slate-200">
            Password
          </label>
          <input
            id="password"
            type="password"
            required
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Your password"
            className="mt-1.5 w-full rounded-lg border border-slate-700/80 bg-[#070b14] px-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-500 focus:border-sky-400 focus:outline-none"
          />
        </div>

        <button
          type="submit"
          disabled={loading}
          className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-sky-500 px-4 py-2.5 text-sm font-semibold text-slate-950 transition-colors hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {loading ? (
            <Loader2 className="h-4 w-4 animate-spin" strokeWidth={2} />
          ) : (
            <LogIn className="h-4 w-4" strokeWidth={2} />
          )}
          {loading ? "Signing in..." : "Sign in"}
        </button>
      </form>
    </AuthShell>
  );
}

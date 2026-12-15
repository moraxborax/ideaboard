"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";

import { AuthShell } from "@/components/AuthShell";

const ERROR_MESSAGES: Record<string, string> = {
  github_denied: "GitHub authorization was cancelled. Click below to try again.",
  invalid_state: "Your sign-in session expired or did not match. Please try again.",
  oauth_unconfigured:
    "GitHub OAuth is not configured on the server yet (missing GITHUB_CLIENT_ID / GITHUB_CLIENT_SECRET).",
  github_exchange_failed:
    "Could not complete sign-in with GitHub. Check your OAuth app credentials and callback URL, then retry.",
};

function LoginContent() {
  const params = useSearchParams();
  const errorKey = params.get("error");
  const errorMessage = errorKey
    ? ERROR_MESSAGES[errorKey] || "Sign-in failed. Please try again."
    : null;

  return (
    <AuthShell
      title="Sign in to Ideaboard"
      subtitle="Connect with GitHub to place your thoughts on the whiteboard and discover complementary thinkers."
      footer={
        <p className="text-xs leading-relaxed text-slate-400">
          Your GitHub profile name and avatar identify your stars on the shared constellation map.
        </p>
      }
    >
      <div className="space-y-4">
        {errorMessage && (
          <div
            role="alert"
            className="rounded-lg border border-rose-500/40 bg-rose-950/40 px-3.5 py-2.5 text-sm text-rose-200"
          >
            {errorMessage}
          </div>
        )}

        <a
          href="/api/auth/github/login"
          className="inline-flex w-full items-center justify-center gap-2.5 rounded-lg bg-slate-100 px-4 py-3 text-sm font-semibold text-slate-950 transition-colors hover:bg-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-400"
        >
          <svg
            aria-hidden="true"
            viewBox="0 0 24 24"
            className="h-4.5 w-4.5 fill-current"
          >
            <path d="M12 0C5.37 0 0 5.37 0 12c0 5.31 3.435 9.795 8.205 11.385.6.105.825-.255.825-.57 0-.285-.015-1.23-.015-2.235-3.015.555-3.795-.735-4.035-1.41-.135-.345-.72-1.41-1.23-1.695-.42-.225-1.02-.78-.015-.795.945-.015 1.62.87 1.845 1.23 1.08 1.815 2.805 1.305 3.495.99.105-.78.42-1.305.765-1.605-2.67-.3-5.46-1.335-5.46-5.925 0-1.305.465-2.385 1.23-3.225-.12-.3-.54-1.53.12-3.18 0 0 1.005-.315 3.3 1.23.96-.27 1.98-.405 3-.405s2.04.135 3 .405c2.295-1.56 3.3-1.23 3.3-1.23.66 1.65.24 2.88.12 3.18.765.84 1.23 1.905 1.23 3.225 0 4.605-2.805 5.625-5.475 5.925.435.375.81 1.095.81 2.22 0 1.605-.015 2.895-.015 3.3 0 .315.225.69.825.57A12.02 12.02 0 0 0 24 12c0-6.63-5.37-12-12-12Z" />
          </svg>
          Continue with GitHub
        </a>
      </div>
    </AuthShell>
  );
}

export default function LoginPage() {
  return (
    <Suspense>
      <LoginContent />
    </Suspense>
  );
}

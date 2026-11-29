"use client";

import { authClient } from "@/lib/auth/client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useEffect, useState } from "react";

interface AuthFormProps {
  mode: "sign-in" | "sign-up";
  authConfigured: boolean;
}

export function AuthForm({ mode, authConfigured }: AuthFormProps) {
  const router = useRouter();
  const isSignUp = mode === "sign-up";

  const [name, setName] = useState<string>("");
  const [email, setEmail] = useState<string>("");
  const [password, setPassword] = useState<string>("");
  const [pending, setPending] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [sessionEmail, setSessionEmail] = useState<string | null>(null);

  useEffect(() => {
    if (!authConfigured) {
      return;
    }
    void authClient
      .getSession()
      .then((res) => {
        setSessionEmail(res.data?.user?.email ?? null);
      })
      .catch(() => {
        setSessionEmail(null);
      });
  }, [authConfigured]);

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!authConfigured) {
      setErrorMsg("Neon Auth is disabled in Zero-Key Sandbox mode.");
      return;
    }
    setPending(true);
    setErrorMsg(null);
    try {
      if (isSignUp) {
        const { error } = await authClient.signUp.email({
          email,
          password,
          name: name.trim() || email.split("@")[0] || "VeriGreen User",
        });
        if (error) {
          setErrorMsg(error.message ?? "Sign up failed.");
          return;
        }
      } else {
        const { error } = await authClient.signIn.email({
          email,
          password,
        });
        if (error) {
          setErrorMsg(error.message ?? "Invalid email or password.");
          return;
        }
      }
      router.push("/account");
      router.refresh();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Authentication request failed.");
    } finally {
      setPending(false);
    }
  }

  async function handleSignOut() {
    setPending(true);
    setErrorMsg(null);
    try {
      await authClient.signOut();
      setSessionEmail(null);
      router.refresh();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Sign out failed.");
    } finally {
      setPending(false);
    }
  }

  if (!authConfigured) {
    return (
      <div className="mx-auto max-w-md space-y-4 rounded-xl border border-vg-border-200 bg-white p-6 shadow-sm">
        <p className="text-xs font-semibold tracking-wide text-vg-emerald-700 uppercase">
          Zero-Key Hackathon Mode Active (ADR-006)
        </p>
        <h1 className="text-xl font-bold text-vg-forest-950">Pilot Authentication Disabled</h1>
        <p className="text-xs text-vg-ink-600">
          NEON_AUTH_BASE_URL and NEON_AUTH_COOKIE_SECRET are not set in this environment. Judges can
          evaluate the full split-screen workbench and four replay scenarios without signing in.
        </p>
        <Link
          href="/"
          className="inline-block rounded-md bg-vg-emerald-700 px-3 py-2 text-xs font-semibold text-white hover:bg-vg-forest-900"
        >
          Return to Workbench
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-md space-y-6 rounded-xl border border-vg-border-200 bg-white p-6 shadow-sm">
      <div className="space-y-1">
        <p className="text-xs font-semibold tracking-wide text-vg-emerald-700 uppercase">
          Neon Managed Better Auth (ADR-009)
        </p>
        <h1 className="text-xl font-bold text-vg-forest-950">
          {isSignUp ? "Create Pilot Account" : "Sign In to Pilot Workbench"}
        </h1>
        <p className="text-xs text-vg-ink-600">
          Zero-key hackathon replays remain open on the home screen. Sign in to access tenant
          sessions and authenticated database checks.
        </p>
      </div>

      {sessionEmail ? (
        <div className="space-y-4 rounded-lg border border-vg-emerald-500/40 bg-vg-surface-50 p-4">
          <p className="text-sm text-vg-forest-950">
            Signed in as <span className="font-mono font-semibold">{sessionEmail}</span>
          </p>
          {errorMsg && (
            <p className="rounded-md border border-vg-danger-600/30 bg-red-50 px-3 py-2 text-xs text-vg-danger-600">
              {errorMsg}
            </p>
          )}
          <div className="flex items-center gap-3">
            <Link
              href="/account"
              className="rounded-md bg-vg-emerald-700 px-3 py-2 text-xs font-semibold text-white hover:bg-vg-forest-900"
            >
              Open Account View
            </Link>
            <button
              type="button"
              disabled={pending}
              onClick={() => void handleSignOut()}
              className="rounded-md border border-vg-border-200 bg-white px-3 py-2 text-xs font-semibold text-vg-ink-700 hover:bg-vg-surface-50"
            >
              Sign Out
            </button>
          </div>
        </div>
      ) : (
        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
          {isSignUp && (
            <label className="block space-y-1">
              <span className="text-xs font-medium text-vg-ink-700">Full Name</span>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Adaobi Okafor"
                className="w-full rounded-md border border-vg-border-200 px-3 py-2 text-sm text-vg-ink-900"
              />
            </label>
          )}
          <label className="block space-y-1">
            <span className="text-xs font-medium text-vg-ink-700">Email</span>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="officer@bank.example"
              className="w-full rounded-md border border-vg-border-200 px-3 py-2 text-sm text-vg-ink-900"
            />
          </label>
          <label className="block space-y-1">
            <span className="text-xs font-medium text-vg-ink-700">Password</span>
            <input
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Minimum 8 characters"
              className="w-full rounded-md border border-vg-border-200 px-3 py-2 text-sm text-vg-ink-900"
            />
          </label>

          {errorMsg && (
            <p className="rounded-md border border-vg-danger-600/30 bg-red-50 px-3 py-2 text-xs text-vg-danger-600">
              {errorMsg}
            </p>
          )}

          <button
            type="submit"
            disabled={pending}
            className="w-full rounded-md bg-vg-emerald-700 px-4 py-2 text-sm font-semibold text-white transition hover:bg-vg-forest-900 disabled:opacity-60"
          >
            {pending ? "Processing..." : isSignUp ? "Create Account" : "Sign In"}
          </button>

          <p className="text-center text-xs text-vg-ink-600">
            {isSignUp ? "Already registered?" : "Need a pilot account?"}{" "}
            <Link
              href={isSignUp ? "/auth/sign-in" : "/auth/sign-up"}
              className="font-semibold text-vg-emerald-700 underline"
            >
              {isSignUp ? "Sign in" : "Create account"}
            </Link>
          </p>
        </form>
      )}
    </div>
  );
}

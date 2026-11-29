"use client";

import { authClient } from "@/lib/auth/client";
import { LogOut } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

export function SignOutButton() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  async function handleSignOut() {
    setBusy(true);
    setErrorMsg(null);
    try {
      await authClient.signOut();
      router.push("/auth/sign-in");
      router.refresh();
    } catch {
      setErrorMsg("Unable to sign out right now. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-1.5">
      <button
        type="button"
        disabled={busy}
        onClick={() => void handleSignOut()}
        className="inline-flex items-center gap-1.5 rounded-md border border-vg-border-200 bg-white px-3 py-1.5 text-xs font-semibold text-vg-ink-900 hover:border-vg-danger-600 hover:text-vg-danger-600 disabled:opacity-50"
      >
        <LogOut className="h-3.5 w-3.5" />
        <span>{busy ? "Signing Out..." : "Sign Out"}</span>
      </button>
      {errorMsg ? <p className="text-[11px] text-vg-danger-600">{errorMsg}</p> : null}
    </div>
  );
}

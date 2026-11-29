"use client";

import { RuntimeStatusProvider, useRuntimeStatus } from "@/components/RuntimeStatusProvider";
import { API_BASE } from "@/lib/api";
import { RefreshCw, Wifi, WifiOff } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { type ReactNode, useEffect, useRef, useState } from "react";

const NAV_LINKS = [
  { href: "/", label: "Command Split-Screen" },
  { href: "/simulator", label: "Policy Simulator" },
  { href: "/trace", label: "SHA-256 Trace & Tamper" },
  { href: "/ontology", label: "Certified Ledger SQL" },
  { href: "/use-cases", label: "Use Cases" },
  { href: "/account", label: "Pilot Account" },
] as const;

function ConnectionStatusBadge() {
  const { connectionState, apiStatus, neonHealth, lastCheckedIso, recheck } = useRuntimeStatus();
  const [open, setOpen] = useState(false);
  const popoverRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!open) return;
    function handleKeyDown(evt: KeyboardEvent) {
      if (evt.key === "Escape") setOpen(false);
    }
    function handlePointerDown(evt: MouseEvent) {
      if (popoverRef.current && !popoverRef.current.contains(evt.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("keydown", handleKeyDown);
    document.addEventListener("mousedown", handlePointerDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("mousedown", handlePointerDown);
    };
  }, [open]);

  const neonConnected = Boolean(neonHealth?.postgres.connected);
  const pillStyle =
    connectionState === "online"
      ? "border-vg-emerald-500/50 bg-vg-forest-900 text-vg-emerald-500"
      : connectionState === "offline"
        ? "border-vg-amber-500/60 bg-vg-amber-500/15 text-vg-amber-500"
        : "border-white/25 bg-vg-forest-900 text-white/80";

  const label =
    connectionState === "online"
      ? neonConnected
        ? "Online: FastAPI + Neon"
        : "Online: FastAPI Edge"
      : connectionState === "offline"
        ? "Offline: Browser Parity"
        : "Checking Backend...";

  return (
    <div ref={popoverRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        className={`inline-flex items-center gap-2 rounded border px-2.5 py-1 font-mono text-[11px] font-semibold transition ${pillStyle}`}
      >
        {connectionState === "offline" ? (
          <WifiOff className="h-3.5 w-3.5 shrink-0" />
        ) : (
          <Wifi className="h-3.5 w-3.5 shrink-0" />
        )}
        <span>{label}</span>
      </button>

      {open ? (
        <div className="absolute right-0 z-50 mt-2 w-80 rounded-lg border border-vg-border-200 bg-white p-3.5 text-xs text-vg-ink-900 shadow-lg">
          <div className="flex items-center justify-between gap-2">
            <span className="font-display font-bold text-vg-forest-950">
              Runtime Mode Diagnostics
            </span>
            <button
              type="button"
              onClick={() => void recheck()}
              className="inline-flex items-center gap-1 rounded border border-vg-border-200 bg-vg-surface-50 px-2 py-0.5 font-mono text-[11px] font-semibold text-vg-emerald-700 hover:border-vg-emerald-700"
            >
              <RefreshCw className="h-3 w-3" />
              <span>Recheck</span>
            </button>
          </div>
          <dl className="mt-2.5 space-y-1.5 font-mono text-[11px] text-vg-ink-600">
            <div className="flex justify-between gap-2">
              <dt>API Edge:</dt>
              <dd className="truncate font-semibold text-vg-ink-900">
                {connectionState === "online" ? "Connected" : "Unreachable (Fallback)"}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt>API Base:</dt>
              <dd className="truncate text-vg-ink-900">{API_BASE}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt>ML Engine:</dt>
              <dd className="font-semibold text-vg-ink-900">
                {apiStatus?.ml_mode ?? "browser_deterministic"}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt>REA Ledger:</dt>
              <dd className="font-semibold text-vg-ink-900">
                {apiStatus
                  ? `${apiStatus.storage_mode} (${apiStatus.rea_event_count} events)`
                  : "offline_signed_replay"}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt>Ontology SQL:</dt>
              <dd className="font-semibold text-vg-ink-900">
                {apiStatus?.ontology_mode ?? "231_sovereign_snapshot"}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt>Neon Postgres:</dt>
              <dd className="font-semibold text-vg-ink-900">
                {neonHealth?.postgres.connected
                  ? `Connected (${neonHealth.postgres.sovereignCount ?? 0} rows${neonHealth.postgres.pgvectorEnabled ? ", pgvector" : ""})`
                  : neonHealth?.postgres.configured
                    ? "Configured (unreachable)"
                    : "Unset on web host"}
              </dd>
            </div>
            {lastCheckedIso ? (
              <div className="border-t border-vg-border-200 pt-1 text-[10px] text-vg-ink-600">
                Checked: {new Date(lastCheckedIso).toLocaleTimeString()}
              </div>
            ) : null}
          </dl>
        </div>
      ) : null}
    </div>
  );
}

function OfflineModeStrip() {
  const { connectionState, recheck } = useRuntimeStatus();
  if (connectionState !== "offline") return null;

  return (
    <div className="border-b border-vg-amber-500/40 bg-vg-amber-100 px-4 py-2 text-xs text-vg-ink-900">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
        <p>
          <span className="font-semibold text-vg-forest-950">Offline Browser Parity Active: </span>
          FastAPI backend (<span className="font-mono">{API_BASE}</span>) is unreachable. Quadrants,
          Policy Simulator, Certified SQL, and Underwriting are running deterministically over the
          governed 231-sovereign Gold snapshot.
        </p>
        <button
          type="button"
          onClick={() => void recheck()}
          className="inline-flex items-center gap-1 rounded border border-vg-amber-500 bg-white px-2.5 py-1 font-mono text-[11px] font-semibold text-vg-forest-950 hover:bg-vg-surface-50"
        >
          <RefreshCw className="h-3 w-3" />
          <span>Retry Live API</span>
        </button>
      </div>
    </div>
  );
}

function AppShellInner({ children }: Readonly<{ children: ReactNode }>) {
  const pathname = usePathname();

  return (
    <div className="min-h-screen bg-vg-surface-50 text-vg-ink-900">
      <header className="border-b border-vg-forest-900 bg-vg-forest-950 text-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-4">
            <Link href="/" className="flex items-center gap-3">
              <Image
                src="/brand/verigreen-logo-dark.jpg"
                alt="VeriGreen institutional logo"
                width={156}
                height={84}
                className="h-9 w-auto rounded"
                priority
              />
            </Link>
            <div className="hidden border-l border-white/15 pl-4 xl:block">
              <p className="text-xs font-medium tracking-wide text-vg-emerald-500 uppercase">
                10Alytics Hackathon 2026 | Track 2 &amp; UN SDG 12
              </p>
              <p className="text-xs text-white/75">
                Zero-Key Dual-Surface Inclusive Green Underwriting
              </p>
            </div>
          </div>

          <nav aria-label="Primary navigation" className="flex flex-wrap items-center gap-1.5">
            {NAV_LINKS.map((item) => {
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={`rounded-md px-2.5 py-1.5 text-xs font-semibold transition ${
                    active
                      ? "bg-vg-emerald-700 text-white"
                      : "text-white/80 hover:bg-vg-forest-900 hover:text-white"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>

          <ConnectionStatusBadge />
        </div>
      </header>

      <OfflineModeStrip />

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">{children}</main>

      <footer className="mt-10 border-t border-vg-border-200 bg-white px-6 py-4 text-xs text-vg-ink-600">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
          <span>
            VeriGreen Operating System | Authors: Gabriel Okundaye, David Somenu, Nurudeen Akosile
          </span>
          <span>Formal Policy Gate: Z3 SMT | Ledger Integrity: Append-Only SHA-256 REA</span>
        </div>
      </footer>
    </div>
  );
}

export function AppShell({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <RuntimeStatusProvider>
      <AppShellInner>{children}</AppShellInner>
    </RuntimeStatusProvider>
  );
}

"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

const NAV_LINKS = [
  { href: "/", label: "Command Split-Screen" },
  { href: "/simulator", label: "Policy Simulator" },
  { href: "/trace", label: "SHA-256 Trace & Tamper" },
  { href: "/ontology", label: "Certified Ledger SQL" },
  { href: "/account", label: "Pilot Account" },
] as const;

export function AppShell({ children }: Readonly<{ children: ReactNode }>) {
  const pathname = usePathname();

  return (
    <div className="min-h-screen bg-vg-surface-50 text-vg-ink-900">
      <header className="border-b border-vg-forest-900 bg-vg-forest-950 text-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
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
            <div className="hidden border-l border-white/15 pl-4 sm:block">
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
                  className={`rounded-md px-3 py-1.5 text-xs font-semibold transition ${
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

          <div className="hidden items-center gap-2 rounded border border-vg-emerald-500/40 bg-vg-forest-900 px-2.5 py-1 font-mono text-[11px] text-vg-emerald-500 tabular-nums-strict lg:flex">
            <Image
              src="/brand/verigreen-mark-hex.jpg"
              alt="VeriGreen Z3 and SHA-256 verification seal"
              width={20}
              height={20}
              className="h-4 w-4 rounded-sm object-cover"
            />
            <span>Z3 SAT + SHA-256 Verified</span>
          </div>
        </div>
      </header>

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

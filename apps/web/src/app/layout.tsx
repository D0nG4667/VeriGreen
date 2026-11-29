import { AppShell } from "@/components/AppShell";
import type { Metadata } from "next";
import type { ReactNode } from "react";
import "../styles/globals.css";

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_APP_URL ?? "http://localhost:3000"),
  title: "VeriGreen | Proof-Verified Green Working Capital",
  description:
    "Verified Resource Efficiency. Unlocked Inclusive Capital. Built by Gabriel Okundaye, David Somenu, and Nurudeen Akosile for 10Alytics Global Hackathon 2026.",
  icons: {
    icon: "/brand/verigreen-mark-hex.jpg",
  },
  openGraph: {
    title: "VeriGreen | Verified Resource Efficiency. Unlocked Inclusive Capital.",
    description:
      "Dual-axis ML + SHAP, Adversarial Skeptic, Z3 SMT covenant proofs, and immutable SHA-256 REA ledger.",
    images: [{ url: "/brand/verigreen-hero-banner.jpg" }],
  },
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-vg-surface-50 font-sans text-vg-ink-900 antialiased">
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}

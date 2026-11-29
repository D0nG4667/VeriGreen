import { AppShell } from "@/components/AppShell";
import type { Metadata } from "next";
import type { ReactNode } from "react";
import "../styles/globals.css";

export const metadata: Metadata = {
  title: "VeriGreen | Verified Inclusive Green Credit & SDG 12 OS",
  description:
    "Formally verified financial inclusion and UN SDG 12 green underwriting platform with Z3 covenant proofs and SHA-256 REA audit trails.",
  authors: [{ name: "Gabriel Okundaye" }],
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

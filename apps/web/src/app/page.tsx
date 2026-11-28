import Image from "next/image";

const CAPABILITIES = [
  {
    title: "Citizen & MSME Edge Scanner",
    detail:
      "Proof-first utility bill capture, voice query support, and instant Z3-backed credit offers.",
    accent: "border-l-vg-amber-500",
  },
  {
    title: "Adversarial Skeptic & Z3 Gate",
    detail:
      "Deterministic forensic bill rules, duplicate hash detection, and formal SAT/UNSAT covenant cores.",
    accent: "border-l-vg-emerald-700",
  },
  {
    title: "REA SHA-256 Audit Ledger",
    detail:
      "Append-only PostgreSQL + pgvector resource tracking with live cryptographic tamper verification.",
    accent: "border-l-vg-emerald-500",
  },
] as const;

export default function HomePage() {
  return (
    <main className="mx-auto max-w-6xl px-6 py-8">
      <header className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-vg-border-200 bg-vg-forest-950 px-6 py-4 text-white">
        <div className="flex items-center gap-4">
          <Image
            src="/brand/verigreen-logo-dark.jpg"
            alt="VeriGreen brand lockup"
            width={180}
            height={100}
            className="h-10 w-auto rounded"
            priority
          />
          <span className="border-l border-white/20 pl-4 text-xs tracking-wide text-vg-emerald-500 uppercase">
            10Alytics Hackathon 2026 | Track 2 &amp; UN SDG 12
          </span>
        </div>
        <div className="flex items-center gap-2 rounded border border-vg-emerald-500/40 bg-vg-forest-900 px-3 py-1.5 font-mono text-xs text-vg-emerald-500 tabular-nums-strict">
          <Image
            src="/brand/verigreen-mark-hex.jpg"
            alt="VeriGreen audit seal"
            width={24}
            height={24}
            className="h-5 w-5 rounded-sm object-cover"
          />
          <span>Z3 Formal Gate + SHA-256 Ready</span>
        </div>
      </header>

      <section className="mt-6 grid gap-6 lg:grid-cols-12">
        <div className="rounded-lg border border-vg-border-200 bg-white p-6 lg:col-span-5">
          <p className="font-mono text-xs font-semibold tracking-wider text-vg-emerald-700 uppercase">
            Phase 0 Scaffold Active
          </p>
          <h1 className="mt-2 font-display text-2xl font-bold tracking-tight text-vg-forest-950">
            Verified Resource Efficiency. Unlocked Inclusive Capital.
          </h1>
          <p className="mt-3 text-sm leading-relaxed text-vg-ink-600">
            Split-screen Citizen/MSME Edge Scanner and Bank/Regulator Command Center. Zero login
            required.
          </p>
          <div className="mt-5 space-y-3">
            {CAPABILITIES.map((item) => (
              <div
                key={item.title}
                className={`rounded border border-vg-border-200 border-l-4 ${item.accent} bg-vg-surface-50 p-3`}
              >
                <h2 className="text-sm font-semibold text-vg-ink-900">{item.title}</h2>
                <p className="mt-1 text-xs text-vg-ink-600">{item.detail}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="overflow-hidden rounded-lg border border-vg-border-200 bg-vg-forest-950 lg:col-span-7">
          <Image
            src="/brand/verigreen-hero-banner.jpg"
            alt="VeriGreen regional telemetry and 4-quadrant green capital banner"
            width={1376}
            height={768}
            className="h-auto w-full object-cover"
            priority
          />
          <div className="border-t border-white/10 px-5 py-3 text-xs text-white/80">
            Author: Gabriel Okundaye | Split-Screen UI, 4-Quadrant Map, and Zero-Key Replay arriving
            in Phase 5.
          </div>
        </div>
      </section>
    </main>
  );
}

"use client";

import {
  USER_STORY_CATEGORIES,
  type UserStoryCategory,
  VERIGREEN_USER_STORIES,
} from "@/lib/user-stories";
import { ArrowRight, CheckCircle2, Compass, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

export default function UseCasesPage() {
  const [selectedCategory, setSelectedCategory] = useState<"All" | UserStoryCategory>("All");

  const visibleStories =
    selectedCategory === "All"
      ? VERIGREEN_USER_STORIES
      : VERIGREEN_USER_STORIES.filter((story) => story.category === selectedCategory);

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-vg-border-200 bg-vg-forest-950 p-6 text-white">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-3xl">
            <p className="font-mono text-xs font-semibold tracking-wider text-vg-emerald-500 uppercase">
              Product Blueprint | 10 End-to-End User Journeys
            </p>
            <h1 className="mt-1 font-display text-2xl font-bold sm:text-3xl">
              What VeriGreen Solves &amp; How Every Stakeholder Uses It
            </h1>
            <p className="mt-2 text-sm text-white/80">
              VeriGreen bridges the inclusive green finance gap for UN SDG 12 by pairing a walk-up
              MSME proof &amp; voice scanner with a bank-grade underwriting engine: dual-axis ML +
              SHAP, deterministic Adversarial Skeptic fraud checks, Z3 formal covenant proofs,
              Certified Ledger SQL, and an append-only SHA-256 REA audit trail.
            </p>
          </div>
          <div className="rounded-lg border border-vg-emerald-500/40 bg-vg-forest-900 px-4 py-3 font-mono text-xs">
            <p className="text-vg-emerald-500">10 Real-World Journeys</p>
            <p className="mt-1 text-white/80">4 Stakeholder Groups</p>
            <p className="mt-1 text-white/80">Zero API Keys Needed</p>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap gap-2">
          {USER_STORY_CATEGORIES.map((category) => {
            const active = selectedCategory === category;
            const count =
              category === "All"
                ? VERIGREEN_USER_STORIES.length
                : VERIGREEN_USER_STORIES.filter((s) => s.category === category).length;
            return (
              <button
                key={category}
                type="button"
                onClick={() => setSelectedCategory(category)}
                className={`rounded-md border px-3 py-1.5 text-xs font-semibold transition ${
                  active
                    ? "border-vg-amber-500 bg-vg-amber-500 text-vg-forest-950"
                    : "border-white/20 bg-vg-forest-900 text-white/85 hover:border-vg-emerald-500"
                }`}
              >
                {category} ({count})
              </button>
            );
          })}
        </div>
      </section>

      <div className="grid gap-5 lg:grid-cols-2">
        {visibleStories.map((story) => (
          <article
            key={story.id}
            className="flex flex-col justify-between rounded-xl border border-vg-border-200 bg-white p-5 shadow-xs"
          >
            <div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 rounded bg-vg-forest-950 px-2.5 py-0.5 font-mono text-xs font-bold text-vg-amber-500">
                  <span>STORY {story.number}</span>
                </span>
                <span className="rounded border border-vg-emerald-700/30 bg-vg-surface-50 px-2.5 py-0.5 font-mono text-[11px] font-semibold text-vg-emerald-700">
                  {story.category}
                </span>
              </div>

              <h2 className="mt-3 font-display text-lg font-bold text-vg-forest-950">
                {story.title}
              </h2>
              <p className="mt-1 text-xs font-semibold text-vg-emerald-700">{story.persona}</p>
              <p className="mt-1.5 text-xs text-vg-ink-600">{story.marketContext}</p>

              <div className="mt-3 rounded-md border border-vg-border-200 bg-vg-amber-100/70 p-3 text-xs">
                <p className="font-semibold text-vg-forest-950">Problem Solved</p>
                <p className="mt-0.5 text-vg-ink-900">{story.problemSolved}</p>
              </div>

              <div className="mt-4">
                <p className="flex items-center gap-1.5 text-xs font-semibold text-vg-ink-600 uppercase">
                  <Compass className="h-3.5 w-3.5 text-vg-emerald-700" />
                  <span>End-to-End Web Journey</span>
                </p>
                <ol className="mt-2 space-y-1.5 text-xs text-vg-ink-900">
                  {story.steps.map((step, idx) => (
                    <li key={`${story.id}-step-${idx}`} className="flex gap-2">
                      <span className="font-mono font-bold text-vg-emerald-700">{idx + 1}.</span>
                      <span>{step}</span>
                    </li>
                  ))}
                </ol>
              </div>

              <div className="mt-4 border-t border-vg-border-200 pt-3">
                <p className="flex items-center gap-1.5 text-xs font-semibold text-vg-ink-600 uppercase">
                  <ShieldCheck className="h-3.5 w-3.5 text-vg-emerald-700" />
                  <span>Verified Proof Outputs</span>
                </p>
                <ul className="mt-2 space-y-1 text-xs text-vg-ink-700">
                  {story.verifiedOutputs.map((output) => (
                    <li key={output} className="flex items-start gap-1.5">
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-vg-emerald-700" />
                      <span>{output}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>

            <div className="mt-5 border-t border-vg-border-200 pt-3">
              <Link
                href={story.ctaHref}
                className="inline-flex items-center gap-1.5 rounded-md bg-vg-emerald-700 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-vg-forest-900"
              >
                <span>{story.ctaLabel}</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}

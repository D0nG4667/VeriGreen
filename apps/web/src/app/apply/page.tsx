"use client";

import { EdgeScanner } from "@/components/EdgeScanner";
import { OnboardingCarousel } from "@/components/OnboardingCarousel";
import { getQuadrants } from "@/lib/api";
import { FALLBACK_QUADRANTS } from "@/lib/fixtures";
import type { SovereignPoint } from "@/lib/schemas";
import Link from "next/link";
import { useEffect, useState } from "react";

const ONBOARDING_SKIP_KEY = "verigreen_onboarding_skipped";

export default function ApplyPage() {
  const [showOnboarding, setShowOnboarding] = useState(true);
  const [sovereigns, setSovereigns] = useState<SovereignPoint[]>(FALLBACK_QUADRANTS.sovereigns);

  useEffect(() => {
    try {
      if (window.localStorage.getItem(ONBOARDING_SKIP_KEY) === "1") {
        setShowOnboarding(false);
      }
    } catch {
      // ignore storage errors
    }
    void getQuadrants()
      .then((res) => setSovereigns(res.data.sovereigns))
      .catch(() => setSovereigns(FALLBACK_QUADRANTS.sovereigns));
  }, []);

  function completeOnboarding() {
    setShowOnboarding(false);
    try {
      window.localStorage.setItem(ONBOARDING_SKIP_KEY, "1");
    } catch {
      // ignore storage errors
    }
  }

  return (
    <div className="mx-auto max-w-lg space-y-4">
      <div className="flex items-center justify-between text-xs text-vg-ink-600">
        {showOnboarding ? (
          <span className="font-mono font-semibold text-vg-emerald-700 uppercase">
            Mobile Borrower Flow
          </span>
        ) : (
          <h1 className="font-mono text-xs font-semibold text-vg-emerald-700 uppercase">
            Mobile Borrower Flow
          </h1>
        )}
        <Link href="/" className="font-semibold text-vg-forest-950 hover:text-vg-emerald-700">
          Bank Command Center &rarr;
        </Link>
      </div>

      {showOnboarding ? (
        <OnboardingCarousel onComplete={completeOnboarding} />
      ) : (
        <EdgeScanner sovereigns={sovereigns} onReplayIntro={() => setShowOnboarding(true)} />
      )}
    </div>
  );
}

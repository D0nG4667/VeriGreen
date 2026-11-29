"use client";

import { useLocaleCurrency } from "@/components/LocaleCurrencyProvider";
import { VERIGREEN_CHART_PALETTE } from "@/lib/palette";
import { Leaf, ReceiptText, ShieldCheck } from "lucide-react";
import { useState } from "react";

interface OnboardingCarouselProps {
  onComplete: () => void;
}

function SlideArtwork({ index }: { index: number }) {
  const P = VERIGREEN_CHART_PALETTE;
  const Icon = index === 0 ? ReceiptText : index === 1 ? Leaf : ShieldCheck;
  return (
    <div
      className="flex h-48 w-full items-center justify-center rounded-2xl border border-vg-border-200"
      style={{
        background: `linear-gradient(135deg, ${P.surface50} 0%, ${P.amber100} 100%)`,
      }}
    >
      <div className="flex h-24 w-24 items-center justify-center rounded-full bg-white shadow-sm ring-1 ring-vg-border-200">
        <Icon className="h-11 w-11 text-vg-emerald-700" aria-hidden="true" />
      </div>
    </div>
  );
}

/** 3-slide borrower onboarding (Figma frames 1:379, 1:476, 1:560) mapped to VeriGreen tokens. */
export function OnboardingCarousel({ onComplete }: OnboardingCarouselProps) {
  const { t } = useLocaleCurrency();
  const [step, setStep] = useState(0);
  const slides = t.onboardingSlides;
  const slide = slides[step] ?? slides[0];
  const isLast = step >= slides.length - 1;

  return (
    <section
      aria-labelledby="onboarding-title"
      className="mx-auto flex w-full max-w-md flex-col justify-between space-y-6 rounded-2xl border border-vg-border-200 bg-vg-surface-50 p-6"
    >
      <div className="flex items-center justify-between">
        <span className="font-display text-base font-bold text-vg-forest-950">VeriGreen</span>
        <button
          type="button"
          onClick={onComplete}
          className="rounded px-2 py-1 text-xs font-bold text-vg-emerald-700 hover:text-vg-forest-950"
        >
          {t.skipBtn}
        </button>
      </div>

      <SlideArtwork index={step} />

      <div className="space-y-2">
        <p className="font-mono text-[11px] font-semibold text-vg-ink-600">
          {step + 1} / {slides.length}
        </p>
        <h1
          id="onboarding-title"
          className="font-display text-2xl leading-tight font-bold text-vg-forest-950"
        >
          {slide.title}
        </h1>
        <p className="text-sm leading-relaxed text-vg-ink-700">{slide.body}</p>
      </div>

      <div className="space-y-4">
        <div className="flex items-center justify-center gap-2" aria-hidden="true">
          {slides.map((item, idx) => (
            <span
              key={item.id}
              className={`h-2 rounded-full transition-all ${
                idx === step ? "w-6 bg-vg-emerald-700" : "w-2 bg-vg-border-200"
              }`}
            />
          ))}
        </div>

        <button
          type="button"
          onClick={() => {
            if (isLast) onComplete();
            else setStep((prev) => prev + 1);
          }}
          className="w-full rounded-xl bg-vg-forest-950 px-4 py-3 text-sm font-bold text-white transition hover:bg-vg-forest-900"
        >
          {isLast ? t.startCheckBtn : t.nextBtn}
        </button>
      </div>
    </section>
  );
}

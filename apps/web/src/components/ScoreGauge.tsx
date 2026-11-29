import { VERIGREEN_CHART_PALETTE } from "@/lib/palette";

export type ScoreGaugeTone = "forest" | "emerald";

interface ScoreGaugeProps {
  label: string;
  value: number;
  tone: ScoreGaugeTone;
  caption?: string;
}

const TONE_STROKE: Record<ScoreGaugeTone, string> = {
  forest: VERIGREEN_CHART_PALETTE.forest900,
  emerald: VERIGREEN_CHART_PALETTE.emerald700,
};

const RADIUS = 34;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

/** Ring gauge for a 0-100 score (Figma frame 1:956), mapped to VeriGreen tokens. */
export function ScoreGauge({ label, value, tone, caption }: ScoreGaugeProps) {
  const clamped = Math.min(100, Math.max(0, value));
  const rounded = Math.round(clamped);
  const dash = (clamped / 100) * CIRCUMFERENCE;

  return (
    <div
      role="meter"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={rounded}
      className="flex flex-col items-center gap-1.5 rounded-xl border border-vg-border-200 bg-white px-3 py-4"
    >
      <svg width="92" height="92" viewBox="0 0 92 92" aria-hidden="true">
        <circle
          cx="46"
          cy="46"
          r={RADIUS}
          fill="none"
          stroke={VERIGREEN_CHART_PALETTE.border200}
          strokeWidth="9"
        />
        <circle
          cx="46"
          cy="46"
          r={RADIUS}
          fill="none"
          stroke={TONE_STROKE[tone]}
          strokeWidth="9"
          strokeLinecap="round"
          strokeDasharray={`${dash} ${CIRCUMFERENCE - dash}`}
          transform="rotate(-90 46 46)"
        />
        <text
          x="46"
          y="53"
          textAnchor="middle"
          fontSize="22"
          fontWeight="700"
          fill={VERIGREEN_CHART_PALETTE.ink900}
        >
          {rounded}
        </text>
      </svg>
      <p className="text-center text-xs font-semibold text-vg-forest-950">{label}</p>
      {caption ? <p className="text-center text-[11px] text-vg-ink-600">{caption}</p> : null}
    </div>
  );
}

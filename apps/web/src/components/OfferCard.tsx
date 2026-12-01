"use client";

import { useLocaleCurrency } from "@/components/LocaleCurrencyProvider";
import { formatDisplayMoney, fxDisclosureText } from "@/lib/i18n";
import type { OfferTerms } from "@/lib/schemas";

interface OfferCardProps {
  terms: OfferTerms;
  busy: boolean;
  onAccept: () => void;
  onDecline: () => void;
}

function usd(value: number): string {
  return value.toLocaleString("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function pct(bps: number): string {
  return `${(bps / 100).toFixed(2)}%`;
}

/** Z3-proven offer card (Figma frame 1:956) with explicit Accept / Decline before HITL consent. */
export function OfferCard({ terms, busy, onAccept, onDecline }: OfferCardProps) {
  const { currency } = useLocaleCurrency();
  const isLocal = currency !== "USD";
  const fxNote = fxDisclosureText(currency);
  const money = (amountUsd: number) =>
    isLocal ? formatDisplayMoney(amountUsd, currency) : usd(amountUsd);

  return (
    <section
      aria-labelledby="offer-card-heading"
      className="overflow-hidden rounded-2xl border border-vg-forest-900 bg-vg-forest-950 text-white"
    >
      <div className="px-4 pt-4">
        <p
          id="offer-card-heading"
          className="text-[11px] font-bold tracking-wider text-vg-emerald-500 uppercase"
        >
          Your green offer
        </p>
        <p className="mt-1 font-display text-3xl font-bold tabular-nums-strict">
          {money(terms.principal_usd)}
        </p>
        <p className="text-xs text-white/80">
          Working capital for {terms.term_months} months, {pct(terms.green_rate_discount_bps)}{" "}
          points off your APR{isLocal ? ` (${usd(terms.principal_usd)} USD)` : ""}
        </p>
      </div>

      <dl className="mt-3 grid grid-cols-2 gap-px bg-white/10 text-xs">
        <div className="bg-vg-forest-950 px-4 py-2.5">
          <dt className="text-white/70">APR</dt>
          <dd className="font-mono font-semibold tabular-nums-strict">
            <span className="text-white/60 line-through">{pct(terms.base_rate_bps)}</span>{" "}
            {pct(terms.approved_rate_bps)}
          </dd>
        </div>
        <div className="bg-vg-forest-950 px-4 py-2.5">
          <dt className="text-white/70">Monthly payment</dt>
          <dd className="font-mono font-semibold tabular-nums-strict">
            {money(terms.monthly_payment_usd)}
          </dd>
        </div>
        <div className="bg-vg-forest-950 px-4 py-2.5">
          <dt className="text-white/70">Without green discount</dt>
          <dd className="font-mono tabular-nums-strict">
            {money(terms.base_monthly_payment_usd)}/mo
          </dd>
        </div>
        <div className="bg-vg-forest-950 px-4 py-2.5">
          <dt className="text-white/70">Interest saved over {terms.term_months} months</dt>
          <dd className="font-mono font-semibold text-vg-emerald-500 tabular-nums-strict">
            {money(terms.interest_saved_usd)}
          </dd>
        </div>
      </dl>

      <div className="space-y-2 px-4 py-3.5">
        <p className="text-[11px] text-white/75">
          Rate proven by a formal rules check. Nothing is final until you accept.
          {fxNote ? ` ${fxNote}` : ""}
        </p>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={onAccept}
            disabled={busy}
            className="flex-1 rounded-xl bg-vg-emerald-700 px-3 py-2.5 text-sm font-bold text-white transition hover:bg-vg-emerald-500 hover:text-vg-forest-950 disabled:opacity-50"
          >
            {busy ? "Updating..." : "Accept offer and lock proof"}
          </button>
          <button
            type="button"
            onClick={onDecline}
            disabled={busy}
            className="rounded-xl border border-white/30 px-3 py-2.5 text-sm font-semibold text-white hover:bg-white/10 disabled:opacity-50"
          >
            Decline
          </button>
        </div>
      </div>
    </section>
  );
}

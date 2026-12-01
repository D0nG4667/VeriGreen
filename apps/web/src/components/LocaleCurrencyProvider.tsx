"use client";

import {
  CURRENCY_OPTIONS,
  type CurrencyCode,
  FX_REFERENCE_RATES,
  LOCALE_OPTIONS,
  type LocaleId,
  type LocaleMessages,
  MESSAGES,
} from "@/lib/i18n";
import { type ReactNode, createContext, useCallback, useContext, useEffect, useState } from "react";

interface LocaleCurrencyContextValue {
  locale: LocaleId;
  setLocale: (next: LocaleId) => void;
  currency: CurrencyCode;
  setCurrency: (next: CurrencyCode) => void;
  t: LocaleMessages;
  speechLang: string;
}

const LOCALE_STORAGE_KEY = "verigreen_locale";
const CURRENCY_STORAGE_KEY = "verigreen_currency";

const LocaleCurrencyContext = createContext<LocaleCurrencyContextValue>({
  locale: "en",
  setLocale: () => {},
  currency: "USD",
  setCurrency: () => {},
  t: MESSAGES.en,
  speechLang: "en-NG",
});

export function LocaleCurrencyProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<LocaleId>("en");
  const [currency, setCurrencyState] = useState<CurrencyCode>("USD");

  useEffect(() => {
    try {
      const savedLocale = window.localStorage.getItem(LOCALE_STORAGE_KEY) as LocaleId | null;
      if (savedLocale && savedLocale in MESSAGES) {
        setLocaleState(savedLocale);
      }
      const savedCurrency = window.localStorage.getItem(
        CURRENCY_STORAGE_KEY,
      ) as CurrencyCode | null;
      if (savedCurrency && savedCurrency in FX_REFERENCE_RATES) {
        setCurrencyState(savedCurrency);
      }
    } catch {
      // ignore storage errors in restricted contexts
    }
  }, []);

  const setLocale = useCallback((next: LocaleId) => {
    setLocaleState(next);
    try {
      window.localStorage.setItem(LOCALE_STORAGE_KEY, next);
    } catch {
      // ignore storage errors
    }
  }, []);

  const setCurrency = useCallback((next: CurrencyCode) => {
    setCurrencyState(next);
    try {
      window.localStorage.setItem(CURRENCY_STORAGE_KEY, next);
    } catch {
      // ignore storage errors
    }
  }, []);

  useEffect(() => {
    if (typeof document !== "undefined") {
      document.documentElement.lang = locale;
    }
  }, [locale]);

  const speechLang = LOCALE_OPTIONS.find((item) => item.id === locale)?.speechLang ?? "en-NG";

  return (
    <LocaleCurrencyContext.Provider
      value={{
        locale,
        setLocale,
        currency,
        setCurrency,
        t: MESSAGES[locale],
        speechLang,
      }}
    >
      {children}
    </LocaleCurrencyContext.Provider>
  );
}

export function useLocaleCurrency(): LocaleCurrencyContextValue {
  return useContext(LocaleCurrencyContext);
}

/** Compact header switcher bar aligned with Figma frame 1:1678 using VeriGreen tokens. */
export function LocaleCurrencySwitcher() {
  const { locale, setLocale, currency, setCurrency } = useLocaleCurrency();
  return (
    <fieldset className="flex items-center gap-1.5" aria-label="Language and currency">
      <select
        aria-label="Language"
        value={locale}
        onChange={(evt) => setLocale(evt.target.value as LocaleId)}
        className="rounded-lg border border-vg-border-200 bg-white px-2.5 py-1.5 text-xs font-bold text-vg-forest-950"
      >
        {LOCALE_OPTIONS.map((opt) => (
          <option key={opt.id} value={opt.id}>
            {opt.label}
          </option>
        ))}
      </select>
      <select
        aria-label="Display currency"
        value={currency}
        onChange={(evt) => setCurrency(evt.target.value as CurrencyCode)}
        className="rounded-lg border border-vg-border-200 bg-white px-2.5 py-1.5 font-mono text-xs font-bold text-vg-forest-950"
      >
        {CURRENCY_OPTIONS.map((code) => (
          <option key={code} value={code}>
            {code === "USD" ? "$ USD" : code}
          </option>
        ))}
      </select>
    </fieldset>
  );
}

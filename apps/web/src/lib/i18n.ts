export type LocaleId = "en" | "yo" | "sw" | "pcm";
export type CurrencyCode = "USD" | "NGN" | "KES" | "UGX" | "ZAR";

export interface LocaleOption {
  id: LocaleId;
  label: string;
  speechLang: string;
}

export const LOCALE_OPTIONS: readonly LocaleOption[] = [
  { id: "en", label: "EN", speechLang: "en-NG" },
  { id: "yo", label: "Yoruba", speechLang: "yo-NG" },
  { id: "sw", label: "Swahili", speechLang: "sw-KE" },
  { id: "pcm", label: "Pidgin", speechLang: "en-NG" },
];

export interface CurrencySpec {
  code: CurrencyCode;
  symbol: string;
  usdToLocal: number;
  decimals: number;
}

export const FX_AS_OF_DATE = "2026-11-28";

export const FX_REFERENCE_RATES: Readonly<Record<CurrencyCode, CurrencySpec>> = {
  USD: { code: "USD", symbol: "$", usdToLocal: 1, decimals: 2 },
  NGN: { code: "NGN", symbol: "NGN ", usdToLocal: 1580, decimals: 0 },
  KES: { code: "KES", symbol: "KES ", usdToLocal: 129, decimals: 0 },
  UGX: { code: "UGX", symbol: "UGX ", usdToLocal: 3680, decimals: 0 },
  ZAR: { code: "ZAR", symbol: "R", usdToLocal: 18.1, decimals: 0 },
};

export const CURRENCY_OPTIONS: readonly CurrencyCode[] = ["USD", "NGN", "KES", "UGX", "ZAR"];

export function formatDisplayMoney(usdAmount: number, currency: CurrencyCode): string {
  const spec = FX_REFERENCE_RATES[currency];
  const converted = usdAmount * spec.usdToLocal;
  const formatted = converted.toLocaleString("en-US", {
    minimumFractionDigits: spec.decimals,
    maximumFractionDigits: spec.decimals,
  });
  return `${spec.symbol}${formatted}`;
}

export function fxDisclosureText(currency: CurrencyCode): string | null {
  if (currency === "USD") return null;
  const spec = FX_REFERENCE_RATES[currency];
  return `Display rate (${FX_AS_OF_DATE}): 1 USD = ${spec.usdToLocal.toLocaleString("en-US")} ${spec.code}. Rules and ledger records verify in USD.`;
}

export interface OnboardingSlide {
  id: string;
  title: string;
  body: string;
}

export interface LocaleMessages {
  scannerTag: string;
  captureHeading: string;
  privacyNote: string;
  snapBillCta: string;
  uploadFileCta: string;
  capturePhotoBtn: string;
  cancelCameraBtn: string;
  z3BadgeNote: string;
  photoDeletedNote: string;
  requestAmountLabel: string;
  checkBtn: string;
  checkingBtn: string;
  editDetailsToggle: string;
  quickSamplesHeading: string;
  voiceBtn: string;
  listeningBtn: string;
  audioBtn: string;
  skipBtn: string;
  nextBtn: string;
  startCheckBtn: string;
  replayIntroBtn: string;
  onboardingSlides: readonly [OnboardingSlide, OnboardingSlide, OnboardingSlide];
}

export const MESSAGES: Readonly<Record<LocaleId, LocaleMessages>> = {
  en: {
    scannerTag: "Small business green credit",
    captureHeading: "Show us one bill. Get a green offer.",
    privacyNote: "No sign-up. Your photo is checked, then deleted.",
    snapBillCta: "Snap Utility Bill / Stock Invoice",
    uploadFileCta: "Upload Photo / PDF",
    capturePhotoBtn: "Capture bill photo",
    cancelCameraBtn: "Close camera",
    z3BadgeNote: "Z3 gate runs after upload",
    photoDeletedNote: "Photo checked and deleted",
    requestAmountLabel: "Or request an amount",
    checkBtn: "Check",
    checkingBtn: "Checking...",
    editDetailsToggle: "Edit bill details",
    quickSamplesHeading: "Or try a verified sample proof",
    voiceBtn: "Voice Query",
    listeningBtn: "Listening...",
    audioBtn: "Audio",
    skipBtn: "Skip",
    nextBtn: "Next",
    startCheckBtn: "Start check",
    replayIntroBtn: "How it works",
    onboardingSlides: [
      {
        id: "slide_bills",
        title: "Your everyday bills prove you are creditworthy",
        body: "Snap one utility bill or stock invoice. No bank history needed.",
      },
      {
        id: "slide_switches",
        title: "Small green changes unlock cheaper money",
        body: "We show which switches cut waste and lower your loan cost.",
      },
      {
        id: "slide_proof",
        title: "Every decision is checked and recorded",
        body: "Fake bills are caught, rules are verified, and a bank can audit each step.",
      },
    ],
  },
  yo: {
    scannerTag: "Awin owo ewe fun ise kekere",
    captureHeading: "Fi iwe ina kan han wa. Gba owo ti o rorun.",
    privacyNote: "Ko si iforukosile. A n yewo aworan naa, leyin naa a n pa a re.",
    snapBillCta: "Ya Aworan Iwe Ina / Iwe Oja",
    uploadFileCta: "Gbe Aworan / PDF soke",
    capturePhotoBtn: "Ya aworan iwe ina",
    cancelCameraBtn: "Ti kamera",
    z3BadgeNote: "Ayewa ofin Z3 n sise leyin igbesoke",
    photoDeletedNote: "A ti yewo aworan, a si ti pa a re",
    requestAmountLabel: "Tabi beere iye owo",
    checkBtn: "Yewo",
    checkingBtn: "N yewo...",
    editDetailsToggle: "Satunko alaye iwe ina",
    quickSamplesHeading: "Tabi dan apere ti a fowo si wo",
    voiceBtn: "Ibeere Ohun",
    listeningBtn: "N gbo...",
    audioBtn: "Ohun",
    skipBtn: "Fo lo",
    nextBtn: "Itele",
    startCheckBtn: "Bere ayewo",
    replayIntroBtn: "Bi o se n sise",
    onboardingSlides: [
      {
        id: "slide_bills",
        title: "Iwe ina re ojojumo n fihan pe o ye fun awin",
        body: "Ya aworan iwe ina tabi iwe oja kan. Ko nilo itan ile-ifowopamo.",
      },
      {
        id: "slide_switches",
        title: "Awon atunse ewe kekere n dinku ele owo",
        body: "A fihan eyiti yoo dinku egbin ti yoo si mu owo ya rorun.",
      },
      {
        id: "slide_proof",
        title: "Gbogbo ipinnu ni a n yewo ti a si n ko sile",
        body: "A n mu iwe ayederu, a n rii daju pe ofin pe, ile-ifowopamo si le yewo igbese kookan.",
      },
    ],
  },
  sw: {
    scannerTag: "Mkopo wa kijani kwa biashara ndogo",
    captureHeading: "Tuonyeshe bili moja. Pata ofa nafuu.",
    privacyNote: "Hakuna usajili. Picha yako inakaguliwa kisha inafutwa.",
    snapBillCta: "Piga Picha Bili ya Umeme / Ankara",
    uploadFileCta: "Pakia Picha / PDF",
    capturePhotoBtn: "Piga picha ya bili",
    cancelCameraBtn: "Funga kamera",
    z3BadgeNote: "Ukaguzi wa sheria za Z3 unaanza baadaye",
    photoDeletedNote: "Picha imekaguliwa na kufutwa",
    requestAmountLabel: "Au omba kiasi cha mkopo",
    checkBtn: "Kagua",
    checkingBtn: "Inakagua...",
    editDetailsToggle: "Hariri maelezo ya bili",
    quickSamplesHeading: "Au jaribu mfano uliothibitishwa",
    voiceBtn: "Uliza kwa Sauti",
    listeningBtn: "Inasikiliza...",
    audioBtn: "Sauti",
    skipBtn: "Ruka",
    nextBtn: "Endelea",
    startCheckBtn: "Anza ukaguzi",
    replayIntroBtn: "Jinsi inavyofanya kazi",
    onboardingSlides: [
      {
        id: "slide_bills",
        title: "Bili zako za kila siku zinathibitisha uaminifu wako",
        body: "Piga picha bili moja ya umeme au ankara. Huitaji historia ya benki.",
      },
      {
        id: "slide_switches",
        title: "Mabadiliko madogo ya kijani hupunguza riba",
        body: "Tunakuonyesha hatua zinazopunguza upotevu na kushusha gharama ya mkopo.",
      },
      {
        id: "slide_proof",
        title: "Kila uamuzi unakaguliwa na kuhifadhiwa",
        body: "Bili bandia zinakamatwa, sheria zinathibitishwa, na benki inaweza kukagua kila hatua.",
      },
    ],
  },
  pcm: {
    scannerTag: "Green credit for small business",
    captureHeading: "Show us one light bill. Collect green offer.",
    privacyNote: "No sign-up needed. We check your photo, then delete am sharp.",
    snapBillCta: "Snap Light Bill / Stock Invoice",
    uploadFileCta: "Upload Photo / PDF",
    capturePhotoBtn: "Snap bill photo",
    cancelCameraBtn: "Close camera",
    z3BadgeNote: "Z3 rule check go run after upload",
    photoDeletedNote: "Photo checked and deleted",
    requestAmountLabel: "Or enter amount wey you want",
    checkBtn: "Check",
    checkingBtn: "Dey check...",
    editDetailsToggle: "Edit bill details",
    quickSamplesHeading: "Or test with ready sample bill",
    voiceBtn: "Voice Check",
    listeningBtn: "Dey listen...",
    audioBtn: "Audio",
    skipBtn: "Skip",
    nextBtn: "Next",
    startCheckBtn: "Start check",
    replayIntroBtn: "How e dey work",
    onboardingSlides: [
      {
        id: "slide_bills",
        title: "Your normal bills fit prove say you good for loan",
        body: "Just snap one utility bill or stock invoice. No long bank story.",
      },
      {
        id: "slide_switches",
        title: "Small green changes dey cut your interest rate",
        body: "We go show switches wey cut waste and bring your loan cost down.",
      },
      {
        id: "slide_proof",
        title: "Every decision get clear proof and record",
        body: "Fake bill no fit pass, rules dey verified, and bank fit audit every step.",
      },
    ],
  },
};

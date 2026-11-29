export const VERIGREEN_CHART_PALETTE = {
  white: "#FFFFFF",
  forest950: "#071A12",
  forest900: "#0C291D",
  emerald700: "#0D7A4E",
  emerald500: "#19B875",
  amber500: "#E29E1C",
  amber100: "#FEF6E4",
  surface50: "#F4F9F6",
  border200: "#D3E3DB",
  ink900: "#11221B",
  ink700: "#2B4037",
  ink600: "#4A6157",
  danger600: "#C83E37",
  danger400: "#F87171",
  slate500: "#64748B",
} as const;

export const QUADRANT_COLORS: Record<string, string> = {
  underserved_green_alpha: VERIGREEN_CHART_PALETTE.amber500,
  green_leaders: VERIGREEN_CHART_PALETTE.emerald700,
  brown_incumbents: VERIGREEN_CHART_PALETTE.slate500,
  structural_priority: VERIGREEN_CHART_PALETTE.danger600,
};

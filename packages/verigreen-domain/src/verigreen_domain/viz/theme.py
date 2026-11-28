"""Immutable VeriGreen color palette SSOT and WCAG 2.1 AA contrast helpers."""

from __future__ import annotations

from types import MappingProxyType

VERIGREEN_PALETTE: MappingProxyType[str, str] = MappingProxyType(
    {
        "forest_950": "#071A12",
        "forest_900": "#0C291D",
        "emerald_700": "#0D7A4E",
        "emerald_500": "#19B875",
        "amber_500": "#E29E1C",
        "amber_100": "#FEF6E4",
        "surface_50": "#F4F9F6",
        "canvas_white": "#FFFFFF",
        "border_200": "#D3E3DB",
        "ink_900": "#11221B",
        "ink_600": "#4A6157",
        "danger_600": "#C83E37",
        "slate_500": "#64748B",
    }
)


def hex_to_rgb(token: str) -> tuple[int, int, int]:
    """Convert a VERIGREEN_PALETTE token name to an (R, G, B) integer tuple."""
    hex_val = VERIGREEN_PALETTE[token].lstrip("#")
    return int(hex_val[0:2], 16), int(hex_val[2:4], 16), int(hex_val[4:6], 16)


def palette_hex_bare(token: str) -> str:
    """Return 6-character uppercase hex without '#' for openpyxl styles."""
    return VERIGREEN_PALETTE[token].lstrip("#").upper()


def _relative_luminance(rgb: tuple[int, int, int]) -> float:
    channels: list[float] = []
    for channel in rgb:
        srgb = channel / 255.0
        channels.append(srgb / 12.92 if srgb <= 0.03928 else ((srgb + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast_ratio(fg_token: str, bg_token: str) -> float:
    """Compute WCAG 2.1 contrast ratio between two VERIGREEN_PALETTE tokens."""
    l1 = _relative_luminance(hex_to_rgb(fg_token))
    l2 = _relative_luminance(hex_to_rgb(bg_token))
    lighter, darker = (l1, l2) if l1 >= l2 else (l2, l1)
    return (lighter + 0.05) / (darker + 0.05)


def wcag_aa_pass(fg_token: str, bg_token: str, minimum: float = 4.5) -> bool:
    """Return True when the foreground/background pair meets WCAG 2.1 AA contrast."""
    return contrast_ratio(fg_token, bg_token) >= minimum


def build_css_root_vars() -> str:
    """Generate shared :root CSS custom properties synced to VERIGREEN_PALETTE."""
    lines = [":root {"]
    for token, value in VERIGREEN_PALETTE.items():
        css_name = token.replace("_", "-")
        lines.append(f"  --vg-{css_name}: {value};")
    lines.append("}")
    return "\n".join(lines)


def build_print_stylesheet(body_pt: float = 9.5, fig_max_h: int = 210) -> str:
    """Generate canonical A4 print CSS shared across compiled PDF reports."""
    return (
        f"{build_css_root_vars()}\n"
        "@page { size: A4; margin: 14mm 15mm; }\n"
        f"body {{ font-family: 'Inter', system-ui, sans-serif; font-size: {body_pt}pt; "
        "color: var(--vg-ink-900); background: var(--vg-canvas-white); line-height: 1.5; }\n"
        "h1, h2, h3 { color: var(--vg-forest-950); letter-spacing: -0.02em; }\n"
        f"svg, img.figure {{ max-height: {fig_max_h}mm; width: auto; }}\n"
        ".tabular { font-variant-numeric: tabular-nums; }\n"
    )

# VeriGreen - Brand Guidelines & Design System

**Brand Essence:** Institutional Trust x Ecological Intelligence x Inclusive Prosperity  
**Tagline:** *Verified Resource Efficiency. Unlocked Inclusive Capital.*  
**Aesthetic Direction:** High-contrast institutional fintech clarity meets natural ecological precision. Crisp 1px hairlines, deep forest authority, signal emerald verification, and warm amber-gold capital highlights. No muddy drop-shadows, no playful startup gradients, no visual clutter.

---

## 1. Visual Asset Inventory & Usage Rules

Save the four official VeriGreen brand assets inside `apps/web/public/brand/` and apply them consistently across the web app, GitHub README, pitch deck, and printed reports:

| Asset Role | Target Path in Repo | Visual Description | Approved Usage Surfaces |
| :--- | :--- | :--- | :--- |
| **Primary Dark Lockup** | `apps/web/public/brand/verigreen-logo-dark.jpg` | Shield-leaf-circuit checkmark emblem (emerald-to-amber split) + crisp white `VeriGreen` wordmark on Deep Forest `#071A12` background. | Dark navigation headers, pitch deck cover/closing slides, video intro/outro cards, dark-mode hero headers. |
| **Primary Light Lockup** | `apps/web/public/brand/verigreen-logo-light.jpg` | Forest shield + emerald leaf + verified checkmark + amber-gold node network + Deep Forest `VeriGreen` wordmark on pure light surface. | Printed reports, PDF mastheads, white-paper headers, institutional bank/regulator portals, light-mode top bars. |
| **Hero Regional Telemetry Banner** | `apps/web/public/brand/verigreen-hero-banner.jpg` | Bold white `VeriGreen` wordmark paired with illuminated emerald/gold Africa & Europe topographic contours and 4-quadrant analytical glass overlays. | Landing hero visual, GitHub `README.md` top banner, OpenGraph (`og:image`) social preview for public voting virality. |
| **Hexagonal App Icon / Audit Mark** | `apps/web/public/brand/verigreen-mark-hex.jpg` | Minimalist hexagonal shield-leaf mark (emerald & gold split) centered on a cryptographic circuit grid. | PWA app icon, browser favicon, audit certificate seal, SHA-256 verification badge, social avatar. |

### Clearspace & Integrity Rules
- Maintain minimum clearspace equal to the height of the capital **`V`** around all four sides of any logo lockup.
- Never stretch, skew, recolor the emerald/amber split, or place the Dark Lockup on unstyled gray containers.
- Preserve natural aspect ratios (`height: auto`) across all web and document placements.

---

## 2. Official Color Palette & Semantic Tokens

Derived directly from the VeriGreen visual assets and calibrated for WCAG 2.1 AA contrast across screen and print (single Python SSOT in `packages/verigreen-domain/src/verigreen_domain/viz/theme.py`):

| Token Name | Hex Value | Role & Semantic Meaning |
| :--- | :--- | :--- |
| `--vg-forest-950` | `#071A12` | Primary dark canvas, dark header surfaces, high-authority display backgrounds |
| `--vg-forest-900` | `#0C291D` | Elevated dark panels, dark borders, institutional ink |
| `--vg-emerald-700` | `#0D7A4E` | Primary brand action color, verified badges, primary headings on light surfaces |
| `--vg-emerald-500` | `#19B875` | Signal Mint: live verified states (`SAT`, `SURVIVED`), positive SHAP lift, clean-energy accents |
| `--vg-amber-500` | `#E29E1C` | Capital Gold: financial value, Underserved Green Alpha highlights, APR discount indicators |
| `--vg-amber-100` | `#FEF6E4` | Subtle gold callout tint for key policy takeaways and capital incentives |
| `--vg-surface-50` | `#F4F9F6` | Secondary light surface, table stripes, subtle panel fills |
| `--vg-canvas-white` | `#FFFFFF` | Primary document and analytical dashboard canvas |
| `--vg-border-200` | `#D3E3DB` | Crisp 1px structural borders and data table dividers |
| `--vg-ink-900` | `#11221B` | Primary body copy on light backgrounds |
| `--vg-ink-600` | `#4A6157` | Secondary captions, metadata labels, axis ticks |
| `--vg-danger-600` | `#C83E37` | Adversarial Skeptic refutations (`REFUTED`), Z3 covenant violations (`UNSAT`), tamper alerts |

### VeriGreen 4-Quadrant Data Visualization Palette
- **Underserved Green Alpha (Primary Focus):** `#E29E1C` (Capital Gold: stands out immediately on emerald/slate maps)
- **Green Leaders:** `#0D7A4E` (Primary Emerald)
- **Brown Incumbents:** `#64748B` (Cool Slate)
- **Structural Priority:** `#C83E37` (Muted Alert Crimson)

---

## 3. Typography System

- **Display & Headings:** `'Plus Jakarta Sans'`, `'Inter'`, `system-ui`, `sans-serif` (weights 600 to 800, tight tracking `-0.02em` on H1/H2).
- **Body & UI Prose:** `'Inter'`, `system-ui`, `sans-serif` (weight 400 to 500, `line-height: 1.55`).
- **Financial Numbers, Metrics & Cryptographic Hashes:** `'JetBrains Mono'`, `'Fira Code'`, `ui-monospace`, `monospace` with `font-variant-numeric: tabular-nums` enforced on all KPIs, currency amounts, basis-point discounts, SQL lineage snippets, and SHA-256 hashes.

---

## 4. Tailwind CSS v4 Design Tokens (`apps/web/src/styles/globals.css`)

Copy this exact `@theme` block into your Next.js 16 Tailwind v4 stylesheet:

```css
@import "tailwindcss";

@theme {
  /* Brand Palette */
  --color-vg-forest-950: #071a12;
  --color-vg-forest-900: #0c291d;
  --color-vg-emerald-700: #0d7a4e;
  --color-vg-emerald-500: #19b875;
  --color-vg-amber-500: #e29e1c;
  --color-vg-amber-100: #fef6e4;
  --color-vg-surface-50: #f4f9f6;
  --color-vg-border-200: #d3e3db;
  --color-vg-ink-900: #11221b;
  --color-vg-ink-600: #4a6157;
  --color-vg-danger-600: #c83e37;

  /* Quadrant Semantics */
  --color-quad-alpha: #e29e1c;
  --color-quad-leader: #0d7a4e;
  --color-quad-brown: #64748b;
  --color-quad-priority: #c83e37;

  /* Typography */
  --font-display: "Plus Jakarta Sans", "Inter", system-ui, sans-serif;
  --font-sans: "Inter", system-ui, sans-serif;
  --font-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, monospace;

  /* Crisp Radii (Institutional Precision) */
  --radius-card: 0.5rem;
  --radius-control: 0.375rem;
}

.tabular-nums-strict {
  font-variant-numeric: tabular-nums;
  font-feature-settings: "tnum" 1;
}
```

---

## 5. UX & Micro-Copy Principles (Derived from Top Hackathon Winners)

1. **Glanceable Edge First (`FireSight` + `BetterBill` DNA):** Every mobile scan outcome opens with a single plain-language verdict line before showing technical details. Example: *"Verified | Green Score 78/100 | Unlock $1,200 Working Capital (-230 bps APR)"*.
2. **Proof-Linked Authority (`TRUDI` DNA):** Never display an AI claim without an adjacent clickable evidence handle (e.g., `exec_8f4a2 | Z3 SAT | SHA-256 Verified`).
3. **Calm Institutional Restraint:** Prefer crisp `1px solid var(--color-vg-border-200)` frames and `4px` left-accent indicators (`#0D7A4E` for Verified, `#E29E1C` for Green Alpha, `#C83E37` for Skeptic Refutation) over drop shadows or neon glows.
4. **Zero-Friction Public Access (`Tide` + `TRUDI` DNA):** Place **"Launch 2-Min Judge Replay (No API Key)"** and **"Snap Sample Bill"** directly above the fold with zero login walls.

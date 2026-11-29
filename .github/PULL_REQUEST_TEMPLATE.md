<!-- markdownlint-disable-file MD041 -->
## Summary

<!-- Describe what changed, why it is needed, and the Phase or ADR reference. -->

## Type of Change

- [ ] `feat`: New underwriting, ML/Medallion, ontology, or UI capability
- [ ] `fix`: Policy, data-honesty, security, or regression fix
- [ ] `refactor`: Internal improvement with no behavior change
- [ ] `docs`: Architecture, ADR, onboarding, or accuracy report update
- [ ] `chore` / `ci` / `test`: Tooling, workflows, dependencies, or tests

## Architecture & Monorepo Boundary Checklist

- [ ] Respects unidirectional monorepo boundaries (`apps/* -> packages/* -> packages/verigreen-domain`) with zero framework imports in `packages/verigreen-domain`
- [ ] Prompts are versioned YAML files in `packages/verigreen-ai/prompts/v1_0/*.yaml` (no prompt walls hardcoded in Python nodes)
- [ ] Frontend-backend contract uses OpenAPI 3.1 generated TypeScript types (`apps/web/src/lib/api-types.generated.ts`) + `zod` runtime validation
- [ ] API tests remain segregated between fast HTTP contracts (`apps/api/tests/test_endpoints.py`) and cognitive/SSE routing (`apps/api/tests/test_routing.py`)
- [ ] Next.js 16 / React 19 / Tailwind CSS v4 tokens stay synced 1:1 with `VERIGREEN_PALETTE` and `BRAND_GUIDELINES.md`

## Formal Policy, Data Honesty, Secrets & Executive Voice Checklist

- [ ] Lending covenants and green APR discounts run solely via `z3_gate.py` (`assert_and_track` + `unsat_core=True`)
- [ ] Deterministic Skeptic (`SK_*`), `INVESTIGATOR_MODEL` vs. `SKEPTIC_MODEL` isolation, and Phase 4 `MISSING_EVIDENCE` gate are enforced
- [ ] Medallion SSOT enforces MECE quarantine conservation (`< 1e-6`), Post-Quarantine Ranking-Flip checks, and explicit 3-grain honesty
- [ ] Zero `.env` files, API keys, or secrets staged or committed (`python scripts/check_staged_secrets.py --all` passes)
- [ ] Zero em-dashes, zero hardcoded colors outside `theme.py`, zero AI cliches, and verified team author metadata (`Gabriel Okundaye, David Somenu, Nurudeen Akosile`) via `python scripts/audit_deliverables.py`

## Scaled TBD & Rollback

- [ ] Short-lived branch (`< 24-48h`) targeting a Conventional Commit squash-merge PR title
- [ ] Fast rollback path confirmed (feature flag, `--profile ontology` fallback, or atomic `git revert`)

## Verification

Run locally before requesting review:

```powershell
python scripts/check_staged_secrets.py --all
python scripts/audit_deliverables.py
uv run ruff check .
uv run mypy --strict packages/verigreen-domain/src
uv run pytest tests/eval_grader_calibration.py -v
uv run pytest -v
pnpm --dir apps/web biome check .
pnpm --dir apps/web tsc --noEmit
pnpm --dir apps/web build
pnpm run md:lint
```

- [ ] `python scripts/check_staged_secrets.py --all` passed
- [ ] `python scripts/audit_deliverables.py` passed
- [ ] `uv run ruff check .` and `uv run mypy --strict packages/verigreen-domain/src` passed
- [ ] `uv run pytest tests/eval_grader_calibration.py -v` (8/8) and `uv run pytest -v` passed
- [ ] `apps/web` Biome, TypeScript, and build checks passed
- [ ] `pnpm run md:lint` passed (`0` Markdown violations)

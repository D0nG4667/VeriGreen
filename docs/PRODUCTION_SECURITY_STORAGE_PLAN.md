# VeriGreen Production Security and Object Storage Architecture Plan

- **Authors:** Gabriel Okundaye, David Somenu, Nurudeen Akosile
- **Architectural Reference:** [ADR-006](adr/ADR-006.md) (Zero-Key Judge Replay) and [ADR-009](adr/ADR-009.md) (Production Identity and Object Storage)
- **Status:** Design Blueprint Ready for Pilot Rollout (Hackathon Zero-Key Sandbox Preserved)

## 1. Executive Summary and Dual-Mode Boundary

During evaluation for the **10Alytics Global Hackathon 2026**, VeriGreen runs in **Zero-Key Sandbox Mode** (`DEMO_ZERO_KEY_MODE=true`): judges open the split-screen Next.js 16 PWA directly without creating accounts, run four pre-signed underwriting traces in under two minutes, and submit inline JSON receipt extracts (`ocr_text`, `proof_phash`, `proof_embedding`) directly to FastAPI and PostgreSQL 16 + `pgvector`.

Before commercial bank pilots, DFI concessional deployments, or third-party borrower onboarding go live, two production capabilities must activate cleanly without rewriting `packages/verigreen-domain/`, the Z3 covenant engine, or the Medallion SSOT pipeline:

1. **Identity, Multi-Tenant Sessions, and Role-Based Access Control (Better Auth + FastAPI JWKS):** Cryptographically bind every underwriting request, HITL borrower consent signature, and portfolio audit query to an authenticated principal (`CITIZEN_MSME`, `LENDER_BANK`, `CORPORATE_BUYER`, or `REGULATOR_DFI`).
2. **Immutable Binary Evidence Object Storage (MinIO Local / AWS S3 or Cloudflare R2 Cloud):** Stream raw utility bill PDFs, receipt photos, and voice memos directly to S3-compatible object storage via short-lived presigned URLs, retaining raw provenance alongside `resources.proof_phash` and `rea_events.record_hash`.

| Surface / Capability | Hackathon Mode (`DEMO_ZERO_KEY_MODE=true`) | Production Mode (`AUTH_ENFORCEMENT=jwks`, `STORAGE_BACKEND=minio\|s3`) |
| :--- | :--- | :--- |
| **Judge Replay (`/replay`)** | Public, zero-key, zero-login | Optionally public read-only showcase (`ALLOW_PUBLIC_REPLAY=true`) |
| **Underwriting Submission** | Anonymous sample/demo `agent_id` | Validated Better Auth Bearer JWT (`sub`, `org_id`, `org_role`) |
| **HITL `/consent` Signature** | Single-click demo confirmation | Requires matching borrower `sub` or delegated branch officer role |
| **Raw Receipt / Audio Proof** | Inline `ocr_text` + `proof_phash` in JSON | Direct browser-to-MinIO/S3 presigned PUT + SHA-256 verification |
| **Audit Chain & Z3 Gate** | Deterministic Python + PostgreSQL | Unchanged pure domain Z3 + SHA-256 link storing `object_uri` + `object_sha256` |

## 2. Production Sequence: Presigned Upload, Better Auth JWT, and REA Sealing

```mermaid
---
config:
  layout: elk
---
sequenceDiagram
  autonumber
  participant U as MSME / Bank Officer
  participant W as Next.js 16 + Better Auth
  participant A as FastAPI Edge (/api/v1)
  participant S as MinIO / S3 WORM Bucket
  participant P as PostgreSQL 16 + pgvector

  U->>W: Sign in (Email / Passkey / OTP)
  W->>P: Verify session in auth schema (pg.Pool)
  W-->>U: Issue HttpOnly session + short-lived JWT (/api/auth/token)
  U->>A: POST /api/v1/evidence/presign (Bearer JWT, MIME, byte_size)
  A->>W: Validate JWT signature via cached /api/auth/jwks
  A-->>U: Return 120s presigned S3v4 PUT URL + storage_key
  U->>S: PUT raw receipt PDF/image directly (<=10 MB)
  U->>A: POST /api/v1/underwrite (Bearer JWT, storage_key, object_sha256)
  A->>S: HeadObject + stream bytes to OCR / EXIF / pgvector phash check
  A->>A: Run Skeptic SK_* + Verigreen Guards + Z3 SMT gate
  A->>P: Append resources (object_uri, object_sha256) + rea_events link
```

## 3. Better Auth Integration Design (`apps/web/` + `apps/api/`)

### 3.1 Next.js 16 Auth Server (`apps/web/src/lib/auth/server.ts` + `/api/auth/[...path]`)

Neon Managed Better Auth (`@neon/auth`, backed by the branch's `neon_auth` schema in Lakebase PostgreSQL) runs through Next.js 16 Route Handlers (`/api/auth/[...path]/route.ts`) and `apps/web/src/proxy.ts` (`NEON_AUTH_BASE_URL`, `NEON_AUTH_COOKIE_SECRET`). Commercial bank deployments requiring custom Better Auth plugins outside Managed Auth can swap in self-hosted Better Auth using `pg.Pool` in a dedicated `auth` schema (`organization()`, `jwt()`, `nextCookies()` kept last) without altering `agents`, `resources`, or `rea_events`:

- **Database Adapter:** `pg.Pool` pointing to `DATABASE_URL` with isolated Better Auth tables (`user`, `session`, `account`, `verification`, `jwks`, `organization`, `member`, `invitation`).
- **Plugins Required (Order Enforced):**
  1. `organization({ ac, roles })`: Defines explicit permissions for `CITIZEN_MSME`, `LENDER_BANK`, `CORPORATE_BUYER`, and `REGULATOR_DFI`, mapping directly to `agents.agent_type`.
  2. `jwt({ jwks: { jwksPath: "/api/auth/jwks" } })`: Signs short-lived stateless JWTs (`exp <= 300s`) for backend API calls and exposes public keys for FastAPI verification without database session lookups on every SSE tick.
  3. `nextCookies()`: Kept **last** in the plugins array so Next.js 16 Server Actions propagate `Set-Cookie` headers properly.

### 3.2 FastAPI JWKS Dependency (`apps/api/src/verigreen_api/dependencies/auth.py`)

FastAPI stays decoupled from TypeScript auth internals by verifying incoming `Authorization: Bearer <token>` headers using standard remote JWKS:

- **Bypass Gate:** When `settings.demo_zero_key_mode` is `True` and `settings.auth_enforcement == "none"`, routes fall back cleanly to the hackathon demo `AppContainer` without breaking existing unauthenticated tests.
- **Production Enforcement (`auth_enforcement == "jwks"`):**
  - Fetches and caches JWKS from `NEON_AUTH_JWKS_URL` (`/.well-known/jwks.json`, or `BETTER_AUTH_JWKS_URL` when self-hosted).
  - Validates `issuer`, `audience`, signature algorithm (`EdDSA`/`RS256`), and token expiry.
  - Injects a typed `VerifiedPrincipal(user_id, org_id, agent_type)` into `/underwrite`, `/underwrite/{application_id}/consent`, `/evidence/presign`, and `/simulate`, rejecting borrower consent if `principal.user_id != application.owner_user_id`.
- **Least-Privilege Ontology Boundary Preserved:** Better Auth users **never** bypass `verigreen_ontology_ro` (15s read-only timeout, ADR-008) when querying the Certified Ledger drawer.

## 4. MinIO / S3 Evidence Object Storage Design (`compose.yaml` + `apps/api/`)

### 4.1 Local Dev Parity vs. Cloud Production

- **Compose Profile (`compose.yaml`):** Add `minio` (and a one-shot `minio-init` bucket bootstrapper) behind `profiles: ["storage"]` so `docker compose up -d` still launches fast for hackathon demos, while `docker compose --profile storage up -d` boots full local S3 parity (`http://minio:9000`).
- **Cloud Cutover:** Zero application code changes between MinIO, AWS S3, and Cloudflare R2 by routing all storage calls through `boto3` configured with `endpoint_url=settings.s3_endpoint_url` and `Config(signature_version="s3v4", s3={"addressing_style": "path" if is_minio else "virtual"})`.

### 4.2 Guardrails and Additive PostgreSQL Schema Extensions

Every binary artifact passes strict pre-upload and post-upload controls before Phase 2 OCR extraction runs:

1. **Presign Validation (`POST /api/v1/evidence/presign`):** Enforces byte cap (`<= 10 MB`), MIME allowlist (`image/jpeg`, `image/png`, `application/pdf`, `audio/webm`), and deterministic key prefix (`tenants/{org_id}/applications/{application_id}/{uuid4}.{ext}`).
2. **Server-Side Checksum and EXIF Verification:** Before running OCR or `SK_*` forensic rules, `apps/api` downloads from `endpoint_url` via private Docker/VPC network, asserts `SHA-256(bytes) == client_declared_sha256`, scans PDFs for active scripts/archive bombs (`verigreen_guards.input_guard`), and extracts real image EXIF metadata to feed `SK_REPLAY` and `has_editing_software_exif`.
3. **Immutable `resources.metadata` JSONB Contract (`packages/verigreen-db/sql/schema.sql`):** No breaking table rewrites are required; `resources.metadata` records:
   - `object_uri`: Canonical bucket URI (`s3://verigreen-proofs-prod/...`)
   - `object_sha256`: 64-character hex digest verified at ingest and included in canonical `rea_events` payloads
   - `object_size_bytes`: Integer byte count
   - `kms_key_id`: Server-side encryption key alias (`SSE-KMS` / SSE-S3)
   - `retention_tier`: Object Lock `COMPLIANCE` mode horizon (7 years for regulated credit files)

## 5. Phased Production Rollout Checklist

| Phase | Milestone | Environment Flags | Acceptance Gate |
| :--- | :--- | :--- | :--- |
| **Phase 0 (Current)** | Hackathon Zero-Key Workbench | `DEMO_ZERO_KEY_MODE=true`, `AUTH_ENFORCEMENT=none`, `STORAGE_BACKEND=inline` | All 4 signed replays, Gold-30 evals (`30/30`), and 100% pure-domain coverage pass with zero external dependencies. |
| **Phase 1 (Days 1-15)** | Better Auth + PostgreSQL `auth` Schema | `AUTH_ENFORCEMENT=optional_jwks` | Next.js `/api/auth/jwks` live; `POST /consent` verifies principal match while `/replay` stays public for reviewers. |
| **Phase 2 (Days 16-30)** | MinIO Local + S3v4 Presigned Pipeline | `STORAGE_BACKEND=minio`, `--profile storage` | Raw receipt PDFs/audio stream via presigned PUT; `object_sha256` matches `resources.metadata` and `rea_events.record_hash`. |
| **Phase 3 (Days 31-60)** | Cloud S3/R2 WORM + Bank SSO Enforcement | `DEMO_ZERO_KEY_MODE=false`, `AUTH_ENFORCEMENT=jwks`, `STORAGE_BACKEND=s3` | KMS encryption + Object Lock active; cross-tenant authorization tests pass `100%`; `verify_chain()` traces back to immutable raw binary proofs. |

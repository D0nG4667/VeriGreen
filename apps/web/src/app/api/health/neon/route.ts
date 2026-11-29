import { isNeonAuthConfigured } from "@/lib/auth/server";
import { getNeonPgPool, isNeonPostgresConfigured } from "@/lib/neon-db";
import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

export async function GET(): Promise<Response> {
  const postgresConfigured = isNeonPostgresConfigured();
  const authConfigured = isNeonAuthConfigured();

  let dbConnected = false;
  let pgvectorEnabled = false;
  let sovereignCount: number | null = null;
  let dbErrorCode: string | null = null;

  if (postgresConfigured) {
    try {
      const pool = getNeonPgPool();
      const dbMeta = await pool.query<{ pgvector_enabled: boolean }>(
        "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector') AS pgvector_enabled",
      );
      dbConnected = true;
      pgvectorEnabled = Boolean(dbMeta.rows[0]?.pgvector_enabled);

      const tblCheck = await pool.query<{ exists: boolean }>(
        "SELECT to_regclass('public.country_latest_quadrant') IS NOT NULL AS exists",
      );
      if (tblCheck.rows[0]?.exists) {
        const countRes = await pool.query<{ total: string }>(
          "SELECT COUNT(*)::text AS total FROM public.country_latest_quadrant",
        );
        sovereignCount = Number.parseInt(countRes.rows[0]?.total ?? "0", 10);
      }
    } catch (err) {
      console.error("[health/neon] PostgreSQL check failed", err);
      dbErrorCode = "database_unavailable";
    }
  }

  let authReachable = false;
  if (authConfigured && process.env.NEON_AUTH_BASE_URL) {
    try {
      const normalizedBase = process.env.NEON_AUTH_BASE_URL.trim().replace(/\/+$/, "");
      const jwksTarget =
        process.env.NEON_AUTH_JWKS_URL?.trim() || `${normalizedBase}/.well-known/jwks.json`;
      const res = await fetch(jwksTarget, {
        cache: "no-store",
        signal: AbortSignal.timeout(3_000),
      });
      authReachable = res.ok;
    } catch (err) {
      console.error("[health/neon] Neon Auth JWKS check failed", err);
      authReachable = false;
    }
  }

  const ok = (!postgresConfigured || dbConnected) && (!authConfigured || authReachable);
  return NextResponse.json(
    {
      status: ok ? "ok" : "degraded",
      postgres: {
        configured: postgresConfigured,
        connected: dbConnected,
        pgvectorEnabled,
        sovereignCount,
        error: dbErrorCode,
      },
      auth: {
        configured: authConfigured,
        reachable: authReachable,
      },
    },
    { status: ok ? 200 : 503 },
  );
}

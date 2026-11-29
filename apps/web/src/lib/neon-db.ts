import { Pool } from "pg";

const LOCAL_HOSTNAMES = new Set(["localhost", "127.0.0.1", "::1", "[::1]", "postgres"]);

declare global {
  var __verigreenPgPool: Pool | undefined;
}

/**
 * Normalize SQLAlchemy or legacy Postgres URLs to standard libpq `postgresql://` for node-postgres.
 */
export function normalizeNodePostgresUrl(rawUrl: string): string {
  return rawUrl.trim().replace(/^postgres(?:ql)?(?:\+[a-z0-9_]+)?(?=:\/\/)/i, "postgresql");
}

/**
 * Return true when a Postgres connection string is configured for Next.js server routes.
 */
export function isNeonPostgresConfigured(): boolean {
  return Boolean(process.env.DATABASE_URL?.trim());
}

/**
 * Return a lazily initialized singleton pg.Pool bound to pooled DATABASE_URL.
 * Uses parsed hostname checks for local/Docker vs verified TLS for managed Neon Postgres.
 */
export function getNeonPgPool(): Pool {
  const rawConnection = process.env.DATABASE_URL?.trim();
  if (!rawConnection) {
    throw new Error("DATABASE_URL is not configured in the Next.js server environment.");
  }
  const connectionString = normalizeNodePostgresUrl(rawConnection);
  if (!globalThis.__verigreenPgPool) {
    const parsed = new URL(connectionString);
    const hostname = parsed.hostname.toLowerCase();
    const sslMode = parsed.searchParams.get("sslmode")?.toLowerCase();
    const useTls = sslMode !== "disable" && !LOCAL_HOSTNAMES.has(hostname);
    globalThis.__verigreenPgPool = new Pool({
      connectionString,
      max: 5,
      idleTimeoutMillis: 10_000,
      connectionTimeoutMillis: 5_000,
      ssl: useTls ? { rejectUnauthorized: true } : undefined,
    });
  }
  return globalThis.__verigreenPgPool;
}

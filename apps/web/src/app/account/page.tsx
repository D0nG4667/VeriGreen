import { SignOutButton } from "@/app/account/SignOutButton";
import { getNeonAuth, isNeonAuthConfigured } from "@/lib/auth/server";
import { getNeonPgPool, isNeonPostgresConfigured } from "@/lib/neon-db";
import Link from "next/link";

export const dynamic = "force-dynamic";

export default async function AccountPage() {
  const authConfigured = isNeonAuthConfigured();
  const dbConfigured = isNeonPostgresConfigured();

  let userEmail: string | null = null;
  let userName: string | null = null;
  let userId: string | null = null;

  if (authConfigured) {
    try {
      const { data: session } = await getNeonAuth().getSession();
      userEmail = session?.user?.email ?? null;
      userName = session?.user?.name ?? null;
      userId = session?.user?.id ?? null;
    } catch {
      userEmail = null;
    }
  }

  let dbName: string | null = null;
  let sovereignCount: number | null = null;
  if (dbConfigured) {
    try {
      const pool = getNeonPgPool();
      const res = await pool.query<{ db_name: string }>("SELECT current_database() AS db_name");
      dbName = res.rows[0]?.db_name ?? null;
      const tbl = await pool.query<{ exists: boolean }>(
        "SELECT to_regclass('public.country_latest_quadrant') IS NOT NULL AS exists",
      );
      if (tbl.rows[0]?.exists) {
        const cnt = await pool.query<{ total: string }>(
          "SELECT COUNT(*)::text AS total FROM public.country_latest_quadrant",
        );
        sovereignCount = Number.parseInt(cnt.rows[0]?.total ?? "0", 10);
      }
    } catch {
      dbName = null;
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div className="rounded-xl border border-vg-border-200 bg-white p-6">
        <p className="text-xs font-semibold tracking-wide text-vg-emerald-700 uppercase">
          Neon Auth &amp; Lakebase Postgres Status
        </p>
        <h1 className="mt-1 text-xl font-bold text-vg-forest-950">
          Pilot Tenant Identity &amp; Database Session
        </h1>

        {!authConfigured ? (
          <div className="mt-4 rounded-lg border border-vg-border-200 bg-vg-surface-50 p-4 text-xs text-vg-ink-700">
            Neon Auth environment variables are not configured in this build. Zero-Key Judge Replay
            mode remains active on the main split-screen workbench.
          </div>
        ) : userEmail ? (
          <dl className="mt-4 grid gap-3 rounded-lg border border-vg-emerald-500/40 bg-vg-surface-50 p-4 text-xs sm:grid-cols-2">
            <div>
              <dt className="text-vg-ink-600">Signed-In Name</dt>
              <dd className="font-semibold text-vg-forest-950">{userName ?? "VeriGreen Pilot"}</dd>
            </div>
            <div>
              <dt className="text-vg-ink-600">Email</dt>
              <dd className="font-mono text-vg-forest-950">{userEmail}</dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="text-vg-ink-600">Principal ID</dt>
              <dd className="font-mono text-vg-ink-700">{userId}</dd>
            </div>
            <div className="sm:col-span-2 pt-1">
              <SignOutButton />
            </div>
          </dl>
        ) : (
          <div className="mt-4 flex items-center justify-between rounded-lg border border-vg-border-200 bg-vg-surface-50 p-4">
            <p className="text-xs text-vg-ink-700">Not signed in to Managed Better Auth.</p>
            <Link
              href="/auth/sign-in"
              className="rounded-md bg-vg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white"
            >
              Sign In
            </Link>
          </div>
        )}

        <div className="mt-4 rounded-lg border border-vg-border-200 bg-white p-4 text-xs">
          <p className="font-semibold text-vg-forest-950">Lakebase Postgres Connection</p>
          <p className="mt-1 font-mono text-vg-ink-700">
            {dbName
              ? `Connected to ${dbName}${sovereignCount !== null ? ` (${sovereignCount} sovereign rows seeded)` : ""}`
              : dbConfigured
                ? "Configured via DATABASE_URL (connection pending)"
                : "Offline fixture parity active (DATABASE_URL unset)"}
          </p>
        </div>
      </div>
    </div>
  );
}

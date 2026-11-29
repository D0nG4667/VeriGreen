import { type NeonAuth, createNeonAuth } from "@neon/auth/next/server";

const MIN_COOKIE_SECRET_LENGTH = 32;
const PLACEHOLDER_SECRET_PREFIXES = ["replace-with-", "change-me", "your-secret"] as const;

type NeonAuthMiddleware = ReturnType<NeonAuth["middleware"]>;

declare global {
  var __verigreenNeonAuth: NeonAuth | undefined;
  var __verigreenNeonAuthMiddleware: NeonAuthMiddleware | undefined;
}

const PUBLIC_ROUTES = [
  "/",
  "/apply",
  "/simulator",
  "/trace",
  "/ontology",
  "/use-cases",
  "/api/health/neon",
];

function normalizeBaseUrl(raw: string): string {
  const trimmed = raw.trim().replace(/\/+$/, "");
  const parsed = new URL(trimmed);
  if (parsed.protocol !== "https:" && parsed.protocol !== "http:") {
    throw new Error("NEON_AUTH_BASE_URL must use http or https.");
  }
  return trimmed;
}

function isPlaceholderSecret(secret: string): boolean {
  const lower = secret.toLowerCase();
  if (PLACEHOLDER_SECRET_PREFIXES.some((prefix) => lower.startsWith(prefix))) {
    return true;
  }
  return new Set(secret).size < 8;
}

/**
 * Return true when authentication service URL and non-placeholder >=32 char cookie secret are set.
 */
export function isNeonAuthConfigured(): boolean {
  const rawBaseUrl = process.env.NEON_AUTH_BASE_URL?.trim() ?? "";
  const secret = process.env.NEON_AUTH_COOKIE_SECRET?.trim() ?? "";
  if (!rawBaseUrl || secret.length < MIN_COOKIE_SECRET_LENGTH || isPlaceholderSecret(secret)) {
    return false;
  }
  try {
    normalizeBaseUrl(rawBaseUrl);
    return true;
  } catch {
    return false;
  }
}

/**
 * Lazily instantiate the Neon Auth Next.js server client so CI builds succeed
 * cleanly without runtime secrets in the environment.
 */
export function getNeonAuth(): NeonAuth {
  const rawBaseUrl = process.env.NEON_AUTH_BASE_URL?.trim();
  const secret = process.env.NEON_AUTH_COOKIE_SECRET?.trim();
  if (
    !rawBaseUrl ||
    !secret ||
    secret.length < MIN_COOKIE_SECRET_LENGTH ||
    isPlaceholderSecret(secret)
  ) {
    throw new Error(
      "Neon Auth requires a valid NEON_AUTH_BASE_URL and a random >=32-character NEON_AUTH_COOKIE_SECRET.",
    );
  }
  const baseUrl = normalizeBaseUrl(rawBaseUrl);
  if (!globalThis.__verigreenNeonAuth) {
    globalThis.__verigreenNeonAuth = createNeonAuth({
      baseUrl,
      cookies: {
        secret,
        sessionDataTtl: 300,
      },
    });
  }
  return globalThis.__verigreenNeonAuth;
}

/**
 * Lazily construct and cache the Next.js proxy middleware preserving zero-key public routes.
 */
export function getNeonAuthMiddleware(): NeonAuthMiddleware {
  if (!globalThis.__verigreenNeonAuthMiddleware) {
    globalThis.__verigreenNeonAuthMiddleware = getNeonAuth().middleware({
      loginUrl: "/auth/sign-in",
      publicRoutes: PUBLIC_ROUTES,
    });
  }
  return globalThis.__verigreenNeonAuthMiddleware;
}

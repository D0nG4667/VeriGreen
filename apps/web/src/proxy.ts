import { getNeonAuthMiddleware, isNeonAuthConfigured } from "@/lib/auth/server";
import { type NextRequest, NextResponse } from "next/server";

export async function proxy(request: NextRequest): Promise<NextResponse> {
  if (!isNeonAuthConfigured()) {
    return NextResponse.next();
  }
  const middleware = getNeonAuthMiddleware();
  return middleware(request);
}

export const config = {
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|robots.txt|sitemap.xml|manifest.webmanifest|brand/|api/auth).*)",
  ],
};

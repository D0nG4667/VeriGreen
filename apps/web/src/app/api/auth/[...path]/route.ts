import { getNeonAuth, isNeonAuthConfigured } from "@/lib/auth/server";
import { NextResponse } from "next/server";

type RouteContext = {
  params: Promise<{ path: string[] }>;
};

async function handleAuthMethod(
  method: "GET" | "POST" | "PUT" | "DELETE" | "PATCH",
  request: Request,
  context: RouteContext,
): Promise<Response> {
  if (!isNeonAuthConfigured()) {
    return NextResponse.json(
      {
        error:
          "Neon Auth is not configured (set NEON_AUTH_BASE_URL and >=32-char NEON_AUTH_COOKIE_SECRET).",
      },
      { status: 503 },
    );
  }
  const handlers = getNeonAuth().handler();
  return handlers[method](request, context);
}

export async function GET(request: Request, context: RouteContext): Promise<Response> {
  return handleAuthMethod("GET", request, context);
}

export async function POST(request: Request, context: RouteContext): Promise<Response> {
  return handleAuthMethod("POST", request, context);
}

export async function PUT(request: Request, context: RouteContext): Promise<Response> {
  return handleAuthMethod("PUT", request, context);
}

export async function DELETE(request: Request, context: RouteContext): Promise<Response> {
  return handleAuthMethod("DELETE", request, context);
}

export async function PATCH(request: Request, context: RouteContext): Promise<Response> {
  return handleAuthMethod("PATCH", request, context);
}

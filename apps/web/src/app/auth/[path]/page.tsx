import { isNeonAuthConfigured } from "@/lib/auth/server";
import { notFound } from "next/navigation";
import { AuthForm } from "./AuthForm";

export const dynamic = "force-dynamic";

export default async function AuthRoutePage({
  params,
}: {
  params: Promise<{ path: string }>;
}) {
  const { path } = await params;
  if (path !== "sign-in" && path !== "sign-up") {
    notFound();
  }
  return <AuthForm mode={path} authConfigured={isNeonAuthConfigured()} />;
}

import type { Metadata } from "next";

import AuthShell from "@/components/ui/AuthShell";

import ResetForm from "./ResetForm";

export const metadata: Metadata = { title: "Choose a new password" };

/** Opened from the reset email: /auth/reset?uid=...&token=... */
export default async function ResetPasswordPage({ searchParams }: PageProps<"/auth/reset">) {
  const { uid, token } = await searchParams;
  return (
    <AuthShell eyebrow="Reset password" title="New password">
      <ResetForm uid={typeof uid === "string" ? uid : ""} token={typeof token === "string" ? token : ""} />
    </AuthShell>
  );
}

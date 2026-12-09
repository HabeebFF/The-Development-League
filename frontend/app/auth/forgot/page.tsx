import type { Metadata } from "next";

import AuthShell from "@/components/ui/AuthShell";

import ForgotForm from "./ForgotForm";

export const metadata: Metadata = { title: "Forgot password" };

export default function ForgotPasswordPage() {
  return (
    <AuthShell eyebrow="Locked out?" title="Reset password">
      <ForgotForm />
    </AuthShell>
  );
}

import type { Metadata } from "next";

import { SetupPasswordScreen } from "@/features/auth/setup-password-screen";

export const metadata: Metadata = { title: "Set your password" };

export default function SetupPasswordPage() {
  return <SetupPasswordScreen />;
}

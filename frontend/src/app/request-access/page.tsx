import type { Metadata } from "next";

import { RequestAccessScreen } from "@/features/auth/request-access-screen";

export const metadata: Metadata = { title: "Request access" };

export default function RequestAccessPage() {
  return <RequestAccessScreen />;
}

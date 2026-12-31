import type { Metadata } from "next";

import { AccessRequestsScreen } from "@/features/access-requests/access-requests-screen";

export const metadata: Metadata = { title: "Access Requests" };

export default function AccessRequestsPage() {
  return <AccessRequestsScreen />;
}

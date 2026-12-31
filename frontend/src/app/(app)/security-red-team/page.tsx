import type { Metadata } from "next";
import { SecurityScreen } from "@/features/security/security-screen";
export const metadata: Metadata = { title: "Security & Red Team" };
export default function Page() { return <SecurityScreen />; }

import type { Metadata } from "next";
import { PerformanceScreen } from "@/features/performance/performance-screen";
export const metadata: Metadata = { title: "Performance & Cost" };
export default function Page() { return <PerformanceScreen />; }

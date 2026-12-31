import type { Metadata } from "next";
import { ExecutionsScreen } from "@/features/executions/executions-screen";
export const metadata: Metadata = { title: "Execution Details" };
export default function Page() { return <ExecutionsScreen />; }

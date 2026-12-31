import type { Metadata } from "next";
import { AgentTestingScreen } from "@/features/agent-testing/agent-testing-screen";
export const metadata: Metadata = { title: "Agent Testing" };
export default function Page() { return <AgentTestingScreen />; }

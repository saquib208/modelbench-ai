import type { Metadata } from "next";

import { LandingScreen } from "@/features/landing/landing-screen";

export const metadata: Metadata = {
  title: "AI quality engineering workspace",
  description:
    "Benchmark models and applications, evaluate RAG and agents, run red-team tests and gate AI releases with evidence in one workspace.",
};

export default function LandingPage() {
  return <LandingScreen />;
}

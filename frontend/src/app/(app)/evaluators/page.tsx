import type { Metadata } from "next";
import { EvaluatorsScreen } from "@/features/evaluators/evaluators-screen";
export const metadata: Metadata = { title: "Evaluators" };
export default function Page() { return <EvaluatorsScreen />; }

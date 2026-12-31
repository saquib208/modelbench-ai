import type { Metadata } from "next";
import { ComparisonsScreen } from "@/features/comparisons/comparisons-screen";
export const metadata: Metadata = { title: "Comparisons" };
export default function Page() { return <ComparisonsScreen />; }

import type { Metadata } from "next";
import { BenchmarkStudioScreen } from "@/features/benchmark-studio/benchmark-studio-screen";
export const metadata: Metadata = { title: "Benchmark Studio" };
export default function Page() { return <BenchmarkStudioScreen />; }

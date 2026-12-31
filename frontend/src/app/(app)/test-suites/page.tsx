import type { Metadata } from "next";
import { TestSuitesScreen } from "@/features/test-suites/test-suites-screen";
export const metadata: Metadata = { title: "Test Suites" };
export default function Page() { return <TestSuitesScreen />; }

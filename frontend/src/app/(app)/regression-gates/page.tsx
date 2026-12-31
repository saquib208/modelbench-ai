import type { Metadata } from "next";
import { RegressionScreen } from "@/features/regression/regression-screen";
export const metadata: Metadata = { title: "Regression & Release Gates" };
export default function Page() { return <RegressionScreen />; }

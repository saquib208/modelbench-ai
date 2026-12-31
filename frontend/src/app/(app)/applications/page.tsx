import type { Metadata } from "next";
import { ApplicationsScreen } from "@/features/applications/applications-screen";
export const metadata: Metadata = { title: "Applications" };
export default function Page() { return <ApplicationsScreen />; }

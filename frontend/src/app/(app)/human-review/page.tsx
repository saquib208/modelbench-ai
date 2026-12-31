import type { Metadata } from "next";
import { HumanReviewScreen } from "@/features/human-review/human-review-screen";
export const metadata: Metadata = { title: "Human Review" };
export default function Page() { return <HumanReviewScreen />; }

import type { Metadata } from "next";
import { RagTestingScreen } from "@/features/rag-testing/rag-testing-screen";
export const metadata: Metadata = { title: "RAG Testing" };
export default function Page() { return <RagTestingScreen />; }

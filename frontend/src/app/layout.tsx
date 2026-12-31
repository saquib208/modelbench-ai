import type { Metadata, Viewport } from "next";
import { Lato, Poppins, Source_Code_Pro } from "next/font/google";
import type { ReactNode } from "react";

import { ToastProvider } from "@/components/ui/toast";
import { AuthProvider } from "@/features/auth/auth-provider";

import "./globals.css";

const poppins = Poppins({
  subsets: ["latin"],
  weight: ["600"],
  variable: "--font-poppins",
  display: "swap",
});

const lato = Lato({
  subsets: ["latin"],
  weight: ["400", "700"],
  variable: "--font-lato",
  display: "swap",
});

const sourceCodePro = Source_Code_Pro({
  subsets: ["latin"],
  weight: ["400", "500"],
  variable: "--font-source-code-pro",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "ModelBench AI",
    template: "%s — ModelBench AI",
  },
  description:
    "AI quality engineering, evaluation, benchmarking, and observability platform.",
  applicationName: "ModelBench AI",
};

export const viewport: Viewport = {
  themeColor: "#F5F6F4",
  colorScheme: "light",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: ReactNode;
}>) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${poppins.variable} ${lato.variable} ${sourceCodePro.variable}`}
    >
      <body suppressHydrationWarning className="bg-surface font-body text-body-md text-on-surface antialiased">
        <ToastProvider>
          <AuthProvider>{children}</AuthProvider>
        </ToastProvider>
      </body>
    </html>
  );
}

import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import type { ReactNode } from "react";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-jetbrains-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Patram-Veritas | BharatGen Hackathon 2026 — Track 3: Zero Silent Errors",
  description:
    "Trustworthy document extraction, calibrated ACCEPT/REVIEW/ABSTAIN selective verification, 32,768-token long-PDF retrieval, and 3-layer indirect prompt-injection defense for BharatGen Patram 1.5.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${inter.variable} ${jetbrainsMono.variable}`}>
      <body className="min-h-screen bg-[#FAF9F6] font-sans text-slate-900 antialiased selection:bg-orange-100 selection:text-orange-900">
        {children}
      </body>
    </html>
  );
}

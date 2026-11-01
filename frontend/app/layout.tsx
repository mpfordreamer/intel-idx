import type { Metadata } from "next";
import "./globals.css";
import { I18nProvider } from "../lib/i18n";

export const metadata: Metadata = {
  title: "IDX-Intel AI & US-Intel AI — Indonesia (IDX) & Wall Street Market Intelligence",
  description:
    "Autonomous AI Agents for Indonesia (BEI) Corporate Actions, Top 200 Konglomerat Tracking, and Wall Street (S&P 500 & NASDAQ) Sector Intelligence with Real-time WhatsApp Alerting.",
  icons: {
    icon: 'data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><text y=".9em" font-size="90">💸</text></svg>',
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="id" className="dark">
      <body className="font-inter antialiased bg-[#090D16] text-[#F1F5F9] min-h-screen">
        <I18nProvider>{children}</I18nProvider>
      </body>
    </html>
  );
}

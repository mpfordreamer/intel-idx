"use client";

import React, { useEffect, useState } from "react";
import { Navbar } from "../components/layout/Navbar";
import { Footer } from "../components/layout/Footer";
import { HeroSection } from "../components/home/HeroSection";
import { ProblemTimeline } from "../components/home/ProblemTimeline";
import { FilterSection } from "../components/home/FilterSection";
import { DeliverablesSection } from "../components/home/DeliverablesSection";
import { PricingSection } from "../components/home/PricingSection";
import { FaqAccordion } from "../components/home/FaqAccordion";
import { macroService } from "../services/macroService";
import { idxService } from "../services/idxService";
import { TrendUp, Coins, ChartBar } from "@phosphor-icons/react";

export default function HomePage() {
  const [macroOverview, setMacroOverview] = useState<any>(null);
  const [sectors, setSectors] = useState<any[]>([]);

  useEffect(() => {
    // Non-blocking background fetch for live tickers
    macroService
      .getMacroOverview()
      .then((data) => setMacroOverview(data))
      .catch((err) => console.debug("Live macro overview offline/pending:", err));

    idxService
      .getSectors()
      .then((res) => {
        if (res && res.recommendations) {
          setSectors(res.recommendations.slice(0, 4));
        }
      })
      .catch((err) => console.debug("Sectors overview offline/pending:", err));
  }, []);

  return (
    <main className="min-h-screen flex flex-col bg-[#090D16]">
      <Navbar />

      {/* Hero Section */}
      <HeroSection />

      {/* Live Market Barometer Widget (if loaded) */}
      {macroOverview && (
        <div className="max-w-6xl mx-auto px-4 -mt-6 mb-12 w-full">
          <div className="glass-card p-4 md:p-6 grid grid-cols-1 md:grid-cols-3 gap-4 border-slate-700/60 shadow-[0_10px_30px_rgba(0,0,0,0.5)]">
            {/* Gold */}
            <div className="flex items-center gap-4 p-3 rounded-xl bg-slate-900/60 border border-slate-800">
              <div className="w-12 h-12 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-400 flex items-center justify-center">
                <Coins size={24} weight="fill" />
              </div>
              <div>
                <div className="text-xs text-slate-400 font-semibold uppercase">
                  Spot Gold (XAU/USD)
                </div>
                <div className="text-lg font-outfit font-bold text-white">
                  ${macroOverview.gold_xauusd?.spot_price_usd || "4,017.41"}
                </div>
                <div className="text-xs font-semibold text-emerald-400">
                  {macroOverview.gold_xauusd?.recommendation || "BUY"}
                </div>
              </div>
            </div>

            {/* Bitcoin */}
            <div className="flex items-center gap-4 p-3 rounded-xl bg-slate-900/60 border border-slate-800">
              <div className="w-12 h-12 rounded-xl bg-orange-500/10 border border-orange-500/30 text-orange-400 flex items-center justify-center">
                <TrendUp size={24} weight="bold" />
              </div>
              <div>
                <div className="text-xs text-slate-400 font-semibold uppercase">
                  Bitcoin (BTC/USD)
                </div>
                <div className="text-lg font-outfit font-bold text-white">
                  ${macroOverview.bitcoin_btcusd?.spot_price_usd?.toLocaleString() || "68,420"}
                </div>
                <div className="text-xs font-semibold text-emerald-400">
                  {macroOverview.bitcoin_btcusd?.recommendation || "STRONG BUY AKUMULASI"}
                </div>
              </div>
            </div>

            {/* Top Sector */}
            <div className="flex items-center gap-4 p-3 rounded-xl bg-slate-900/60 border border-slate-800">
              <div className="w-12 h-12 rounded-xl bg-[#E1242E]/10 border border-[#E1242E]/30 text-[#E1242E] flex items-center justify-center">
                <ChartBar size={24} weight="fill" />
              </div>
              <div>
                <div className="text-xs text-slate-400 font-semibold uppercase">
                  Top Sektor IDX
                </div>
                <div className="text-lg font-outfit font-bold text-white">
                  {sectors[0]?.display_name || "Financials (Keuangan)"}
                </div>
                <div className="text-xs font-semibold text-emerald-400">
                  {sectors[0]?.recommendation || "OVERWEIGHT"}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Problem Timeline */}
      <ProblemTimeline />

      {/* Filter / Qualification */}
      <FilterSection />

      {/* Deliverables / Features */}
      <DeliverablesSection />

      {/* Pricing / Lifetime Free */}
      <PricingSection />

      {/* FAQ Accordion */}
      <FaqAccordion />

      {/* Global Footer */}
      <Footer />
    </main>
  );
}


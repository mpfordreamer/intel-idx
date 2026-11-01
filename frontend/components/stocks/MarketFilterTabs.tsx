"use client";

import React from "react";
import { useTranslation } from "../../lib/i18n";
import { MarketType } from "../../types/stockGrid.types";
import { Globe, Buildings, CurrencyBtc, Coins, Scales } from "@phosphor-icons/react";

interface MarketFilterTabsProps {
  currentMarket: MarketType;
  onSelectMarket: (market: MarketType) => void;
  counts?: Partial<Record<MarketType, number>>;
}

export const MarketFilterTabs: React.FC<MarketFilterTabsProps> = ({
  currentMarket,
  onSelectMarket,
  counts,
}) => {
  const { t } = useTranslation();

  const tabs: { key: MarketType; label: string; icon: React.ReactNode; badge?: string }[] = [
    { key: "all", label: t("stocks.tabs.all"), icon: <Globe size={16} /> },
    { key: "idx", label: t("stocks.tabs.idx"), icon: <Buildings size={16} />, badge: "955" },
    { key: "us", label: t("stocks.tabs.us"), icon: <Buildings size={16} />, badge: "503" },
    { key: "btc", label: t("stocks.tabs.btc"), icon: <CurrencyBtc size={16} /> },
    { key: "xau", label: t("stocks.tabs.xau"), icon: <Coins size={16} /> },
    { key: "congress", label: t("stocks.tabs.congress"), icon: <Scales size={16} />, badge: "STOCK Act" },
  ];

  return (
    <div className="flex items-center gap-2 overflow-x-auto pb-2 scrollbar-none w-full">
      {tabs.map((tab) => {
        const isActive = currentMarket === tab.key;
        return (
          <button
            key={tab.key}
            type="button"
            onClick={() => onSelectMarket(tab.key)}
            className={`flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-semibold whitespace-nowrap transition-all border ${
              isActive
                ? "bg-[#E1242E] text-white border-[#E1242E] shadow-md shadow-[#E1242E]/20"
                : "bg-slate-900/60 border-slate-800 text-slate-300 hover:text-white hover:border-slate-700 hover:bg-slate-900"
            }`}
          >
            <span className={isActive ? "text-white" : "text-slate-400"}>
              {tab.icon}
            </span>
            <span>{tab.label}</span>
            {tab.badge && (
              <span
                className={`text-[10px] px-1.5 py-0.2 rounded-full font-bold ${
                  isActive
                    ? "bg-white/20 text-white"
                    : "bg-slate-800 text-slate-400 border border-slate-700"
                }`}
              >
                {tab.badge}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
};

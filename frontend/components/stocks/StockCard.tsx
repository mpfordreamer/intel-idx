"use client";

import React from "react";
import { useTranslation } from "../../lib/i18n";
import { StockCardItem } from "../../types/stockGrid.types";
import { TrendUp, TrendDown, ShieldCheck, Scales, Sparkle } from "@phosphor-icons/react";

interface StockCardProps {
  stock: StockCardItem;
  onOpenDetails: (stock: StockCardItem) => void;
}

export const StockCard: React.FC<StockCardProps> = ({ stock, onOpenDetails }) => {
  const { t } = useTranslation();
  const isPositive = stock.change_24h_pct >= 0;

  // Clean recommendation headline without underscores as per Rule 4
  const cleanRec = stock.recommendation
    ? stock.recommendation.replace(/_/g, " ").replace(/\[Class:\s*|\]/g, "")
    : "HOLD WATCH";

  // Color mapping for recommendation
  const getRecBadgeClass = (rec: string) => {
    if (rec.includes("STRONG BUY") || rec.includes("AKUMULASI")) {
      return "bg-emerald-500/15 text-emerald-400 border-emerald-500/30";
    }
    if (rec.includes("BUY")) {
      return "bg-teal-500/15 text-teal-300 border-teal-500/30";
    }
    if (rec.includes("AVOID")) {
      return "bg-rose-500/15 text-rose-400 border-rose-500/30";
    }
    return "bg-amber-500/15 text-amber-300 border-amber-500/30";
  };

  const getMarketBadge = (market: string) => {
    switch (market) {
      case "IDX":
        return "bg-[#E1242E]/20 text-[#E1242E] border-[#E1242E]/40";
      case "US":
        return "bg-blue-500/20 text-blue-400 border-blue-500/40";
      case "BTC":
        return "bg-amber-500/20 text-amber-400 border-amber-500/40";
      case "XAU":
        return "bg-yellow-500/20 text-yellow-300 border-yellow-500/40";
      default:
        return "bg-slate-700 text-slate-300 border-slate-600";
    }
  };

  return (
    <div className="bg-slate-900/60 hover:bg-slate-900/90 border border-slate-800 hover:border-slate-700/80 rounded-2xl p-4 md:p-5 flex flex-col justify-between transition-all group backdrop-blur-sm relative">
      {/* Top Header: Ticker & Badges */}
      <div>
        <div className="flex items-start justify-between gap-2 mb-2">
          <div className="flex items-center gap-2">
            <span className="font-outfit font-extrabold text-lg text-white tracking-tight group-hover:text-[#E1242E] transition-colors">
              {stock.ticker}
            </span>
            <span
              className={`text-[10px] font-bold px-2 py-0.5 rounded border uppercase tracking-wider ${getMarketBadge(
                stock.market
              )}`}
            >
              {stock.market}
            </span>
          </div>

          <span
            className={`text-xs font-semibold flex items-center gap-0.5 px-2 py-0.5 rounded ${
              isPositive
                ? "text-emerald-400 bg-emerald-500/10"
                : "text-rose-400 bg-rose-500/10"
            }`}
          >
            {isPositive ? <TrendUp size={12} /> : <TrendDown size={12} />}
            {isPositive ? `+${stock.change_24h_pct.toFixed(2)}%` : `${stock.change_24h_pct.toFixed(2)}%`}
          </span>
        </div>

        {/* Company Name & Sector */}
        <div className="mb-3">
          <h4 className="text-xs md:text-sm font-semibold text-slate-200 truncate">
            {stock.company_name}
          </h4>
          <p className="text-[11px] text-slate-500 truncate mt-0.5">
            {stock.sector}
          </p>
        </div>

        {/* Special Congress Trades Pill */}
        {stock.congress_trades_count > 0 && (
          <div className="mb-3 inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md bg-purple-500/15 border border-purple-500/30 text-[10px] text-purple-300 font-medium">
            <Scales size={12} />
            <span>{stock.congress_trades_count} Transaksi Kongres AS</span>
          </div>
        )}

        {/* Price Display */}
        <div className="py-2 border-y border-slate-800/80 mb-3">
          <div className="text-[10px] text-slate-500 uppercase tracking-wider mb-0.5">
            Harga Real-Time
          </div>
          <div className="font-mono font-bold text-lg md:text-xl text-white">
            {stock.currency === "IDR" ? "Rp " : "$ "}
            {stock.price.toLocaleString("en-US", {
              minimumFractionDigits: stock.price < 100 ? 2 : 0,
              maximumFractionDigits: 2,
            })}
          </div>
        </div>

        {/* Key Metrics Grid */}
        <div className="grid grid-cols-2 gap-2 text-xs mb-3">
          <div className="bg-slate-800/40 p-2 rounded-lg border border-slate-800">
            <div className="text-[10px] text-slate-500">{t("stocks.card.pe")}</div>
            <div className="font-mono font-semibold text-slate-200">
              {stock.pe_ratio !== null ? `${stock.pe_ratio}x` : "-"}
            </div>
          </div>
          <div className="bg-slate-800/40 p-2 rounded-lg border border-slate-800">
            <div className="text-[10px] text-slate-500">{t("stocks.card.marketCap")}</div>
            <div className="font-mono font-semibold text-slate-200">
              {stock.market_cap || "-"}
            </div>
          </div>
        </div>

        {/* Economic Moat */}
        {stock.moat && (
          <div className="flex items-center gap-1.5 text-[11px] text-slate-400 mb-3">
            <ShieldCheck size={14} className="text-emerald-400 shrink-0" />
            <span className="truncate">{stock.moat.replace(/_/g, " ")}</span>
          </div>
        )}
      </div>

      {/* Footer: Rule 4 Recommendation & CTA */}
      <div className="pt-2 border-t border-slate-800/60 mt-auto">
        <div className="mb-3">
          <div className="text-[10px] text-slate-500 mb-1">
            {t("stocks.card.recommendation")}
          </div>
          <div
            className={`text-xs font-bold px-2.5 py-1 rounded-lg border flex items-center gap-1.5 ${getRecBadgeClass(
              cleanRec
            )}`}
          >
            <Sparkle size={13} className="shrink-0" />
            <span className="truncate">🎯 Rekomendasi : {cleanRec}</span>
          </div>
        </div>

        <button
          type="button"
          onClick={() => onOpenDetails(stock)}
          className="w-full py-2 px-3 rounded-xl bg-slate-800 hover:bg-[#E1242E] text-slate-200 hover:text-white text-xs font-semibold transition-all border border-slate-700/80 hover:border-[#E1242E] text-center"
        >
          {t("stocks.card.details")}
        </button>
      </div>
    </div>
  );
};

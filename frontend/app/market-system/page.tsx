"use client";

import React, { useState, useEffect, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { DashboardNavbar } from "../../components/layout/DashboardNavbar";
import { Footer } from "../../components/layout/Footer";
import { MarketChartHero } from "../../components/stocks/MarketChartHero";
import { StockSearchBar } from "../../components/stocks/StockSearchBar";
import { MarketFilterTabs } from "../../components/stocks/MarketFilterTabs";
import { StockCardGrid } from "../../components/stocks/StockCardGrid";
import { StockDetailModal } from "../../components/stocks/StockDetailModal";
import { stockGridService } from "../../services/stockGridService";
import {
  StockCardItem,
  MarketBarometerItem,
  MarketType,
} from "../../types/stockGrid.types";
import { useTranslation } from "../../lib/i18n";
import { Sparkle, ChartPolar } from "@phosphor-icons/react";

function MarketSystemDashboardContent() {
  const { t } = useTranslation();
  const searchParams = useSearchParams();

  // Filters and state
  const rawMarket = searchParams.get("market");
  const initialMarket: MarketType =
    rawMarket === "macro" ? "all" : (rawMarket as MarketType) || "all";

  const [currentMarket, setCurrentMarket] = useState<MarketType>(initialMarket);
  const [searchQuery, setSearchQuery] = useState("");
  const [page, setPage] = useState(1);

  // Data states
  const [barometerItems, setBarometerItems] = useState<MarketBarometerItem[]>([]);
  const [selectedBarometerTicker, setSelectedBarometerTicker] = useState("SPX");

  const [stocks, setStocks] = useState<StockCardItem[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [isLoading, setIsLoading] = useState(true);

  // Selected stock for detail modal
  const [activeStock, setActiveStock] = useState<StockCardItem | null>(null);

  // Sync market with URL searchParams if URL changes
  useEffect(() => {
    const marketParam = searchParams.get("market");
    if (marketParam) {
      if (marketParam === "macro") {
        setCurrentMarket("all");
      } else if (["all", "idx", "us", "btc", "xau", "congress"].includes(marketParam)) {
        setCurrentMarket(marketParam as MarketType);
      }
    }
  }, [searchParams]);

  // Load Market Barometer (4 Assets)
  useEffect(() => {
    stockGridService.getMarketBarometer().then((items) => {
      setBarometerItems(items);
      if (items.length > 0 && !selectedBarometerTicker) {
        setSelectedBarometerTicker(items[0].ticker);
      }
    });
  }, [selectedBarometerTicker]);

  // Load Paginated Stocks Feed
  useEffect(() => {
    let isSubscribed = true;
    setIsLoading(true);

    const timer = setTimeout(() => {
      stockGridService
        .browseStocks({
          market: currentMarket,
          q: searchQuery,
          page: page,
          limit: 20,
        })
        .then((res) => {
          if (isSubscribed) {
            const list = res.rows || res.items || [];
            const count = res.total_items ?? res.total_count ?? list.length;
            setStocks(list);
            setTotalCount(count);
            setTotalPages(res.total_pages || 1);
            setIsLoading(false);
          }
        })
        .catch(() => {
          if (isSubscribed) {
            setStocks([]);
            setIsLoading(false);
          }
        });
    }, 150);

    return () => {
      isSubscribed = false;
      clearTimeout(timer);
    };
  }, [currentMarket, searchQuery, page]);

  const handleSelectMarket = (m: MarketType) => {
    setCurrentMarket(m);
    setPage(1);
  };

  return (
    <div className="min-h-screen bg-[#090D16] text-white flex flex-col font-inter">
      {/* Dedicated 6-Option Navbar for Market System */}
      <DashboardNavbar currentMarket={currentMarket} />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 md:px-8 py-6 md:py-10">
        {/* Page Header */}
        <div className="mb-8">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full border border-[#E1242E]/40 bg-[#E1242E]/10 text-xs font-semibold text-white mb-3 backdrop-blur-sm">
            <Sparkle size={14} className="text-[#E1242E] animate-pulse" />
            <span>Market Intelligence System</span>
          </div>
          <h1 className="font-outfit font-extrabold text-2xl sm:text-3xl md:text-4xl text-white tracking-tight">
            {t("stocks.title")}
          </h1>
          <p className="text-sm md:text-base text-slate-400 mt-2 max-w-3xl">
            {t("stocks.subtitle")}
          </p>
        </div>

        {/* 1. Barometer Hero (4 Cards + 1 Main Interactive Live Chart) */}
        <MarketChartHero
          barometerItems={barometerItems}
          selectedTicker={selectedBarometerTicker}
          onSelectAsset={(ticker) => setSelectedBarometerTicker(ticker)}
        />

        {/* 2. Interactive Search & Filters Section */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-6">
          <MarketFilterTabs
            currentMarket={currentMarket}
            onSelectMarket={handleSelectMarket}
          />
          <StockSearchBar
            value={searchQuery}
            onChange={(val) => {
              setSearchQuery(val);
              setPage(1);
            }}
          />
        </div>

        {/* 3. Multi-Asset Grid Feed */}
        <StockCardGrid
          stocks={stocks}
          isLoading={isLoading}
          page={page}
          totalPages={totalPages}
          totalCount={totalCount}
          onPageChange={(p) => setPage(p)}
          onOpenDetails={(stock) => setActiveStock(stock)}
        />
      </main>

      {/* Stock Detail Modal (AI Forensics + Congress Trades + Finnhub Financials) */}
      <StockDetailModal
        stock={activeStock}
        onClose={() => setActiveStock(null)}
      />

      <Footer />
    </div>
  );
}

export default function MarketSystemPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-[#090D16] text-white flex items-center justify-center">
          <div className="text-center">
            <ChartPolar size={36} className="animate-spin text-[#E1242E] mx-auto mb-2" />
            <p className="text-xs text-slate-400 font-mono">Memuat Market System...</p>
          </div>
        </div>
      }
    >
      <MarketSystemDashboardContent />
    </Suspense>
  );
}


"use client";

import React from "react";
import { useTranslation } from "../../lib/i18n";
import { StockCardItem } from "../../types/stockGrid.types";
import { StockCard } from "./StockCard";
import { CaretLeft, CaretRight, WarningCircle } from "@phosphor-icons/react";

interface StockCardGridProps {
  stocks: StockCardItem[];
  isLoading: boolean;
  page: number;
  totalPages: number;
  totalCount: number;
  onPageChange: (newPage: number) => void;
  onOpenDetails: (stock: StockCardItem) => void;
}

export const StockCardGrid: React.FC<StockCardGridProps> = ({
  stocks,
  isLoading,
  page,
  totalPages,
  totalCount,
  onPageChange,
  onOpenDetails,
}) => {
  const { t } = useTranslation();

  // Loading skeleton state
  if (isLoading) {
    return (
      <div className="w-full">
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <div
              key={i}
              className="bg-slate-900/40 border border-slate-800 rounded-2xl p-5 animate-pulse h-80 flex flex-col justify-between"
            >
              <div>
                <div className="flex justify-between mb-4">
                  <div className="h-6 w-16 bg-slate-800 rounded" />
                  <div className="h-6 w-12 bg-slate-800 rounded" />
                </div>
                <div className="h-4 w-3/4 bg-slate-800 rounded mb-2" />
                <div className="h-3 w-1/2 bg-slate-800 rounded mb-6" />
                <div className="h-8 w-1/3 bg-slate-800 rounded mb-4" />
              </div>
              <div className="h-10 w-full bg-slate-800 rounded-xl" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  // Empty state
  if (!stocks || stocks.length === 0) {
    return (
      <div className="w-full py-16 text-center bg-slate-900/30 border border-slate-800/80 rounded-2xl p-8">
        <WarningCircle size={40} className="text-slate-600 mx-auto mb-3" />
        <h3 className="text-lg font-bold text-slate-300 mb-1">
          {t("stocks.empty")}
        </h3>
        <p className="text-sm text-slate-500 max-w-md mx-auto">
          Coba ganti filter pasar atau gunakan kata kunci pencarian lain.
        </p>
      </div>
    );
  }

  return (
    <div className="w-full">
      {/* Total count summary */}
      <div className="flex items-center justify-between text-xs text-slate-400 mb-4 px-1">
        <span>Menampilkan {stocks.length} dari {totalCount} instrumen</span>
        <span>Halaman {page} dari {totalPages || 1}</span>
      </div>

      {/* Grid Container */}
      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4 mb-8">
        {stocks.map((stock) => (
          <StockCard
            key={`${stock.market}_${stock.ticker}`}
            stock={stock}
            onOpenDetails={onOpenDetails}
          />
        ))}
      </div>

      {/* Pagination Controls */}
      {totalPages > 1 && (
        <div className="flex items-center justify-center gap-3 pt-4 border-t border-slate-800/80">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => onPageChange(page - 1)}
            className="flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold bg-slate-900/80 border border-slate-800 text-slate-300 hover:text-white hover:border-slate-700 disabled:opacity-40 disabled:cursor-not-allowed transition-all"
          >
            <CaretLeft size={14} />
            <span>{t("stocks.pagination.prev")}</span>
          </button>

          <span className="text-xs text-slate-400 font-mono px-3">
            {page} / {totalPages}
          </span>

          <button
            type="button"
            disabled={page >= totalPages}
            onClick={() => onPageChange(page + 1)}
            className="flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold bg-slate-900/80 border border-slate-800 text-slate-300 hover:text-white hover:border-slate-700 disabled:opacity-40 disabled:cursor-not-allowed transition-all"
          >
            <span>{t("stocks.pagination.next")}</span>
            <CaretRight size={14} />
          </button>
        </div>
      )}
    </div>
  );
};

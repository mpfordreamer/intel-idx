"use client";

import React, { useState, useEffect, useRef } from "react";
import { useTranslation } from "../../lib/i18n";
import { MagnifyingGlass, X, Sparkle } from "@phosphor-icons/react";
import { stockGridService } from "../../services/stockGridService";
import { AutocompleteSuggestion } from "../../types/stockGrid.types";

interface StockSearchBarProps {
  value: string;
  onChange: (val: string) => void;
  onSelectSuggestion?: (item: AutocompleteSuggestion) => void;
}

export const StockSearchBar: React.FC<StockSearchBarProps> = ({
  value,
  onChange,
  onSelectSuggestion,
}) => {
  const { t } = useTranslation();
  const inputRef = useRef<HTMLInputElement>(null);
  const [suggestions, setSuggestions] = useState<AutocompleteSuggestion[]>([]);
  const [isOpen, setIsOpen] = useState(false);
  const [selectedIndex, setSelectedIndex] = useState(-1);

  // Global hotkey '/' to focus search input
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "/" && document.activeElement !== inputRef.current) {
        e.preventDefault();
        inputRef.current?.focus();
      }
      if (e.key === "Escape") {
        setIsOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  // Debounced autocomplete query
  useEffect(() => {
    if (!value || value.trim().length < 1) {
      setSuggestions([]);
      setIsOpen(false);
      return;
    }

    const timer = setTimeout(async () => {
      try {
        const [usRes, idxRes] = await Promise.all([
          stockGridService.suggestStocks(value, "us"),
          stockGridService.suggestStocks(value, "idx"),
        ]);
        const combined = [
          ...(usRes.suggestions || []),
          ...(idxRes.suggestions || []),
        ].slice(0, 8);

        setSuggestions(combined);
        setIsOpen(combined.length > 0);
        setSelectedIndex(-1);
      } catch {
        setSuggestions([]);
      }
    }, 200);

    return () => clearTimeout(timer);
  }, [value]);

  const handleSelect = (item: AutocompleteSuggestion) => {
    onChange(item.symbol);
    setIsOpen(false);
    if (onSelectSuggestion) {
      onSelectSuggestion(item);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (!isOpen || suggestions.length === 0) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setSelectedIndex((prev) => (prev < suggestions.length - 1 ? prev + 1 : 0));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setSelectedIndex((prev) => (prev > 0 ? prev - 1 : suggestions.length - 1));
    } else if (e.key === "Enter" && selectedIndex >= 0) {
      e.preventDefault();
      handleSelect(suggestions[selectedIndex]);
    }
  };

  return (
    <div className="relative w-full max-w-2xl">
      <div className="relative flex items-center">
        <MagnifyingGlass
          size={18}
          className="absolute left-3.5 text-slate-400 pointer-events-none"
        />
        <input
          ref={inputRef}
          type="text"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={handleKeyDown}
          onFocus={() => {
            if (suggestions.length > 0) setIsOpen(true);
          }}
          placeholder={t("stocks.searchPlaceholder")}
          className="w-full pl-10 pr-20 py-2.5 rounded-xl bg-slate-900/80 border border-slate-700/80 text-white placeholder-slate-500 text-sm focus:outline-none focus:border-[#E1242E] focus:ring-1 focus:ring-[#E1242E] transition-all"
        />

        {value ? (
          <button
            type="button"
            onClick={() => {
              onChange("");
              setSuggestions([]);
              setIsOpen(false);
            }}
            className="absolute right-12 p-1 text-slate-400 hover:text-white"
          >
            <X size={14} />
          </button>
        ) : null}

        {/* Hotkey hint */}
        <kbd className="absolute right-3.5 hidden sm:inline-flex items-center px-2 py-0.5 text-[10px] font-mono text-slate-400 bg-slate-800 border border-slate-700 rounded">
          /
        </kbd>
      </div>

      {/* Autocomplete Dropdown */}
      {isOpen && suggestions.length > 0 && (
        <div className="absolute left-0 right-0 mt-1.5 bg-slate-900/95 border border-slate-700 rounded-xl shadow-2xl backdrop-blur-xl z-30 overflow-hidden">
          <div className="px-3 py-1.5 border-b border-slate-800 text-[10px] uppercase tracking-wider text-slate-500 flex items-center justify-between">
            <span>Saran Pencarian Saham</span>
            <span className="flex items-center gap-1 text-[#E1242E]">
              <Sparkle size={10} /> Fast Autocomplete
            </span>
          </div>
          <ul className="max-h-64 overflow-y-auto divide-y divide-slate-800/50">
            {suggestions.map((item, idx) => {
              const isHighlighted = idx === selectedIndex;
              return (
                <li
                  key={`${item.market}_${item.symbol}_${idx}`}
                  onClick={() => handleSelect(item)}
                  onMouseEnter={() => setSelectedIndex(idx)}
                  className={`px-3.5 py-2.5 flex items-center justify-between cursor-pointer transition-colors ${
                    isHighlighted ? "bg-slate-800 text-white" : "text-slate-300 hover:bg-slate-800/70"
                  }`}
                >
                  <div className="flex items-center gap-3">
                    <span className="font-mono font-bold text-sm text-white">
                      {item.symbol}
                    </span>
                    <span className="text-xs text-slate-400 truncate max-w-[240px]">
                      {item.name}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-[10px] text-slate-500 truncate max-w-[120px]">
                      {item.sector}
                    </span>
                    <span
                      className={`text-[9px] font-bold px-1.5 py-0.5 rounded ${
                        item.market === "IDX"
                          ? "bg-[#E1242E]/20 text-[#E1242E]"
                          : "bg-blue-500/20 text-blue-400"
                      }`}
                    >
                      {item.market}
                    </span>
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
};

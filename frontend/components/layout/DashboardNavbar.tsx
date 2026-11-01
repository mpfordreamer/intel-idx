"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useTranslation } from "../../lib/i18n";
import { List, X, House, ChatCircleDots, Translate } from "@phosphor-icons/react";

interface DashboardNavbarProps {
  currentMarket?: string;
}

export const DashboardNavbar: React.FC<DashboardNavbarProps> = ({ currentMarket }) => {
  const { t, lang, toggleLang } = useTranslation();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navLinks = [
    {
      key: "home",
      label: "Home",
      href: "/",
      icon: <House size={15} />,
      colorDot: null,
    },
    {
      key: "idx",
      label: "IHSG",
      href: "/market-system?market=idx",
      colorDot: "bg-[#E1242E]",
    },
    {
      key: "us",
      label: "S&P 500",
      href: "/market-system?market=us",
      colorDot: "bg-blue-400",
    },
    {
      key: "xau",
      label: "XAU",
      href: "/market-system?market=xau",
      colorDot: "bg-yellow-400",
    },
    {
      key: "btc",
      label: "BTC",
      href: "/market-system?market=btc",
      colorDot: "bg-amber-400",
    },
    {
      key: "macro",
      label: t("nav.macro"),
      href: "/market-system?market=all",
      colorDot: "bg-emerald-400",
    },
  ];

  return (
    <header className="sticky top-0 z-50 backdrop-blur-md bg-[#0F172A]/90 border-b border-[#E1242E]/35 px-4 md:px-8 py-2.5">
      <div className="max-w-7xl mx-auto flex items-center justify-between">
        {/* Brand Logo Stacked */}
        <Link href="/" className="flex flex-col group text-decoration-none">
          <div className="flex items-center gap-2">
            <span className="font-outfit font-extrabold text-base md:text-xl text-white tracking-tight group-hover:text-[#E1242E] transition-colors">
              IDX-Intel AI
            </span>
            <span className="bg-[#E1242E] text-white text-[9px] md:text-[10px] font-bold px-2 py-0.5 rounded-full uppercase tracking-wider">
              IHSG
            </span>
          </div>
          <div className="flex items-center gap-2 -mt-1">
            <span className="font-outfit font-semibold text-[11px] md:text-xs text-slate-400">
              US-Intel AI
            </span>
            <span className="bg-[#2563EB] text-white text-[8px] md:text-[9px] font-bold px-1.5 py-0.2 rounded-full uppercase tracking-wider">
              S&P 500 & NASDAQ
            </span>
          </div>
        </Link>

        {/* Desktop Nav Links (5+1 Options: Home, IHSG, S&P500, XAU, BTC, Macro & Commodities) */}
        <nav className="hidden lg:flex items-center gap-4">
          {navLinks.map((link) => {
            const isActive = currentMarket === link.key;
            return (
              <Link
                key={link.key}
                href={link.href}
                className={`text-xs font-semibold px-3 py-1.5 rounded-xl transition-all flex items-center gap-2 ${
                  isActive
                    ? "bg-[#E1242E] text-white shadow-sm font-bold"
                    : "text-slate-300 hover:text-white hover:bg-slate-800/70"
                }`}
              >
                {link.icon}
                {link.colorDot && (
                  <span className={`w-1.5 h-1.5 rounded-full ${link.colorDot}`} />
                )}
                <span>{link.label}</span>
              </Link>
            );
          })}
        </nav>

        {/* Right Action Controls: Top Corner Language Switcher & Tanya AI */}
        <div className="flex items-center gap-2.5">
          {/* Top Corner Language Switcher */}
          <button
            onClick={toggleLang}
            type="button"
            className="inline-flex items-center gap-1.5 text-xs font-bold px-3 py-1.5 rounded-xl border border-slate-700 bg-slate-900/90 hover:bg-slate-800 text-white hover:border-[#E1242E] transition-all shadow-sm"
            title="Ganti Bahasa / Switch Language"
          >
            <Translate size={14} className="text-[#E1242E]" />
            <span>{lang === "id" ? "🇮🇩 ID" : "🇺🇸 EN"}</span>
          </button>

          {/* Quick Tanya AI Button */}
          <Link
            href="/chat"
            className="btn-secondary text-xs py-1.5 px-3.5 hidden sm:inline-flex items-center gap-1.5"
          >
            <ChatCircleDots size={15} className="text-[#E1242E]" />
            <span>{t("nav.demo")}</span>
          </Link>

          {/* Mobile Hamburger Button */}
          <button
            onClick={() => setMobileOpen(!mobileOpen)}
            className="p-1.5 text-slate-300 hover:text-white lg:hidden"
            aria-label="Toggle menu"
          >
            {mobileOpen ? <X size={24} /> : <List size={24} />}
          </button>
        </div>
      </div>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="lg:hidden mt-3 pt-3 border-t border-slate-800 flex flex-col gap-2.5 bg-slate-950/95 p-4 rounded-xl">
          <div className="text-[10px] uppercase font-bold text-slate-500 tracking-wider">
            Menu Pasar & Instrumen
          </div>
          <div className="grid grid-cols-2 gap-2">
            {navLinks.map((link) => (
              <Link
                key={link.key}
                href={link.href}
                onClick={() => setMobileOpen(false)}
                className="text-xs font-semibold text-slate-200 bg-slate-900 p-2.5 rounded-lg border border-slate-800 flex items-center gap-2"
              >
                {link.icon}
                {link.colorDot && (
                  <span className={`w-1.5 h-1.5 rounded-full ${link.colorDot}`} />
                )}
                <span>{link.label}</span>
              </Link>
            ))}
          </div>

          <Link
            href="/chat"
            onClick={() => setMobileOpen(false)}
            className="btn-secondary text-xs py-2 text-center mt-2 flex items-center justify-center gap-1.5"
          >
            <ChatCircleDots size={16} className="text-[#E1242E]" />
            <span>{t("nav.demo")}</span>
          </Link>
        </div>
      )}
    </header>
  );
};


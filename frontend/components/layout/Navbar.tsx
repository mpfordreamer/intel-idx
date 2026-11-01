"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useTranslation } from "../../lib/i18n";
import { List, X, ChatCircleDots } from "@phosphor-icons/react";

export const Navbar: React.FC = () => {
  const { t, lang, toggleLang } = useTranslation();
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <header className="sticky top-0 z-50 backdrop-blur-md bg-[#0F172A]/85 border-b border-[#E1242E]/35 px-4 md:px-8 py-3">
      <div className="max-w-7xl mx-auto flex items-center justify-between">
        {/* Brand Logo Stacked */}
        <Link href="/" className="flex flex-col group text-decoration-none">
          <div className="flex items-center gap-2">
            <span className="font-outfit font-extrabold text-lg md:text-xl text-white tracking-tight">
              IDX-Intel AI
            </span>
            <span className="bg-[#E1242E] text-white text-[10px] font-bold px-2 py-0.5 rounded-full uppercase tracking-wider">
              IHSG
            </span>
          </div>
          <div className="flex items-center gap-2 -mt-1">
            <span className="font-outfit font-semibold text-xs text-slate-400">
              US-Intel AI
            </span>
            <span className="bg-[#2563EB] text-white text-[9px] font-bold px-1.5 py-0.2 rounded-full uppercase tracking-wider">
              S&P 500 & NASDAQ
            </span>
          </div>
        </Link>

        {/* Desktop Nav Links (Original Clean Landing Page Version) */}
        <nav className="hidden md:flex items-center gap-6">
          <Link
            href="/chat"
            className="text-sm font-semibold text-slate-300 hover:text-white transition-colors flex items-center gap-1.5"
          >
            <ChatCircleDots size={16} className="text-[#E1242E]" />
            <span>{t("nav.demo")}</span>
          </Link>
          <Link
            href="/#problem"
            className="text-sm font-semibold text-slate-300 hover:text-white transition-colors"
          >
            {t("nav.why")}
          </Link>
          <Link
            href="/#deliverables"
            className="text-sm font-semibold text-slate-300 hover:text-white transition-colors"
          >
            {t("nav.features")}
          </Link>
          <Link
            href="/#pricing"
            className="text-sm font-semibold text-slate-300 hover:text-white transition-colors"
          >
            {t("nav.pricing")}
          </Link>
          <Link
            href="/#faq"
            className="text-sm font-semibold text-slate-300 hover:text-white transition-colors"
          >
            {t("nav.faq")}
          </Link>

          {/* Bilingual Toggle Button Top Corner */}
          <button
            onClick={toggleLang}
            type="button"
            className="text-xs font-bold px-2.5 py-1 rounded-lg border border-slate-700 bg-slate-800/80 text-white hover:border-[#E1242E] transition-all"
            title="Ganti Bahasa / Toggle ID/EN Language"
          >
            {lang === "id" ? "🇮🇩 ID" : "🇺🇸 EN"}
          </button>

          {/* CTA Button */}
          <Link href="/connect" className="btn-patriot text-xs py-2 px-5">
            {t("nav.getStarted")}
          </Link>
        </nav>

        {/* Mobile Hamburger Button */}
        <div className="flex md:hidden items-center gap-3">
          <button
            onClick={toggleLang}
            type="button"
            className="text-xs font-bold px-2 py-0.5 rounded border border-slate-700 bg-slate-800 text-white"
          >
            {lang === "id" ? "ID" : "EN"}
          </button>
          <button
            onClick={() => setMobileOpen(!mobileOpen)}
            className="p-1.5 text-slate-300 hover:text-white"
            aria-label="Toggle menu"
          >
            {mobileOpen ? <X size={24} /> : <List size={24} />}
          </button>
        </div>
      </div>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="md:hidden mt-3 pt-3 border-t border-slate-800 flex flex-col gap-3">
          <Link
            href="/chat"
            onClick={() => setMobileOpen(false)}
            className="text-sm font-semibold text-slate-200 py-1 flex items-center gap-2"
          >
            <ChatCircleDots size={16} className="text-[#E1242E]" />
            <span>{t("nav.demo")}</span>
          </Link>
          <Link
            href="/#problem"
            onClick={() => setMobileOpen(false)}
            className="text-sm font-semibold text-slate-200 py-1"
          >
            {t("nav.why")}
          </Link>
          <Link
            href="/#deliverables"
            onClick={() => setMobileOpen(false)}
            className="text-sm font-semibold text-slate-200 py-1"
          >
            {t("nav.features")}
          </Link>
          <Link
            href="/#pricing"
            onClick={() => setMobileOpen(false)}
            className="text-sm font-semibold text-slate-200 py-1"
          >
            {t("nav.pricing")}
          </Link>
          <Link
            href="/#faq"
            onClick={() => setMobileOpen(false)}
            className="text-sm font-semibold text-slate-200 py-1"
          >
            {t("nav.faq")}
          </Link>
          <Link
            href="/connect"
            onClick={() => setMobileOpen(false)}
            className="btn-patriot text-xs py-2.5 text-center mt-2"
          >
            {t("nav.getStarted")}
          </Link>
        </div>
      )}
    </header>
  );
};

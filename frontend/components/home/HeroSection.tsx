"use client";

import React from "react";
import Link from "next/link";
import { useTranslation } from "../../lib/i18n";
import { Sparkle, ChatCircleDots } from "@phosphor-icons/react";

export const HeroSection: React.FC = () => {
  const { t } = useTranslation();

  return (
    <section className="relative pt-16 md:pt-24 pb-16 px-4 md:px-8 text-center max-w-5xl mx-auto">
      {/* Patriot Ribbon */}
      <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full border border-[#E1242E]/40 bg-[#E1242E]/10 text-xs md:text-sm font-semibold text-white mb-6 backdrop-blur-sm">
        <Sparkle size={16} className="text-[#E1242E] animate-pulse" />
        <span>{t("hero.badge")}</span>
      </div>

      {/* Main Title */}
      <h1 className="font-outfit font-extrabold text-3xl sm:text-4xl md:text-5xl lg:text-6xl text-white tracking-tight leading-[1.15] mb-6">
        {t("hero.title")}
      </h1>

      {/* Subtitle */}
      <p className="font-inter text-slate-300 text-sm md:text-lg max-w-3xl mx-auto leading-relaxed mb-8">
        {t("hero.subtitle")}
      </p>

      {/* Hero CTA Actions */}
      <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
        <Link href="/market-system" className="btn-patriot text-sm md:text-base py-3 px-8 w-full sm:w-auto">
          {t("hero.btn.primary")}
        </Link>
        <Link
          href="/chat"
          className="btn-secondary text-sm md:text-base py-3 px-8 w-full sm:w-auto flex items-center gap-2"
        >
          <ChatCircleDots size={20} />
          {t("hero.btn.secondary")}
        </Link>
      </div>
    </section>
  );
};


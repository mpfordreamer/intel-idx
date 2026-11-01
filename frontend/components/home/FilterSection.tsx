"use client";

import React from "react";
import Link from "next/link";
import { useTranslation } from "../../lib/i18n";
import { XCircle, CheckCircle } from "@phosphor-icons/react";

export const FilterSection: React.FC = () => {
  const { t } = useTranslation();

  return (
    <section id="filter" className="py-20 px-4 md:px-8 max-w-6xl mx-auto">
      <h2 className="font-outfit font-extrabold text-2xl md:text-4xl text-white text-center mb-12">
        {t("filter.title")}
      </h2>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
        {/* Not for you card */}
        <div className="glass-card p-6 md:p-8 border-red-500/30 bg-red-950/10">
          <h3 className="font-outfit font-bold text-lg md:text-xl text-red-400 mb-6 flex items-center gap-2">
            <XCircle size={24} className="text-red-500 flex-shrink-0" />
            {t("filter.not.title")}
          </h3>
          <ul className="space-y-4">
            <li className="flex items-start gap-3 text-slate-300 text-sm md:text-base">
              <span className="text-red-500 font-bold mt-0.5">✕</span>
              <span>{t("filter.not.1")}</span>
            </li>
            <li className="flex items-start gap-3 text-slate-300 text-sm md:text-base">
              <span className="text-red-500 font-bold mt-0.5">✕</span>
              <span>{t("filter.not.2")}</span>
            </li>
            <li className="flex items-start gap-3 text-slate-300 text-sm md:text-base">
              <span className="text-red-500 font-bold mt-0.5">✕</span>
              <span>{t("filter.not.3")}</span>
            </li>
          </ul>
        </div>

        {/* For you card */}
        <div className="glass-card p-6 md:p-8 border-emerald-500/30 bg-emerald-950/10">
          <h3 className="font-outfit font-bold text-lg md:text-xl text-emerald-400 mb-6 flex items-center gap-2">
            <CheckCircle size={24} className="text-emerald-500 flex-shrink-0" />
            {t("filter.yes.title")}
          </h3>
          <ul className="space-y-4">
            <li className="flex items-start gap-3 text-slate-300 text-sm md:text-base">
              <span className="text-emerald-500 font-bold mt-0.5">✓</span>
              <span>{t("filter.yes.1")}</span>
            </li>
            <li className="flex items-start gap-3 text-slate-300 text-sm md:text-base">
              <span className="text-emerald-500 font-bold mt-0.5">✓</span>
              <span>{t("filter.yes.2")}</span>
            </li>
            <li className="flex items-start gap-3 text-slate-300 text-sm md:text-base">
              <span className="text-emerald-500 font-bold mt-0.5">✓</span>
              <span>{t("filter.yes.3")}</span>
            </li>
          </ul>
        </div>
      </div>

      <div className="text-center mt-12">
        <Link href="/connect" className="btn-patriot text-sm md:text-base py-3 px-8">
          {t("filter.btn")}
        </Link>
      </div>
    </section>
  );
};


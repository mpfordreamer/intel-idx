"use client";

import React from "react";
import { useTranslation } from "../../lib/i18n";

export const Footer: React.FC = () => {
  const { t } = useTranslation();

  return (
    <footer className="border-t border-slate-800 bg-[#090D16] py-12 px-4 md:px-8 mt-24">
      <div className="max-w-7xl mx-auto flex flex-col md:flex-row items-center justify-between gap-6">
        <div className="flex flex-col items-center md:items-start text-center md:text-left">
          <div className="flex items-center gap-2">
            <span className="font-outfit font-bold text-lg text-white">
              IDX-Intel AI
            </span>
            <span className="text-xs text-slate-500">×</span>
            <span className="font-outfit font-bold text-sm text-slate-400">
              US-Intel AI
            </span>
          </div>
          <p className="text-xs text-slate-400 mt-1 max-w-md">
            {t("footer.tagline")}
          </p>
        </div>

        <div className="text-xs text-slate-500 text-center md:text-right">
          <p>{t("footer.copy")}</p>
          <p className="text-[11px] text-slate-600 mt-1">
            Built for autonomous capital market research. DYOR (Do Your Own Research).
          </p>
        </div>
      </div>
    </footer>
  );
};


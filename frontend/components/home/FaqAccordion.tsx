"use client";

import React, { useState } from "react";
import { useTranslation } from "../../lib/i18n";
import { CaretDown } from "@phosphor-icons/react";

export const FaqAccordion: React.FC = () => {
  const { t } = useTranslation();
  const [openIndex, setOpenIndex] = useState<number | null>(null);

  const faqs = [
    { q: "faq.q1", a: "faq.a1" },
    { q: "faq.q2", a: "faq.a2" },
    { q: "faq.q3", a: "faq.a3" },
    { q: "faq.q4", a: "faq.a4" },
    { q: "faq.q5", a: "faq.a5" },
  ];

  const toggle = (idx: number) => {
    setOpenIndex(openIndex === idx ? null : idx);
  };

  return (
    <section id="faq" className="py-20 px-4 md:px-8 max-w-6xl w-full mx-auto">
      <h2 className="font-outfit font-extrabold text-2xl md:text-4xl text-white text-center mb-12">
        {t("faq.title")}
      </h2>

      <div className="w-full space-y-4">
        {faqs.map((item, idx) => {
          const isOpen = openIndex === idx;
          return (
            <div
              key={idx}
              className="glass-card w-full overflow-hidden border-slate-700/60 hover:border-[#E1242E]/30 transition-all duration-300"
            >
              <button
                onClick={() => toggle(idx)}
                className="w-full text-left px-8 py-6 flex items-center justify-between text-white font-outfit font-bold text-lg md:text-xl hover:text-[#E1242E] transition-colors gap-4"
              >
                <span>{t(item.q)}</span>
                <CaretDown
                  size={24}
                  className={`transition-transform duration-300 text-slate-400 flex-shrink-0 ${
                    isOpen ? "rotate-180 text-[#E1242E]" : ""
                  }`}
                />
              </button>
              {isOpen && (
                <div className="w-full px-8 pb-6 pt-3 text-slate-300 text-base md:text-lg border-t border-slate-800/80 leading-relaxed">
                  {t(item.a)}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
};

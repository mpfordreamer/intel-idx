"use client";

import React from "react";
import { useTranslation } from "../../lib/i18n";

export const ProblemTimeline: React.FC = () => {
  const { t } = useTranslation();

  const problems = [
    {
      img: "/assets/terlambat-1.webp",
      titleKey: "prob.1.title",
      desc1Key: "prob.1.desc1",
      desc2Key: "prob.1.desc2",
    },
    {
      img: "/assets/fomo-2.webp",
      titleKey: "prob.2.title",
      desc1Key: "prob.2.desc1",
      desc2Key: "prob.2.desc2",
    },
    {
      img: "/assets/manual-dokumen-3.webp",
      titleKey: "prob.3.title",
      desc1Key: "prob.3.desc1",
      desc2Key: "prob.3.desc2",
    },
    {
      img: "/assets/no-real-time-4.webp",
      titleKey: "prob.4.title",
      desc1Key: "prob.4.desc1",
      desc2Key: "prob.4.desc2",
    },
  ];

  return (
    <section className="problem-section" id="problem">
      <div className="section-badge">{t("prob.badge")}</div>
      <h2 className="section-title">{t("prob.title")}</h2>
      <div className="problem-timeline">
        {problems.map((prob, idx) => (
          <div key={idx} className="problem-module-item">
            <div className="problem-media-card">
              <img src={prob.img} alt={t(prob.titleKey)} loading="lazy" />
              <div className="problem-media-overlay" />
            </div>
            <div className="problem-timeline-col">
              <div className="problem-timeline-track">
                <div className="timeline-v-icon">✓</div>
                <div className="timeline-vertical-line" />
              </div>
              <div className="problem-text-body">
                <h3 className="problem-item-title">{t(prob.titleKey)}</h3>
                <p className="problem-desc-p1">{t(prob.desc1Key)}</p>
                <p className="problem-desc-p2">{t(prob.desc2Key)}</p>
              </div>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
};

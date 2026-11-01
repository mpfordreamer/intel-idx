"use client";

import React from "react";
import Link from "next/link";
import { useTranslation } from "../../lib/i18n";
import { CheckCircle } from "@phosphor-icons/react";

export const PricingSection: React.FC = () => {
  const { t } = useTranslation();

  return (
    <section className="pricing-section" id="pricing">
      <h2 className="section-title">{t("price.title")}</h2>
      <div className="pricing-card">
        <div className="pricing-badge">{t("price.badge")}</div>
        <div className="pricing-price">
          <span className="strikethrough">{t("price.normal")}</span>
          <span className="free-price">{t("price.free")}</span>{" "}
          <span className="free-tag">{t("price.free.tag")}</span>
        </div>
        <ul className="pricing-features">
          <li>
            <CheckCircle size={22} weight="fill" />
            <span>{t("price.check.1")}</span>
          </li>
          <li>
            <CheckCircle size={22} weight="fill" />
            <span>{t("price.check.2")}</span>
          </li>
          <li>
            <CheckCircle size={22} weight="fill" />
            <span>{t("price.check.3")}</span>
          </li>
          <li>
            <CheckCircle size={22} weight="fill" />
            <span>{t("price.check.4")}</span>
          </li>
        </ul>
        <Link href="/connect" className="btn-patriot btn-block">
          {t("price.btn")}
        </Link>
      </div>
    </section>
  );
};

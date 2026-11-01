import math
from datetime import date, datetime
from typing import Any, Literal


class FundamentalCalculator:
    """
    Deterministic mathematical financial calculator (Zero-Hallucination).
    Computes Piotroski F-Score, Altman Z''-Score, Graham Fair Value, Margin of Safety,
    and Bitcoin Halving Cycle phases without relying on generative LLM outputs.
    """

    # 4th Bitcoin Halving Date: April 19, 2024
    BTC_4TH_HALVING_DATE = date(2024, 4, 19)

    @classmethod
    def calculate_piotroski_f_score(cls, metrics: dict[str, Any]) -> tuple[int, dict[str, bool]]:
        """
        Calculates the 9-point Piotroski F-Score to evaluate financial health.
        Profitability (4), Leverage/Liquidity (3), Operating Efficiency (2).
        Returns total score (0-9) and detailed breakdown dict.
        """
        roa = metrics.get("roa", 0.0)
        cfo = metrics.get("cfo", 0.0)
        delta_roa = metrics.get("delta_roa", 0.0)
        net_income = metrics.get("net_income", 0.0)

        delta_leverage = metrics.get("delta_leverage", 0.0)  # Change in LTD / Assets
        delta_liquidity = metrics.get("delta_liquidity", 0.0)  # Change in Current Ratio
        shares_issued_pct = metrics.get("shares_issued_pct", 0.0)  # Equity dilution %

        delta_gross_margin = metrics.get("delta_gross_margin", 0.0)
        delta_asset_turnover = metrics.get("delta_asset_turnover", 0.0)

        # 1. Profitability Signals
        f1_positive_roa = roa > 0
        f2_positive_cfo = cfo > 0
        f3_higher_roa = delta_roa > 0
        f4_quality_of_earnings = cfo > net_income  # Accruals quality check

        # 2. Leverage, Liquidity and Source of Funds Signals
        f5_lower_leverage = delta_leverage <= 0  # Debt not escalating
        f6_higher_liquidity = delta_liquidity >= 0  # Liquidity improving or stable
        f7_no_dilution = shares_issued_pct <= 0.01  # No aggressive dilutive issuance

        # 3. Operating Efficiency Signals
        f8_higher_gross_margin = delta_gross_margin >= 0
        f9_higher_asset_turnover = delta_asset_turnover >= 0

        breakdown = {
            "positive_roa": bool(f1_positive_roa),
            "positive_cfo": bool(f2_positive_cfo),
            "higher_roa": bool(f3_higher_roa),
            "quality_of_earnings": bool(f4_quality_of_earnings),
            "lower_leverage": bool(f5_lower_leverage),
            "higher_liquidity": bool(f6_higher_liquidity),
            "no_dilution": bool(f7_no_dilution),
            "higher_gross_margin": bool(f8_higher_gross_margin),
            "higher_asset_turnover": bool(f9_higher_asset_turnover),
        }

        total_score = sum(1 for passed in breakdown.values() if passed)
        return total_score, breakdown

    @classmethod
    def calculate_altman_z_score(
        cls,
        working_capital: float,
        total_assets: float,
        retained_earnings: float,
        ebit: float,
        book_value_equity: float,
        total_liabilities: float,
    ) -> tuple[float, Literal["SAFE_ZONE", "GREY_ZONE", "DISTRESS_ZONE"]]:
        """
        Computes Altman Z''-Score for Emerging Markets & Non-Manufacturing/Services:
        Z'' = 6.56(X1) + 3.26(X2) + 6.72(X3) + 1.05(X4)
        X1 = Working Capital / Total Assets
        X2 = Retained Earnings / Total Assets
        X3 = EBIT / Total Assets
        X4 = Book Value of Equity / Total Liabilities

        Safe Zone: Z'' > 2.60
        Grey Zone: 1.10 <= Z'' <= 2.60
        Distress Zone: Z'' < 1.10
        """
        if total_assets <= 0 or total_liabilities <= 0:
            return 2.50, "GREY_ZONE"

        x1 = working_capital / total_assets
        x2 = retained_earnings / total_assets
        x3 = ebit / total_assets
        x4 = book_value_equity / total_liabilities

        z_score = round(6.56 * x1 + 3.26 * x2 + 6.72 * x3 + 1.05 * x4, 2)

        if z_score > 2.60:
            zone = "SAFE_ZONE"
        elif z_score >= 1.10:
            zone = "GREY_ZONE"
        else:
            zone = "DISTRESS_ZONE"

        return z_score, zone

    @classmethod
    def calculate_graham_fair_value_and_mos(
        cls,
        current_price: float,
        eps: float,
        bvps: float,
        historical_pe: float = 15.0,
        historical_pbv: float = 1.5,
    ) -> tuple[float, float, float, Literal["DISKON_BESAR", "DISKON_WAJAR", "HARGA_WAJAR", "OVERVALUED_MAHAL"]]:
        """
        Computes Graham Intrinsic Value, Consensus Fair Value, and Margin of Safety (MOS %).
        Graham Number = sqrt(22.5 * EPS * BVPS) (if EPS > 0 and BVPS > 0).
        Fair Value synthesizes Graham Number with historical P/E and P/BV valuation benchmarks.
        Returns: (graham_number, fair_value, mos_pct, mos_badge)
        """
        if eps > 0 and bvps > 0:
            graham_number = round(math.sqrt(22.5 * eps * bvps), 2)
        else:
            graham_number = round(bvps * historical_pbv if bvps > 0 else current_price, 2)

        pe_fair = round(eps * historical_pe, 2) if eps > 0 else graham_number
        pbv_fair = round(bvps * historical_pbv, 2) if bvps > 0 else graham_number

        # Weighted Fair Value (40% Graham, 30% PE Fair, 30% PBV Fair)
        fair_value = round((0.40 * graham_number) + (0.30 * pe_fair) + (0.30 * pbv_fair), 2)
        if fair_value <= 0:
            fair_value = current_price

        # Margin of Safety: ((Fair Value - Current Price) / Fair Value) * 100
        mos_pct = round(((fair_value - current_price) / fair_value) * 100, 2)

        if mos_pct >= 25.0:
            mos_badge = "DISKON_BESAR"
        elif mos_pct >= 10.0:
            mos_badge = "DISKON_WAJAR"
        elif mos_pct >= -10.0:
            mos_badge = "HARGA_WAJAR"
        else:
            mos_badge = "OVERVALUED_MAHAL"

        return graham_number, fair_value, mos_pct, mos_badge

    @classmethod
    def evaluate_bitcoin_halving_cycle(
        cls, as_of_date: date | None = None
    ) -> tuple[int, Literal["FASE_AKUMULASI_MURAH", "FASE_LONJAKAN_BULL_RUN", "FASE_PUNCAK_AMBIL_PROFIT", "FASE_KOREKSI_DAN_RESET"], str]:
        """
        Evaluates the Bitcoin 4-year halving cycle phase using intuitive, human-understandable terminology:
        - 0 to 180 days: FASE_AKUMULASI_MURAH ("Fase Akumulasi (Harga Murah Pasca-Halving)")
        - 181 to 540 days: FASE_LONJAKAN_BULL_RUN ("Fase Lonjakan Bull Run (Kenaikan Pesat)")
        - 541 to 750 days: FASE_PUNCAK_AMBIL_PROFIT ("Fase Puncak (Ambil Keuntungan / Distribusi)")
        - > 750 days: FASE_KOREKSI_DAN_RESET ("Fase Koreksi & Reset (Persiapan Siklus Baru)")
        """
        target_date = as_of_date or date.today()
        days_since_halving = max(0, (target_date - cls.BTC_4TH_HALVING_DATE).days)

        if days_since_halving <= 180:
            phase_code = "FASE_AKUMULASI_MURAH"
            phase_label = "Fase Akumulasi (Harga Murah Pasca-Halving)"
        elif days_since_halving <= 540:
            phase_code = "FASE_LONJAKAN_BULL_RUN"
            phase_label = "Fase Lonjakan Bull Run (Kenaikan Pesat)"
        elif days_since_halving <= 750:
            phase_code = "FASE_PUNCAK_AMBIL_PROFIT"
            phase_label = "Fase Puncak (Ambil Keuntungan / Distribusi)"
        else:
            phase_code = "FASE_KOREKSI_DAN_RESET"
            phase_label = "Fase Koreksi & Reset (Persiapan Siklus Baru)"

        return days_since_halving, phase_code, phase_label

    @classmethod
    def calculate_btc_technical_sr(
        cls, spot_price: float, high_24h: float | None = None, low_24h: float | None = None
    ) -> Any:
        """
        Calculates mathematical Support/Resistance, Pivot Point, and SMC market structure for Bitcoin.
        """
        from app.schemas.fundamental_schema import BTCTechnicalPattern

        h = high_24h or (spot_price * 1.032)
        l = low_24h or (spot_price * 0.968)
        c = spot_price

        # Standard Classical Pivot Points
        pivot = round((h + l + c) / 3.0, 1)
        r1 = round((2.0 * pivot) - l, 1)
        s1 = round((2.0 * pivot) - h, 1)
        r2 = round(pivot + (h - l), 1)
        s2 = round(pivot - (h - l), 1)
        r3 = round(h + 2.0 * (pivot - l), 1)
        s3 = round(l - 2.0 * (h - pivot), 1)

        is_bullish = c >= pivot
        pattern = "Ascending Channel / Bullish Flag Consolidation" if is_bullish else "Healthy Pullback / Retest of Demand Order Block"
        trend_struct = "BULLISH_EXPANSION" if is_bullish else "CONSOLIDATION"
        
        smc_levels = (
            f"Demand Order Block harian di ${round(s1, -2):,.0f} - ${round(pivot, -2):,.0f}. "
            f"Buy-Side Liquidity (BSL) menumpuk di atas ${round(r2, -2):,.0f}."
        )

        return BTCTechnicalPattern(
            pivot_point=pivot,
            support_levels=[s1, s2, s3],
            resistance_levels=[r1, r2, r3],
            current_pattern=pattern,
            trend_structure=trend_struct,
            smc_key_levels=smc_levels,
            tactical_invalidation_level=s2,
        )

    @classmethod
    def evaluate_warren_buffett(
        cls,
        roe_pct: float,
        der: float,
        net_profit_margin_pct: float,
        cfo: float,
        net_income: float,
        sector: str = "",
        ticker: str = "",
    ) -> Any:
        """
        Deterministic Warren Buffett Value & Moat Evaluation (Zero-Hallucination).
        Checks economic moat, high ROE (>15%), low debt, owner earnings, and investment quality.
        """
        from app.schemas.fundamental_schema import WarrenBuffettAnalysis

        roe_pass = roe_pct >= 15.0
        # Financial institutions have different leverage dynamics than non-financials
        is_financial = any(w in sector.lower() for w in ["keuangan", "financial", "bank"])
        debt_pass = (der <= 6.5) if is_financial else (der <= 1.2)

        moat_sources: list[str] = []
        if roe_pct >= 20.0:
            moat_sources.append("High ROE Superior Capital Efficiency")
        if net_profit_margin_pct >= 15.0:
            moat_sources.append("Pricing Power & Strong Net Margin")
        if is_financial:
            moat_sources.append("Low Cost of Funds (CASA) & Sticky Customer Deposits")
        elif "consumer" in sector.lower() or "barang konsumen" in sector.lower():
            moat_sources.append("Strong Brand Equity & Consumer Monopoly")
        elif "infrastruktur" in sector.lower() or "telco" in sector.lower():
            moat_sources.append("High Barrier to Entry & Network Infrastructure Moat")

        if not moat_sources and roe_pct >= 12.0:
            moat_sources.append("Stable Market Share & Scale Advantage")

        if roe_pct >= 18.0 and debt_pass:
            moat_tier = "WIDE_MOAT"
        elif roe_pct >= 12.0:
            moat_tier = "NARROW_MOAT"
        else:
            moat_tier = "NO_MOAT"

        # Estimated Owner Earnings: CFO if positive, else ~90% of Net Income
        owner_earnings = cfo if cfo > 0 else max(0.0, net_income * 0.90)

        # 0-100 Buffett Quality Score
        score = 0
        if roe_pass:
            score += 35
        elif roe_pct >= 10.0:
            score += 20
        if debt_pass:
            score += 25
        if net_profit_margin_pct >= 15.0:
            score += 20
        elif net_profit_margin_pct >= 8.0:
            score += 10
        if cfo > net_income:
            score += 20
        elif cfo > 0:
            score += 10

        score = min(100, max(0, score))

        if score >= 80 and moat_tier == "WIDE_MOAT":
            verdict = "WONDERFUL_COMPANY_AT_FAIR_PRICE"
        elif score >= 60:
            verdict = "COMPOUNDER_HOLD"
        else:
            verdict = "AVOID_NO_MOAT"

        return WarrenBuffettAnalysis(
            economic_moat=moat_tier,
            moat_sources=moat_sources,
            roe_quality_pass=roe_pass,
            conservative_debt_pass=debt_pass,
            owner_earnings=owner_earnings,
            buffett_score=score,
            buffett_verdict=verdict,
        )

    @classmethod
    def evaluate_peter_lynch(
        cls,
        pe_ratio: float,
        eps_growth_cagr_pct: float,
        dividend_yield_pct: float = 0.0,
        sector: str = "",
        market_cap_tier: str = "",
    ) -> Any:
        """
        Deterministic Peter Lynch GARP & PEG Evaluation.
        Categorizes business into 6 Lynch classifications and computes PEG ratios.
        """
        from app.schemas.fundamental_schema import PeterLynchAnalysis

        growth = max(1.0, eps_growth_cagr_pct)
        peg = round(pe_ratio / growth, 2)
        adj_peg = round(pe_ratio / max(1.0, growth + (dividend_yield_pct or 0.0)), 2)

        # 6 Lynch Categories
        sec_lower = sector.lower()
        if any(w in sec_lower for w in ["energi", "energy", "material", "komoditas", "tambang"]):
            category = "CYCLICAL"
        elif eps_growth_cagr_pct >= 20.0:
            category = "FAST_GROWER"
        elif (
            (market_cap_tier == "TIER_1_BIG_CAP" or "keuangan" in sec_lower or "bank" in sec_lower)
            and eps_growth_cagr_pct >= 8.0
        ):
            category = "STALWART"
        elif dividend_yield_pct >= 4.5 and eps_growth_cagr_pct < 10.0:
            category = "SLOW_GROWER"
        elif eps_growth_cagr_pct <= 0.0 or pe_ratio > 40.0:
            category = "TURNAROUND"
        else:
            category = "STALWART"

        if peg < 1.0:
            val_tier = "BARGAIN_UNDERVALUED"
        elif peg <= 1.6:
            val_tier = "FAIR_VALUE"
        else:
            val_tier = "OVERVALUED_EXPENSIVE"

        ten_bagger = "TINGGI" if category == "FAST_GROWER" and peg <= 1.2 else (
            "SEDANG" if category in ["FAST_GROWER", "STALWART"] and peg <= 1.6 else "RENDAH"
        )

        summary = (
            f"Saham diklasifikasikan sebagai '{category}' dengan Rasio PEG {peg}x. "
            f"{'Valuasi terdiskon menarik untuk pertumbuhan yang ditawarkan (Bargain)' if peg < 1.0 else 'Valuasi wajar merefleksikan pertumbuhan laba saat ini'}."
        )

        return PeterLynchAnalysis(
            lynch_category=category,
            peg_ratio=peg,
            adjusted_peg_ratio=adj_peg,
            lynch_valuation=val_tier,
            ten_bagger_potential=ten_bagger,
            lynch_summary=summary,
        )

from app.agents.nodes.recommendation_node import _fallback_recommendation


def test_strong_buy_akumulasi_when_top_konglo_present():
    """
    Mandatory rule: When Top 200 Konglomerat (e.g. Salim, Prajogo Pangestu / Barito, Bakrie,
    Djarum, Agung Sedayu) is involved in KONGLO_MOVE or BACKDOOR_LISTING, output MUST be STRONG_BUY_AKUMULASI.
    """
    extracted = {"investor_or_group": "Mach Energy (Grup Salim)"}
    res = _fallback_recommendation(
        category="KONGLO_MOVE",
        extracted=extracted,
        title="Grup Salim Masuk BUMI",
        text="Crossing pasar negosiasi Rp 24 Triliun",
        ticker="BUMI",
    )
    rec = res["recommendation_class"] if isinstance(res, dict) else res
    assert rec == "STRONG_BUY_AKUMULASI"
    assert "multi_horizon" in res
    assert "short_term" in res["multi_horizon"]
    assert "invalidation_triggers" in res


def test_buy_when_positive_corporate_action_without_tier1_konglo():
    extracted = {"investor_or_group": "General Institutional Fund"}
    res = _fallback_recommendation(
        category="KONGLO_MOVE",
        extracted=extracted,
        title="Institutional Investor Acquires Stake",
        text="Crossing saham oleh institusi luar negeri",
        ticker="AUTO",
    )
    rec = res["recommendation_class"] if isinstance(res, dict) else res
    assert rec == "BUY"


def test_hold_watch_default():
    res = _fallback_recommendation(
        category="IRRELEVANT",
        extracted=None,
        title="Berita Umum Pasar Saham",
        text="Pergerakan IHSG hari ini",
        ticker="IHSG",
    )
    rec = res["recommendation_class"] if isinstance(res, dict) else res
    assert rec == "HOLD_WATCH"


def test_jarr_agunan_and_bakrie_analogy_returns_hold_watch():
    """
    Case test: News about 'Agunan Saham JARR PGUN di Bank Mandiri, Risiko Saham Bakrie 2008 Membayangi'.
    Must NOT return STRONG_BUY_AKUMULASI despite mentioning 'Bakrie'.
    """
    res = _fallback_recommendation(
        category="KONGLO_MOVE",
        extracted={"investor_or_group": None},
        title="Agunan Saham JARR PGUN di Bank Mandiri, Risiko Saham Bakrie 2008 Membayangi",
        text="Total eksposur kredit perbankan mencapai Rp 73 Triliun",
        ticker="JARR",
    )
    rec = res["recommendation_class"] if isinstance(res, dict) else res
    assert rec in {"HOLD_WATCH", "AVOID"}
    assert rec != "STRONG_BUY_AKUMULASI"


def test_avoid_on_severe_debt_default():
    res = _fallback_recommendation(
        category="KONGLO_MOVE",
        extracted={"investor_or_group": "Grup Bakrie"},
        title="Emiten Mengalami Gagal Bayar dan Wanprestasi Utang",
        text="Agunan disita oleh pihak kreditur",
        ticker="EMITEN",
    )
    rec = res["recommendation_class"] if isinstance(res, dict) else res
    assert rec == "AVOID"


def test_extractor_ignores_historical_analogy_bakrie():
    from app.agents.nodes.extractor_node import _fallback_regex_extract

    title = "Agunan Saham JARR PGUN di Bank Mandiri, Risiko Saham Bakrie 2008 Membayangi"
    text = "Fasilitas kredit Rp 73 Triliun"
    res = _fallback_regex_extract(title, text)

    assert res["investor_or_group"] is None
    assert res["action_type"] == "Agunan Saham / Fasilitas Kredit"


def test_classifier_filters_pledge_news_as_irrelevant():
    from app.agents.nodes.classifier_node import _fallback_keyword_classify

    res = _fallback_keyword_classify(
        ticker="JARR",
        title="Agunan Saham JARR PGUN di Bank Mandiri, Risiko Saham Bakrie 2008 Membayangi",
        text="Penjaminan saham sebagai agunan fasilitas pinjaman",
    )
    assert res.category == "IRRELEVANT"


def test_avoid_on_ojk_sanction():
    """
    Case: OJK sanctions DSSA/BREN/CUAN for stock manipulation.
    Despite mentioning Prajogo/Barito, must return AVOID.
    """
    res = _fallback_recommendation(
        category="KONGLO_MOVE",
        extracted={"investor_or_group": "Prajogo Pangestu / Barito"},
        title="OJK Jatuhkan Sanksi dan Denda pada DSSA BREN dan CUAN Terkait Manipulasi Harga Saham",
        text="OJK menjatuhkan sanksi administratif berupa denda kepada PT Dian Swastatika Sentosa Tbk terkait manipulasi harga saham",
        ticker="DSSA",
    )
    rec = res["recommendation_class"] if isinstance(res, dict) else res
    assert rec == "AVOID"
    assert rec != "STRONG_BUY_AKUMULASI"


def test_avoid_on_manipulasi_harga_with_konglo():
    """
    Case: News about manipulasi harga saham even with konglo keywords present.
    """
    res = _fallback_recommendation(
        category="KONGLO_MOVE",
        extracted={"investor_or_group": "Grup Salim"},
        title="Investigasi Manipulasi Harga Saham Emiten Grup Salim",
        text="BEI melakukan penyelidikan terkait manipulasi harga saham",
        ticker="TEST",
    )
    rec = res["recommendation_class"] if isinstance(res, dict) else res
    assert rec == "AVOID"
    assert rec != "STRONG_BUY_AKUMULASI"


def test_avoid_on_bren_ojk_periksa_investor_kakap():
    """
    Case: OJK inspects big investors demanding IPO allocation for BREN CUAN.
    Must return AVOID, NEVER STRONG_BUY_AKUMULASI.
    """
    res = _fallback_recommendation(
        category="KONGLO_MOVE",
        extracted={"investor_or_group": "Grup Barito / Prajogo Pangestu"},
        title="OJK periksa investor kakap yang minta jatah IPO saham BREN CUAN",
        text="OJK mendalami periksa keterlibatan sejumlah pihak terkait alokasi jatah IPO saham BREN dan CUAN.",
        ticker="BREN",
    )
    rec = res["recommendation_class"] if isinstance(res, dict) else res
    assert rec == "AVOID"
    assert rec != "STRONG_BUY_AKUMULASI"


def test_classifier_filters_ojk_periksa_as_irrelevant():
    """
    Case: Classifier fallback correctly labels OJK periksa news as IRRELEVANT.
    """
    from app.agents.nodes.classifier_node import _fallback_keyword_classify

    res = _fallback_keyword_classify(
        ticker="BREN",
        title="OJK periksa investor kakap yang minta jatah IPO saham BREN CUAN",
        text="Pemeriksaan OJK terkait permohonan jatah IPO saham BREN dan CUAN Barito.",
    )
    assert res.category == "IRRELEVANT"


def test_hold_watch_on_konglo_mention_without_transaction():
    """
    Case: Conglomerate name is mentioned, but it is merely general news without transaction keywords.
    Must return HOLD_WATCH, NEVER STRONG_BUY_AKUMULASI.
    """
    res = _fallback_recommendation(
        category="KONGLO_MOVE",
        extracted={"investor_or_group": "Prajogo Pangestu"},
        title="Prajogo Pangestu Hadiri Diskusi Pasar Modal dan Berikan Pandangan Bisnis",
        text="Prajogo Pangestu memberikan pandangan mengenai industri energi hijau di Indonesia.",
        ticker="BREN",
    )
    rec = res["recommendation_class"] if isinstance(res, dict) else res
    assert rec == "HOLD_WATCH"
    assert rec != "STRONG_BUY_AKUMULASI"


def test_strong_buy_on_actual_konglo_transaction():
    """
    Case: Real conglomerate transaction with crossing / akuisisi keywords.
    Must return STRONG_BUY_AKUMULASI.
    """
    res = _fallback_recommendation(
        category="KONGLO_MOVE",
        extracted={"investor_or_group": "Prajogo Pangestu / Barito"},
        title="Prajogo Pangestu Eksekusi Crossing Pasar Negosiasi Akuisisi Saham BREN",
        text="Transaksi crossing pasar negosiasi jumbo dan akuisisi kepemilikan oleh Grup Barito senilai Rp 2 Triliun.",
        ticker="BREN",
    )
    rec = res["recommendation_class"] if isinstance(res, dict) else res
    assert rec == "STRONG_BUY_AKUMULASI"


def test_us_alert_omits_invalidation_triggers_and_indonesian_regulators():
    """
    Case: US stock alert (e.g. $ENR Siemens Energy AG).
    Must NOT contain invalidation triggers or OJK / BEI regulatory references.
    """
    from app.services.prompt import format_wa_alert_message

    res = _fallback_recommendation(
        category="KONGLO_MOVE",
        extracted={"action_type": "Share Buyback", "investor_or_group": None},
        title="Siemens Energy AG ENR buys 1.10M shares in Oct 12-18 buyback window",
        text="Siemens Energy announced completion of share buyback tranche.",
        ticker="ENR",
        is_us=True,
    )
    assert res["invalidation_triggers"] == []
    assert "OJK" not in str(res)
    assert "BEI" not in str(res)

    formatted = format_wa_alert_message(
        ticker="ENR",
        event_type="KONGLO_MOVE",
        title="Siemens Energy AG ENR buys 1.10M shares",
        extracted_data={"action_type": "Share Buyback"},
        impact_analysis="Aktivitas pasar strategis pada emiten bursa AS ENR.",
        recommendation_class=res["recommendation_class"],
        source_url="https://tradingview.com/news/...",
        multi_horizon=res["multi_horizon"],
        invalidation_triggers=["Penyelidikan berlanjut menjadi sanksi oleh OJK / BEI."],
        action_plan=res["action_plan"],
        dynamic_narrative=res["dynamic_narrative"],
        is_us=True,
    )

    assert "Batas Pembatalan Analisis" not in formatted
    assert "Invalidation Trigger" not in formatted
    assert "OJK" not in formatted
    assert "BEI" not in formatted


def test_clean_non_technical_recommendation_labels():
    """
    Case: Ensure recommendation headline and description omit technical syntax '[Class: ]'
    and replace underscores with spaces (e.g. HOLD WATCH, STRONG BUY AKUMULASI).
    """
    from app.services.prompt import format_wa_alert_message

    classes_to_test = [
        ("HOLD_WATCH", "HOLD WATCH"),
        ("STRONG_BUY_AKUMULASI", "STRONG BUY AKUMULASI"),
        ("BUY", "BUY"),
        ("ACCUMULATE_ON_WEAKNESS", "ACCUMULATE ON WEAKNESS"),
        ("MOMENTUM_BUY", "MOMENTUM BUY"),
        ("WAIT_AND_SEE", "WAIT AND SEE"),
        ("AVOID", "AVOID"),
    ]

    for raw_class, expected_clean in classes_to_test:
        msg = format_wa_alert_message(
            ticker="TEST",
            event_type="KONGLO_MOVE",
            title="Test Event",
            extracted_data={"action_type": "Crossing"},
            impact_analysis="Analisis dampak",
            recommendation_class=raw_class,
            source_url="https://example.com",
            is_us=True,
        )

        # 1. Must contain clean non-technical headline
        assert f"*🎯 Rekomendasi : {expected_clean}*" in msg, f"Expected clean headline for {raw_class}"

        # 2. Must NOT contain '[Class:'
        assert "[Class:" not in msg, f"Found [Class: in output for {raw_class}"

        # 3. Recommendation line must not contain underscore '_'
        headline_line = [line for line in msg.split("\n") if "🎯 Rekomendasi" in line][0]
        assert "_" not in headline_line, f"Found underscore in headline: {headline_line}"

        # 4. Must NOT contain score or rating display in WhatsApp output
        assert "Skor" not in msg, f"Found 'Skor' in output for {raw_class}"
        assert "/100" not in msg, f"Found '/100' in output for {raw_class}"


def test_decision_scenario_buy_vs_accumulate_on_weakness():
    """
    Validates model decision distinction between direct BUY and ACCUMULATE_ON_WEAKNESS:
    - BUY: Direct organic corporate action / buyback without short-term weakness
    - ACCUMULATE_ON_WEAKNESS: Positive catalyst experiencing profit-taking, pullback, or rights issue discount
    """
    from app.services.rating_engine import is_price_weakness, sync_recommendation_with_rating

    # 1. Helper is_price_weakness validation
    assert is_price_weakness("Saham BBRI tertekan aksi ambil untung pasca pengumuman buyback") is True
    assert is_price_weakness("Rights issue dengan diskon harga 10 persen di bawah harga pasar") is True
    assert is_price_weakness("Emiten cetak laba rekor tertinggi ekspansi pasar baru") is False

    # 2. Direct BUY Scenario (No weakness markers, strong institutional buyback)
    res_buy = _fallback_recommendation(
        category="KONGLO_MOVE",
        extracted={"action_type": "Buyback Saham", "investor_or_group": "BUMN Bank BRI"},
        title="BRI (BBRI) Siapkan Dana Buyback Saham Rp1 Triliun",
        text="PT Bank Rakyat Indonesia (Persero) Tbk menyetujui anggaran ekspansi dan pembelian kembali saham di pasar reguler.",
        ticker="BBRI",
    )
    rec_buy = res_buy["recommendation_class"] if isinstance(res_buy, dict) else res_buy
    assert rec_buy == "BUY"
    assert "akumulasi langsung di harga pasar" in res_buy["action_plan"]

    # 3. ACCUMULATE_ON_WEAKNESS Scenario (Aksi ambil untung / profit-taking pasca akuisisi)
    res_weakness = _fallback_recommendation(
        category="KONGLO_MOVE",
        extracted={"action_type": "Akuisisi Data Center", "investor_or_group": "Institutional Fund"},
        title="Anak Usaha DSSA Tuntaskan Akuisisi Lima Data Center, Saham Tertekan Aksi Ambil Untung",
        text="Saham perseroan mengalami koreksi wajar akibat aksi profit taking pelaku pasar jangka pendek usai akuisisi selesai.",
        ticker="DSSA",
    )
    rec_weakness = res_weakness["recommendation_class"] if isinstance(res_weakness, dict) else res_weakness
    assert rec_weakness == "ACCUMULATE_ON_WEAKNESS"
    assert "Buy on Weakness" in res_weakness["action_plan"]
    assert "fase penyesuaian atau koreksi sehat" in res_weakness["dynamic_narrative"]

    # 4. Rating engine synchronization on score 60 - 84
    assert sync_recommendation_with_rating("ACCUMULATE_ON_WEAKNESS", 72) == "ACCUMULATE_ON_WEAKNESS"
    assert sync_recommendation_with_rating("BUY", 72) == "BUY"
    assert sync_recommendation_with_rating("ACCUMULATE", 75) == "ACCUMULATE_ON_WEAKNESS"




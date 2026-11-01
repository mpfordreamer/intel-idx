import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from app.main import create_app
from app.services.ihsg_service import IHSGDossierService, EmitenDossierService


@pytest.mark.asyncio
async def test_emiten_profile_and_dossier_retrieval():
    service = IHSGDossierService()

    # 1. Test BREN (Barito / Prajogo Pangestu)
    bren = await service.get_emiten_profile("BREN")
    assert bren is not None
    assert bren["ticker"] == "BREN"
    assert "Barito" in bren["konglomerat_group"]
    assert "Prajogo Pangestu" in bren["konglomerat_group"]
    assert "der_ratio" not in bren
    assert "controlling_shareholder" not in bren
    assert "controlling_percentage" not in bren

    # 2. Test SINI (Prajogo Pangestu)
    sini = await service.get_emiten_profile("SINI")
    assert sini is not None
    assert sini["ticker"] == "SINI"
    assert "Barito" in sini["konglomerat_group"]

    # 3. Test SIMP (Salim Group)
    simp = await service.get_emiten_profile("SIMP")
    assert simp is not None
    assert simp["ticker"] == "SIMP"
    assert "Salim" in simp["konglomerat_group"]

    # 4. Test TINS (MIND ID / BUMN)
    tins = await service.get_emiten_profile("TINS")
    assert tins is not None
    assert tins["ticker"] == "TINS"
    assert "MIND ID" in tins["konglomerat_group"] or "BUMN" in tins["konglomerat_group"]

    # 5. Test MGLV (Boy Thohir)
    mglv = await service.get_emiten_profile("MGLV")
    assert mglv is not None
    assert mglv["ticker"] == "MGLV"
    assert "Boy Thohir" in mglv["konglomerat_group"]

    # 6. Test DSSA (Sinar Mas)
    dssa = await service.get_emiten_profile("DSSA")
    assert dssa is not None
    assert dssa["ticker"] == "DSSA"
    assert "Sinar Mas" in dssa["konglomerat_group"]

    # 7. Test BYAN (Low Tuck Kwong)
    byan = await service.get_emiten_profile("BYAN")
    assert byan is not None
    assert "Low Tuck Kwong" in byan["konglomerat_group"]

    # 8. Test JARR (Haji Isam)
    jarr = await service.get_emiten_profile("JARR")
    assert jarr is not None
    assert "Haji Isam" in jarr["konglomerat_group"]

    # 9. Test Invalid ticker
    invalid = await service.get_emiten_profile("INVALID_ZZZ")
    assert invalid is None


@pytest.mark.asyncio
async def test_formatted_dossier_prompt_injection():
    service = IHSGDossierService()
    prompt = await service.get_formatted_dossier_prompt("BREN")
    assert prompt is not None
    assert "[DOSSIER RESMI EMITEN BEI: $BREN]" in prompt
    assert "Barito Group / Prajogo Pangestu" in prompt
    assert "Utilities" in prompt
    assert "DER" not in prompt
    assert "PSP" not in prompt
    assert "Kategori Kapitalisasi:" in prompt
    assert "Lini Bisnis Inti:" in prompt
    assert "[GUNAKAN INFORMASI DI ATAS SEBAGAI FAKTA MUTLAK DALAM MENGANALISIS AKSI KORPORASI]" in prompt



@pytest.mark.asyncio
async def test_ihsg_rag_api_endpoints():
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Test stats
        res_stats = await client.get("/api/v1/rag/ihsg/emitens/stats")
        assert res_stats.status_code == 200
        stats = res_stats.json()
        assert stats["total_emitens"] >= 950
        assert stats["konglomerat_emitens"] >= 40

        # 2. Test get single emiten
        res_bren = await client.get("/api/v1/rag/ihsg/emitens/BREN")
        assert res_bren.status_code == 200
        data_bren = res_bren.json()
        assert data_bren["ticker"] == "BREN"
        assert "Barito" in data_bren["profile"]["konglomerat_group"]
        assert "[DOSSIER RESMI EMITEN BEI: $BREN]" in data_bren["rag_prompt_injection"]

        # 3. Test search
        res_search = await client.get("/api/v1/rag/ihsg/emitens/search?q=TIMAH")
        assert res_search.status_code == 200
        search_data = res_search.json()
        assert search_data["total_results"] >= 1
        assert any(r["ticker"] == "TINS" for r in search_data["results"])

        # 4. Test 404
        res_404 = await client.get("/api/v1/rag/ihsg/emitens/XXXX")
        assert res_404.status_code == 404

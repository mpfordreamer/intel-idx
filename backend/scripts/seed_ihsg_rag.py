"""
seed_ihsg_rag.py — Master Seeding Script for Structured Entity Dossier RAG.
Parses backend/rag/idx.csv (955 BEI Issuers), enriches with curated conglomerate & smart money metadata,
bulk upserts to PostgreSQL (emiten_profiles), warms up Redis cache, and generates individual .md files in backend/rag/ihsg/{TICKER}.md.
"""

import asyncio
import csv
import json
from pathlib import Path
from typing import Any
from app.utils.redis import get_redis_client
from app.config import get_settings
from app.models.ihsg_model import EmitenProfile, IHSGProfile
from app.repositories.ihsg_repository import IHSGRepository, EmitenRepository
from app.utils.db_session import async_session_factory
from app.utils.logger import get_logger

logger = get_logger("scripts.seed_ihsg_rag")
settings = get_settings()

CSV_PATH = Path(__file__).resolve().parent.parent / "rag" / "idx.csv"
MD_OUTPUT_DIR = Path(__file__).resolve().parent.parent / "rag" / "ihsg"

# Curated Intelligence Dictionary for Top Conglomerates, Blue Chips, and Key Figures
CURATED_EMITENS: dict[str, dict[str, Any]] = {
    # 1. Barito Group / Prajogo Pangestu
    "BREN": {
        "konglomerat_group": "Barito Group / Prajogo Pangestu",
        "sector": "Utilities",
        "sub_sector": "Geothermal & Renewable Energy",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Ekspansi kapasitas PLTP Wayang Windu & Salak, akuisisi pembangkit angin Sidrap.",
        "business_summary": "Pembangkit listrik tenaga panas bumi (geotermal) terbesar di Indonesia dengan kapasitas terpasang >800 MW dan diversifikasi energi angin.",
    },
    "BRPT": {
        "konglomerat_group": "Barito Group / Prajogo Pangestu",
        "sector": "Basic Materials",
        "sub_sector": "Petrochemicals & Energy Holding",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Penerbitan Obligasi Berkelanjutan dan restrukturisasi portofolio entitas anak.",
        "business_summary": "Induk usaha petrokimia terintegrasi (Chandra Asri) dan energi terbarukan (Barito Renewables) milik Prajogo Pangestu.",
    },
    "CUAN": {
        "konglomerat_group": "Barito Group / Prajogo Pangestu",
        "sector": "Energy",
        "sub_sector": "Coal & Mineral Mining",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Akuisisi 100% saham PT Petrosea Tbk (PTRO) dan konsesi tambang batubara kalori tinggi.",
        "business_summary": "Holding pertambangan batubara dan mineral terintegrasi dengan kepemilikan konsesi strategis di Kalimantan dan Sumatra.",
    },
    "TPIA": {
        "konglomerat_group": "Barito Group / Prajogo Pangestu",
        "sector": "Basic Materials",
        "sub_sector": "Petrochemicals & Infrastructure",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Pembangunan kompleks petrokimia terintegrasi CAP2 dan ekspansi infrastruktur pelabuhan/utilitas.",
        "business_summary": "Produsen petrokimia terbesar dan terintegrasi di Indonesia yang memproduksi Olefins, Polyethylene, dan Polypropylene.",
    },
    "PTRO": {
        "konglomerat_group": "Barito Group / Prajogo Pangestu",
        "sector": "Industrials",
        "sub_sector": "Mining Contractor & EPC",
        "market_cap_tier": "TIER_2_MID_CAP",
        "is_syariah": True,
        "last_corporate_action": "Perolehan kontrak jasa penambangan multi-tahun senilai triliunan rupiah dari konsesi tambang terkemuka.",
        "business_summary": "Penyedia jasa rekayasa, pengadaan & konstruksi (EPC), jasa penambangan terintegrasi, dan logistik lepas pantai.",
    },
    "SINI": {
        "konglomerat_group": "Barito Group / Prajogo Pangestu",
        "sector": "Energy",
        "sub_sector": "Mining Logistics & Strategic Assets",
        "market_cap_tier": "TIER_2_MID_CAP",
        "is_syariah": True,
        "last_corporate_action": "Perubahan pengendali strategis dan diversifikasi ke rantai pasok logistik batubara.",
        "business_summary": "Emiten logistik pertambangan dan aset infrastruktur yang diakuisisi ke dalam ekosistem Barito Group.",
    },

    # 2. Salim Group (Anthony Salim)
    "INDF": {
        "konglomerat_group": "Salim Group",
        "sector": "Consumer Non-Cyclicals",
        "sub_sector": "Food & Beverage Holding",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Pembagian dividen tunai rutin dan optimalisasi agribisnis serta distribusi rantai pasok.",
        "business_summary": "Holding konglomerasi pangan terbesar di Indonesia dengan 4 pilar: Bogasari, Produk Konsumen Bermerek (ICBP), Agribisnis, dan Distribusi.",
    },
    "ICBP": {
        "konglomerat_group": "Salim Group",
        "sector": "Consumer Non-Cyclicals",
        "sub_sector": "Packaged Food & Noodles",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Ekspansi pasar mie instan global via Pinehill Company di Timur Tengah dan Afrika.",
        "business_summary": "Produsen mie instan terbesar di dunia (Indomie) dan berbagai produk makanan ringan, bumbu, minuman, dan nutrisi anak.",
    },
    "AMMN": {
        "konglomerat_group": "Salim Group",
        "sector": "Basic Materials",
        "sub_sector": "Copper & Gold Mining",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Penyelesaian konstruksi fasilitas peleburan tembaga (smelter) Sumbawa dan ekspansi tambang Batu Hijau Fase 8.",
        "business_summary": "Raksasa tambang tembaga dan emas terintegrasi pengelola konsesi Batu Hijau dan prospek eksplorasi Elang di Nusa Tenggara Barat.",
    },
    "BUMI": {
        "konglomerat_group": "Salim Group",
        "sector": "Energy",
        "sub_sector": "Thermal Coal Mining",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Pelunasan seluruh utang PKPU obligasi OWK melalui private placement jumbo yang dimasuki Salim Group.",
        "business_summary": "Produsen batubara termal terbesar di Indonesia melalui kepemilikan PT Kaltim Prima Coal (KPC) dan PT Arutmin Indonesia.",
    },
    "BRMS": {
        "konglomerat_group": "Salim Group",
        "sector": "Basic Materials",
        "sub_sector": "Gold & Base Metals",
        "market_cap_tier": "TIER_2_MID_CAP",
        "is_syariah": True,
        "last_corporate_action": "Penyelesaian pabrik pengolahan bijih emas kedua di Palu dan peningkatan produksi konsentrasi emas.",
        "business_summary": "Produsen dan pengembang tambang emas, tembaga, dan seng terkemuka melalui konsesi di Poboya (Palu) dan Dairi Prima Mineral.",
    },
    "DNET": {
        "konglomerat_group": "Salim Group",
        "sector": "Consumer Non-Cyclicals",
        "sub_sector": "Modern Retail & Distribution",
        "market_cap_tier": "TIER_2_MID_CAP",
        "is_syariah": True,
        "last_corporate_action": "Ekspansi gerai ritel modern Indomaret dan penguatan jaringan serat optik FiberStar.",
        "business_summary": "Induk usaha ritel dan infrastruktur konsumen pemegang saham utama jaringan ritel Indomaret (PT Indomarco Prismatama) dan KFC (FAST).",
    },
    "LSIP": {
        "konglomerat_group": "Salim Group",
        "sector": "Consumer Non-Cyclicals",
        "sub_sector": "Palm Oil Agribusiness",
        "market_cap_tier": "TIER_2_MID_CAP",
        "is_syariah": True,
        "last_corporate_action": "Program replanting bibit sawit unggul dan optimalisasi rendemen CPO di kebun Sumatra/Kalimantan.",
        "business_summary": "Perusahaan perkebunan kelapa sawit dan karet terintegrasi dengan posisi kas bersih (net cash) dan tanpa utang berbunga signifikan.",
    },
    "SIMP": {
        "konglomerat_group": "Salim Group",
        "sector": "Consumer Non-Cyclicals",
        "sub_sector": "Edible Oils & Plantations",
        "market_cap_tier": "TIER_2_MID_CAP",
        "is_syariah": True,
        "last_corporate_action": "Peningkatan kapasitas pengolahan minyak goreng kemasan dan ekspansi logistik pelabuhan.",
        "business_summary": "Produsen minyak goreng dan margarin terkemuka (Bimoli, Palmia) serta pemilik perkebunan sawit terintegrasi hulu-hilir.",
    },

    # 3. Adaro Energy Group / Boy Thohir
    "ADRO": {
        "konglomerat_group": "Adaro Energy Group / Boy Thohir",
        "sector": "Energy",
        "sub_sector": "Coal Mining & Thermal Energy",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Spin-off bisnis batubara termal melalui AADI dan pembagian dividen jumbo sebelum fokus ke energi hijau.",
        "business_summary": "Konglomerasi energi dan tambang terbesar yang bertransformasi ke mineral metalurgi, hilirisasi aluminium hijau, dan PLTA.",
    },
    "AADI": {
        "konglomerat_group": "Adaro Energy Group / Boy Thohir",
        "sector": "Energy",
        "sub_sector": "Thermal Coal Operations",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Spin-off dan pencatatan saham perdana terpisah untuk fokus mengelola tambang batubara termal PT Adaro Indonesia.",
        "business_summary": "Entitas murni pengelola konsesi batubara termal berbiaya rendah dengan pasar ekspor utama ke India, China, dan Asia Tenggara.",
    },
    "ADMR": {
        "konglomerat_group": "Adaro Energy Group / Boy Thohir",
        "sector": "Basic Materials",
        "sub_sector": "Metallurgical Coal & Aluminium",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Konstruksi smelter aluminium 500.000 ton di Kawasan Industri Kalimantan Utara (KIPI).",
        "business_summary": "Produsen tunggal batubara kokas keras (hard coking coal) untuk industri baja dan pengembang smelter aluminium rendah karbon.",
    },
    "MGLV": {
        "konglomerat_group": "Adaro Energy Group / Boy Thohir",
        "sector": "Financials",
        "sub_sector": "Financial Services & Strategic Holdings",
        "market_cap_tier": "TIER_3_SMALL_CAP",
        "is_syariah": False,
        "last_corporate_action": "Aksi akuisisi dan restrukturisasi portofolio sekuritas dan pembiayaan terstruktur.",
        "business_summary": "Emiten jasa keuangan, sekuritas, dan investasi portofolio strategis yang terafiliasi dengan Boy Thohir.",
    },
    "ESSA": {
        "konglomerat_group": "Adaro Energy Group / Boy Thohir",
        "sector": "Basic Materials",
        "sub_sector": "Ammonia & LPG Processing",
        "market_cap_tier": "TIER_2_MID_CAP",
        "is_syariah": True,
        "last_corporate_action": "Proyek studi Blue Ammonia dengan teknologi Carbon Capture and Storage (CCS).",
        "business_summary": "Pengolah kilang LPG swasta pertama dan produsen amonia terkemuka di Banggai, Sulawesi Tengah.",
    },

    # 4. Sinar Mas Group (Widjaja Family)
    "DSSA": {
        "konglomerat_group": "Sinar Mas Group",
        "sector": "Energy",
        "sub_sector": "Power Generation, Coal & Technology",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Stock split 1:10 untuk meningkatkan likuiditas perdagangan saham dan ekspansi ke bisnis pusat data (data center).",
        "business_summary": "Flagship energi dan teknologi Sinar Mas Group dengan lini bisnis pembangkit listrik IPP, tambang batubara (Golden Energy Mines), dan infrastruktur digital.",
    },
    "INKP": {
        "konglomerat_group": "Sinar Mas Group",
        "sector": "Basic Materials",
        "sub_sector": "Pulp & Paper Manufacturing",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Pembangunan pabrik kertas industri baru di Karawang senilai 3,6 miliar USD.",
        "business_summary": "Salah satu produsen pulp dan kertas terbesar di dunia dengan jaringan ekspor ke lebih dari 150 negara.",
    },
    "TKIM": {
        "konglomerat_group": "Sinar Mas Group",
        "sector": "Basic Materials",
        "sub_sector": "Paper & Chemical Packaging",
        "market_cap_tier": "TIER_2_MID_CAP",
        "is_syariah": True,
        "last_corporate_action": "Penerbitan surat utang untuk ekspansi lini konversi kertas dan penguatan modal kerja.",
        "business_summary": "Produsen kertas budaya, kemasan karton, dan produk kimia turunan pemrosesan pulp.",
    },
    "BSDE": {
        "konglomerat_group": "Sinar Mas Group",
        "sector": "Properties",
        "sub_sector": "Township & Real Estate Development",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Akuisisi mayoritas saham PT Suryamas Dutamakmur Tbk (SMDM) di Rancamaya Bogor.",
        "business_summary": "Pengembang kota mandiri terbesar di Indonesia (BSD City seluas 6.000 ha) dan berbagai proyek properti terintegrasi transit.",
    },
    "SMMA": {
        "konglomerat_group": "Sinar Mas Group",
        "sector": "Financials",
        "sub_sector": "Financial Conglomeration",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": False,
        "last_corporate_action": "Integrasi ekosistem keuangan digital Sinar Mas dan penguatan modal entitas asuransi & perbankan.",
        "business_summary": "Holding jasa keuangan terintegrasi menaungi Bank Sinarmas, Asuransi Sinar Mas, Sinarmas Sekuritas, dan pembiayaan Simas.",
    },

    # 5. Low Tuck Kwong (Bayan Group)
    "BYAN": {
        "konglomerat_group": "Bayan Group / Low Tuck Kwong",
        "sector": "Energy",
        "sub_sector": "Low-Sulphur Coal Mining",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Penyelesaian jalan angkut batubara (hauling road) 100 km dan fasilitas muat tongkang muara Pahu.",
        "business_summary": "Produsen batubara ramah lingkungan berkalori tinggi (Tabang Project) dengan struktur biaya produksi terendah di industri.",
    },
    "VOKS": {
        "konglomerat_group": "Bayan Group / Low Tuck Kwong",
        "sector": "Industrials",
        "sub_sector": "Electrical & Telecom Cables",
        "market_cap_tier": "TIER_3_SMALL_CAP",
        "is_syariah": True,
        "last_corporate_action": "Pengadaan kabel tegangan tinggi bawah laut untuk proyek transmisi listrik PLN.",
        "business_summary": "Produsen kabel tembaga, kabel aluminium, dan kabel serat optik untuk sektor kelistrikan dan telekomunikasi.",
    },

    # 6. Haji Isam / Samsudin Andi Arsyad (Jhonlin Group)
    "JARR": {
        "konglomerat_group": "Jhonlin Group / Haji Isam",
        "sector": "Consumer Non-Cyclicals",
        "sub_sector": "Biodiesel & Palm Agro",
        "market_cap_tier": "TIER_2_MID_CAP",
        "is_syariah": True,
        "last_corporate_action": "Merger dengan PT Jhonlin Agro Mandiri dan ekspansi pabrik refinery minyak goreng di Kotabaru.",
        "business_summary": "Produsen biodiesel (FAME) terintegrasi perkebunan kelapa sawit dan kilang minyak goreng di Kalimantan Selatan.",
    },
    "PGUN": {
        "konglomerat_group": "Jhonlin Group / Haji Isam",
        "sector": "Consumer Non-Cyclicals",
        "sub_sector": "Palm Oil Plantations",
        "market_cap_tier": "TIER_3_SMALL_CAP",
        "is_syariah": True,
        "last_corporate_action": "Peningkatan kapasitas pabrik kelapa sawit (PKS) di Tanah Bumbu.",
        "business_summary": "Perusahaan perkebunan kelapa sawit dan pengolahan tandan buah segar (TBS) di Kalimantan.",
    },
    "PADA": {
        "konglomerat_group": "Jhonlin Group / Haji Isam",
        "sector": "Industrials",
        "sub_sector": "Facility Services & Mining Logistics",
        "market_cap_tier": "TIER_3_SMALL_CAP",
        "is_syariah": True,
        "last_corporate_action": "Ekspansi jasa outsourcing pemeliharaan teknis dan fasilitas pertambangan.",
        "business_summary": "Penyedia jasa alih daya (outsourcing) tenaga kerja terampil dan manajemen fasilitas terintegrasi.",
    },

    # 7. BUMN & Holding Industri Tambang MIND ID
    "TINS": {
        "konglomerat_group": "MIND ID / BUMN",
        "sector": "Basic Materials",
        "sub_sector": "Tin Mining & Metallurgy",
        "market_cap_tier": "TIER_2_MID_CAP",
        "is_syariah": True,
        "last_corporate_action": "Optimalisasi smelter TSL Ausmelt dan penertiban tata kelola penambangan timah rakyat di Bangka Belitung.",
        "business_summary": "Produsen dan eksportir logam timah murni terbesar kedua di dunia dengan konsesi tambang darat dan laut di Bangka Belitung dan Kepulauan Riau.",
    },
    "ANTM": {
        "konglomerat_group": "MIND ID / BUMN",
        "sector": "Basic Materials",
        "sub_sector": "Gold, Nickel & Bauxite",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Kerja sama proyek ekosistem baterai kendaraan listrik (EV Battery) terintegrasi dengan konsorsium CBL/CATL.",
        "business_summary": "Produsen terintegrasi komoditas emas batangan (Logam Mulia), feronikel, dan bijih bauksit milik negara.",
    },
    "PTBA": {
        "konglomerat_group": "MIND ID / BUMN",
        "sector": "Energy",
        "sub_sector": "Coal Mining & Gasification",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Ekspansi angkutan batubara jalur kereta api Tanjung Enim - Keramasan dan PLTU Mulut Tambang Sumsel-8.",
        "business_summary": "Badan Usaha Milik Negara pengelola tambang batubara tertua dengan cadangan jumbo di Tanjung Enim, Sumatra Selatan.",
    },
    "INCO": {
        "konglomerat_group": "MIND ID / BUMN",
        "sector": "Basic Materials",
        "sub_sector": "Nickel Mining & HPAL Smelting",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Divestasi 14% saham ke MIND ID dan percepatan proyek smelter HPAL Pomalaa dan Bahodopi.",
        "business_summary": "Produsen nikel dalam matte rendah karbon berbasis energi hidro (PLTA) di Sorowako, Sulawesi Selatan.",
    },
    "PGAS": {
        "konglomerat_group": "MIND ID / BUMN",
        "sector": "Utilities",
        "sub_sector": "Natural Gas Infrastructure",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Penyelesaian jaringan pipa gas transmisi Cirebon-Semarang (Cisem) dan ekspansi jaringan gas rumah tangga.",
        "business_summary": "Subholding Gas Pertamina yang menguasai >90% infrastruktur transmisi dan distribusi gas bumi nasional.",
    },
    "BBRI": {
        "konglomerat_group": "MIND ID / BUMN",
        "sector": "Financials",
        "sub_sector": "Micro & SME Banking",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": False,
        "last_corporate_action": "Integrasi Holding Ultra Mikro (Pegadaian & PNM) dan pembagian dividen interim jumbo.",
        "business_summary": "Bank dengan laba bersih terbesar di Indonesia dengan fokus kepemimpinan mutlak pada pembiayaan segmen UMKM dan ultra mikro.",
    },
    "BMRI": {
        "konglomerat_group": "MIND ID / BUMN",
        "sector": "Financials",
        "sub_sector": "Corporate & Digital Banking",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": False,
        "last_corporate_action": "Akselerasi aplikasi super-app Livin' & Kopra by Mandiri dan ekspansi kredit korporasi berkelanjutan.",
        "business_summary": "Bank aset terbesar di Indonesia dengan kekuatan utama pada pembiayaan wholesale, sindikasi BUMN, dan ekosistem rantai pasok korporat.",
    },
    "BBNI": {
        "konglomerat_group": "MIND ID / BUMN",
        "sector": "Financials",
        "sub_sector": "International & Commercial Banking",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": False,
        "last_corporate_action": "Peluncuran aplikasi perbankan digital baru wondr by BNI dan penguatan jaringan kantor cabang luar negeri.",
        "business_summary": "Bank BUMN tertua yang ditugaskan sebagai bank global Indonesia untuk melayani transaksi diaspora dan perdagangan internasional.",
    },
    "TLKM": {
        "konglomerat_group": "MIND ID / BUMN",
        "sector": "Infrastructure",
        "sub_sector": "Telecommunications & Data Center",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Konsolidasi Fixed Mobile Convergence (FMC) Indihome ke Telkomsel dan pembangunan Hyperscale Data Center.",
        "business_summary": "Penyedia layanan telekomunikasi, serat optik, dan pusat data terbesar di Indonesia melalui Telkomsel dan Mitratel.",
    },

    # 8. Djarum / Hartono Brothers
    "BBCA": {
        "konglomerat_group": "Djarum / Hartono Brothers",
        "sector": "Financials",
        "sub_sector": "Commercial Banking",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": False,
        "last_corporate_action": "Pembagian dividen tunai rekor dan penguatan sistem transaksi pembayaran transaksi retail nasional.",
        "business_summary": "Bank swasta dengan kapitalisasi pasar terbesar di Asia Tenggara, terkenal dengan CASA murah dan kualitas aset (NPL rendah) terdepan.",
    },
    "TOWR": {
        "konglomerat_group": "Djarum / Hartono Brothers",
        "sector": "Infrastructure",
        "sub_sector": "Telecommunication Towers & Fiber",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Akuisisi kepemilikan mayoritas saham PT Inti Bangun Sejahtera Tbk (IBST) untuk ekspansi jaringan fiber optik.",
        "business_summary": "Pengelola menara telekomunikasi independen terbesar di Indonesia melalui Protelindo dan penyedia jaringan kabel fiber optik FTTT.",
    },

    # 9. Astra International
    "ASII": {
        "konglomerat_group": "Astra International",
        "sector": "Consumer Cyclicals",
        "sub_sector": "Automotive & Conglomeration",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Investasi ke sektor layanan kesehatan (Hermina) dan ekspansi rantai pasok nikel dan energi terbarukan.",
        "business_summary": "Konglomerasi multi-sektor paling terdiversifikasi di Indonesia yang menguasai pangsa pasar otomotif (Toyota, Daihatsu, Honda), alat berat, dan jasa keuangan.",
    },
    "UNTR": {
        "konglomerat_group": "Astra International",
        "sector": "Industrials",
        "sub_sector": "Heavy Machinery & Mining Contracting",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Akuisisi tambang emas Martabe dan smelter nikel Stargate Pasific Resources.",
        "business_summary": "Distributor resmi alat berat Komatsu, kontraktor penambangan batubara terbesar (PAMA), serta pemilik tambang emas dan nikel.",
    },

    # 10. Medco Group (Keluarga Panigoro)
    "MEDC": {
        "konglomerat_group": "Medco Group / Panigoro",
        "sector": "Energy",
        "sub_sector": "Oil & Gas E&P, Geothermal",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Akuisisi blok migas lepas pantai Corridor dan divestasi aset non-inti untuk percepatan deleveraging utang.",
        "business_summary": "Perusahaan energi dan sumber daya alam terkemuka di Asia Tenggara dengan aset produksi migas di Natuna, Sumatra, serta kepemilikan 21% di AMMN.",
    },

    # 11. Saratoga Group (Sandiaga Uno / Edwin Soeryadjaya)
    "SRTG": {
        "konglomerat_group": "Saratoga Group",
        "sector": "Financials",
        "sub_sector": "Active Investment Holding",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Realisasi monetisasi portofolio dan pembagian dividen kas dari laba investasi emiten terafiliasi.",
        "business_summary": "Perusahaan investasi aktif pertama di Indonesia yang membidani kelahiran blue chips seperti Adaro Energy, Merdeka Copper Gold, dan Tower Bersama.",
    },
    "MDKA": {
        "konglomerat_group": "Saratoga Group",
        "sector": "Basic Materials",
        "sub_sector": "Gold & Copper Mining",
        "market_cap_tier": "TIER_1_BIG_CAP",
        "is_syariah": True,
        "last_corporate_action": "Penyelesaian studi kelayakan Proyek Tembaga Tujuh Bukit Bawah Tanah (underground) kelas dunia.",
        "business_summary": "Produsen emas tambang Tujuh Bukit (Banyuwangi), tembaga Wetar, dan pemegang saham pengendali Merdeka Battery Materials (MBMA).",
    },
}


def _infer_sector_from_name(name: str) -> tuple[str, str]:
    """Infers official BEI sector and sub-sector from corporate entity name keywords."""
    n = name.upper()
    if any(k in n for k in ["BANK", "FINANCE", "ASURANSI", "SEKURITAS", "MODAL", "KAPITAL"]):
        return "Financials", "Banking & Financial Services"
    elif any(k in n for k in ["TAMBANG", "BATUBARA", "MINERAL", "ENERGI", "MIGAS", "PETROLEUM", "OIL", "GAS"]):
        return "Energy", "Oil, Gas & Coal Exploration"
    elif any(k in n for k in ["KIMIA", "SEMEN", "BAJA", "LOGAM", "TIMAH", "TEMBAGA", "PULP", "KERTAS"]):
        return "Basic Materials", "Basic Materials & Mining Products"
    elif any(k in n for k in ["PROPERTI", "PROPERTY", "REALTY", "LAND", "DEVELOPMENT", "ESTATE", "KOTA"]):
        return "Properties", "Property & Real Estate"
    elif any(k in n for k in ["FARMASI", "KESEHATAN", "HOSPITAL", "RUMAH SAKIT", "MEDIKA", "FARMA", "LABORATORIUM"]):
        return "Healthcare", "Healthcare & Pharmaceuticals"
    elif any(k in n for k in ["TEKNOLOGI", "DIGITAL", "APLIKASI", "DATA", "TELEKOMUNIKASI", "MEDIA"]):
        return "Technology", "Technology & Digital Services"
    elif any(k in n for k in ["TRANSPORTASI", "LOGISTIK", "PELAYARAN", "LOGISTICS", "CARGO", "INFRASTRUKTUR", "TOWER"]):
        return "Infrastructure", "Transportation & Infrastructure"
    elif any(k in n for k in ["AGRO", "SAWIT", "PERKEBUNAN", "POULTRY", "UNGGAS", "PAKAN", "IKAN", "FOOD", "MAKANAN", "MINUMAN", "ROTI", "SUSU"]):
        return "Consumer Non-Cyclicals", "Food, Agribusiness & Consumer Staples"
    elif any(k in n for k in ["OTOMOTIF", "MOBIL", "MOTOR", "RITEL", "DEPARTMENT", "HOTEL", "PARIWISATA", "FASHION", "TEKSTIL"]):
        return "Consumer Cyclicals", "Automotive, Retail & Consumer Discretionary"
    elif any(k in n for k in ["INDUSTRI", "PABRIK", "ENGINEERING", "ELEKTRONIK", "MESIN", "ALAT BERAT"]):
        return "Industrials", "Industrial Machinery & Components"
    else:
        return "Industrials", "General Trading & Manufacturing"


def generate_markdown_content(p: dict[str, Any]) -> str:
    """Generates standardized clean Markdown representation for ChromaDB / documentation."""
    ticker = p["ticker"].upper()
    name = p["company_name"]
    konglo = p.get("konglomerat_group") or "Independen / Non-Konglomerasi"
    sector = p["sector"]
    subsec = p["sub_sector"]
    tier = p.get("market_cap_tier", "TIER_3_SMALL_CAP")
    syariah = "Daftar Efek Syariah (DES)" if p.get("is_syariah") else "Non-DES"
    biz = p.get("business_summary") or f"Kegiatan operasional, perdagangan dan jasa perseroan di sektor {sector}."
    action = p.get("last_corporate_action") or "Keterbukaan informasi dan aksi korporasi berkala di Bursa Efek Indonesia."

    return f"""# Profil Emiten BEI: ${ticker} — {name}

- **Kode Saham:** ${ticker}
- **Nama Resmi:** {name}
- **Afiliasi Konglomerasi / Tokoh:** {konglo}
- **Sektor BEI:** {sector}
- **Sub-Sektor:** {subsec}
- **Klasifikasi Kapitalisasi:** {tier}
- **Status Syariah:** {syariah}

## Ringkasan Lini Bisnis & Operasional
{biz}

## Riwayat & Rekam Jejak Aksi Korporasi
{action}
""".strip()


async def run_seed() -> dict[str, Any]:
    """
    Main seeding routine:
    1. Reads all lines from backend/rag/idx.csv.
    2. Builds 955 complete profile payloads.
    3. Bulk upserts into PostgreSQL.
    4. Pre-warms Redis cache.
    5. Exports 955 markdown files into backend/rag/ihsg/{TICKER}.md.
    """
    if not CSV_PATH.exists():
        logger.error(f"Cannot find idx.csv at {CSV_PATH}")
        return {"status": "error", "message": f"CSV not found at {CSV_PATH}"}

    MD_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    records: list[dict[str, Any]] = []
    seen_tickers = set()

    with open(CSV_PATH, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            if not row or len(row) < 2:
                continue
            first_col = row[0].strip()
            if first_col.startswith("#") or first_col.lower() == "symbol":
                continue

            ticker = first_col.upper().replace("$", "").strip()
            name = row[1].strip()

            if not ticker or len(ticker) != 4 or ticker in seen_tickers:
                continue

            seen_tickers.add(ticker)

            # Check if this ticker is in our curated dictionary
            if ticker in CURATED_EMITENS:
                cur = CURATED_EMITENS[ticker]
                profile = {
                    "ticker": ticker,
                    "company_name": name,
                    "konglomerat_group": cur.get("konglomerat_group"),
                    "sector": cur.get("sector", "Basic Materials"),
                    "sub_sector": cur.get("sub_sector", "General"),
                    "kbli_code": cur.get("kbli_code"),
                    "market_cap_tier": cur.get("market_cap_tier", "TIER_1_BIG_CAP"),
                    "is_syariah": cur.get("is_syariah", False),
                    "last_corporate_action": cur.get("last_corporate_action"),
                    "business_summary": cur.get("business_summary"),
                }
            else:
                # Heuristic derivation for the remaining small/mid-caps
                sec, subsec = _infer_sector_from_name(name)
                profile = {
                    "ticker": ticker,
                    "company_name": name,
                    "konglomerat_group": "Independen / Non-Konglomerasi",
                    "sector": sec,
                    "sub_sector": subsec,
                    "kbli_code": None,
                    "market_cap_tier": "TIER_3_SMALL_CAP",
                    "is_syariah": True,
                    "last_corporate_action": "Laporan keterbukaan informasi dan rapat umum pemegang saham tahunan.",
                    "business_summary": f"Perseroan menjalankan kegiatan operasional dan penyediaan produk/jasa pada sektor {sec} ({subsec}) di Indonesia.",
                }

            records.append(profile)

    logger.info(f"Parsed {len(records)} unique issuers from idx.csv. Starting database upsert...")

    # 1. Bulk Upsert into PostgreSQL
    async with async_session_factory() as session:
        repo = IHSGRepository(session)
        upserted_count = await repo.bulk_upsert_profiles(records, batch_size=250)
        await session.commit()

    # 2. Pre-warm Redis Cache
    redis_conn = None
    cached_count = 0
    try:
        redis_conn = await get_redis_client()
        pipe = redis_conn.pipeline()
        for r in records:
            pipe.set(f"dossier:{r['ticker'].upper()}", json.dumps(r), ex=604800)
        res = await pipe.execute()
        cached_count = len(res)
        logger.info(f"Successfully warmed {cached_count} keys in Redis cache.")
    except Exception as e:
        logger.warning(f"Redis cache warming skipped: {e}")

    # 3. Export all 955 Markdown files to backend/rag/ihsg/{TICKER}.md
    md_count = 0
    for r in records:
        md_text = generate_markdown_content(r)
        target_file = MD_OUTPUT_DIR / f"{r['ticker'].upper()}.md"
        target_file.write_text(md_text, encoding="utf-8")
        md_count += 1

    logger.info(f"Successfully generated {md_count} Markdown (.md) dossiers in {MD_OUTPUT_DIR}")

    return {
        "status": "success",
        "total_parsed": len(records),
        "database_upserted": upserted_count,
        "redis_cached": cached_count,
        "markdown_files_created": md_count,
        "output_directory": str(MD_OUTPUT_DIR),
    }


if __name__ == "__main__":
    result = asyncio.run(run_seed())
    print("\n=== SEEDING RESULT ===")
    print(json.dumps(result, indent=2))

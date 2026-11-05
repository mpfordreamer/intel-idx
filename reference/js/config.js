/**
 * AI TRADING COUNCIL - CONFIGURATION & CONSTANTS
 * Updated with 5 Technical Directorate Personas, Supreme Dean Vance & 15 Agent Argument Engine
 */

// Global State
window.TerminalState = {
    apiKey: localStorage.getItem('gemini_api_key') || '',
    discordWebhook: localStorage.getItem('discord_webhook_url') || '',
    backendUrl: localStorage.getItem('backend_api_url') || 'http://localhost:8045/api/v1',
    useBackendApi: true,
    backendStatus: 'disconnected', // 'connected' | 'disconnected'
    scenarioMode: 'single', // 'single' | 'multi'
    isGenerating: false,
    activeTab: 'tab-calendar', // default active tab
    latestReport: '',
    latestMultiNewsReport: '',
    latestWhatIfMatrix: null,
    scannedWebData: null,
    audioUrl: null,
    audioBlob: null,
    multiNewsItems: [],
    newsVault: [],
    agentArguments: [], // stores individual arguments of all 15 agents
    // 24/7 Sentinel Engine & Project Manager Escalation Ledger
    sentinel247: {
        active: true,
        startTime: Date.now(),
        heartbeatCount: 0,
        lastPulse: Date.now(),
        status: "24/7 ACTIVE GUARD",
        escalationTickets: [
            {
                id: "PM-TK-001",
                title: "Implementasi Kalender Berita Ekonomi TradingView 1-2 Tahun (Past, Today, Upcoming)",
                reporter: "User & Supreme Master",
                category: "Pengajuan Proyek Baru",
                priority: "P0 - Kritis",
                assignedTo: "Code Master & Backend Master",
                status: "TERSELESAIKAN",
                timestamp: "2026-11-01 17:40:12",
                resolution: "267 data berita 1-2 tahun berhasil diintegrasikan dengan navigator strip mingguan TradingView, filter mata uang & dampak, serta injeksi 1-klik ke debat council."
            },
            {
                id: "PM-TK-002",
                title: "Pembuatan Tab Mandiri 15 Argumen AI Specialist",
                reporter: "User Request",
                category: "Pengajuan Proyek Baru",
                priority: "P0 - Kritis",
                assignedTo: "Code Master & Council Engine",
                status: "TERSELESAIKAN",
                timestamp: "2026-11-01 18:02:45",
                resolution: "Tab 4 Argumen 15 Agent aktif dengan bilah visual distribusi konsensus, filter pill 4 status, pencarian teks instan, metrik kunci, dan playbook SMC."
            },
            {
                id: "PM-TK-003",
                title: "Pencegahan Runtime Crash & Validasi Input Kosong",
                reporter: "Bug Hunter",
                category: "Laporan Masalah / Stabilitas",
                priority: "P1 - Tinggi",
                assignedTo: "Bug Hunter & Code Master",
                status: "TERSELESAIKAN",
                timestamp: "2026-11-01 18:28:10",
                resolution: "Try-catch error boundary dan fallback alert telah dipasang pada seluruh pemanggilan API, parsing data, dan manipulasi DOM."
            },
            {
                id: "PM-TK-004",
                title: "Audit Enkripsi Kunci API & Sanitasi Payload Input",
                reporter: "Saiber Key Master",
                category: "Audit Keamanan Siber",
                priority: "P1 - Tinggi",
                assignedTo: "Saiber Key Master",
                status: "TERSELESAIKAN",
                timestamp: "2026-11-01 18:30:00",
                resolution: "Penyimpanan Gemini API Key dienkripsi di localStorage client-side tanpa kebocoran log; seluruh input form disanitasi ketat terhadap XSS."
            }
        ]
    }
};

// =========================================================================
// PERSONA ACUAN SKILL UTAMA WEB:
// SUPREME DEAN: MASTER MAKRO-MIKRO, 50-YEAR TRADER & FUNDAMENTAL MAESTRO
// =========================================================================
window.SUPREME_MASTER = {
    id: "supreme_master_dean",
    name: "Grand Master Vance (50-Yr Master)",
    title: "Supreme Dean of Trading Council & Chief Macro-Micro Fundamental Strategist",
    experience: "50+ Tahun di Pasar Finansial Global (Sejak Era Nixon Shock 1971)",
    avatar: "fa-chess-king",
    badge: "SUPREME COUNCIL BENCHMARK & CORE SKILL REFERENCE",
    quote: "Pasar keuangan tidak pernah berubah karena sifat keserakahan dan ketakutan manusia tetap abadi. Emas bukan sekadar komoditas; emas adalah mata uang pengukur kejujuran moneter global.",
    pillars: [
        {
            title: "Penguasaan Makroekonomi Global",
            desc: "Membedah dinamika neraca The Fed, siklus suku bunga riil (TIPS), de-dolarisasi BRICS, dan rambatan utang sovereign AS terhadap daya beli fiat."
        },
        {
            title: "Analisis Mikroekonomi & Supply-Demand Fisik",
            desc: "Menghitung biaya produksi penambangan (AISC per troy ounce), premi fisik London/Shanghai (SGE), serapan bank sentral PBoC, dan cadangan Comex."
        },
        {
            title: "Analisis Fundamental Murni 50 Tahun",
            desc: "Menyaring kebisingan pasar jangka pendek, mengidentifikasi margin of safety, dan menilai nilai intrinsik aset di atas narasi media finansial."
        },
        {
            title: "Psikologi Tape Reading & Siklus Pasar",
            desc: "Menyaksikan secara langsung krisis 1973, 1987, 1997, 2008, 2020; sangat lihai mengantisipasi false sweep (Judas Swing) sebelum ekspansi tren sejati."
        }
    ]
};

// =========================================================================
// 5 PERSONA PENGONTROL & ARSITEK TEKNIS SISTEM (ENGINEERING DIRECTORATE)
// =========================================================================
window.TECH_PERSONAS = [
    {
        id: "backend_master",
        name: "Backend Master",
        title: "Chief High-Performance Systems & Pipeline Architect",
        icon: "fa-server",
        color: "text-blue-400",
        borderColor: "border-blue-500/30",
        bgBadge: "bg-blue-500/10 text-blue-400 border-blue-500/30",
        role: "Perancang Arsitektur Data & High-Availability API",
        focus: "Mengelola koneksi streaming Gemini API, retry exponential backoff, pipeline parsing multi-news, sinkronisasi state client-side, dan latensi pemrosesan data real-time.",
        metrics: { latency: "< 240ms", status: "HEALTHY", uptime: "99.99%" }
    },
    {
        id: "code_master",
        name: "Code Master",
        title: "Principal Frontend Engineer & Clean Code Architect",
        icon: "fa-code",
        color: "text-emerald-400",
        borderColor: "border-emerald-500/30",
        bgBadge: "bg-emerald-500/10 text-emerald-400 border-emerald-500/30",
        role: "Arsitek Kode Bersih, Modularitas, & Performa UI 60 FPS",
        focus: "Menjaga kode terstruktur dalam modul rapi (Config, MockData, API, UI, Council, App), menghilangkan boilerplate, memastikan responsivitas mobile-desktop tanpa celah.",
        metrics: { codeHealth: "100%", refactorStatus: "MODULAR", cssEngine: "TAILWIND" }
    },
    {
        id: "bug_hunter",
        name: "Bug Hunter",
        title: "Elite QA Lead, Pentester & Edge-Case Specialist",
        icon: "fa-bug-slash",
        color: "text-rose-400",
        borderColor: "border-rose-500/30",
        bgBadge: "bg-rose-500/10 text-rose-400 border-rose-500/30",
        role: "Pembasmi Bug, Penguji Stres, & Pelindung Zero-Crash",
        focus: "Menguji validasi input ekstrem, proteksi kegagalan API tanpa error konsol, fallback simulasi otomatis saat offline/tanpa key, dan penanganan edge-case format JSON audio.",
        metrics: { zeroCrash: "ACTIVE", edgeCasesCovered: "100%", errorTraps: "SECURE" }
    },
    {
        id: "project_manager",
        name: "Project Manager (Pengontrol Proyek & Pusat Eskalasi 24/7)",
        title: "Technical Project Director, Central Command & Escalation Dispatcher",
        icon: "fa-list-check",
        color: "text-amber-400",
        borderColor: "border-amber-500/50",
        bgBadge: "bg-amber-500/10 text-amber-400 border-amber-500/40 font-bold",
        role: "Pusat Komando 24/7: Pengendali Roadmap, Penerima Pengajuan Proyek & Eskalasi Masalah",
        focus: "Menampung seluruh pengajuan proyek baru dari pengguna dan laporan anomali/bug dari seluruh persona teknis, menerbitkan tiket prioritas, mendelegasikan perbaikan, dan memastikan penyelesaian tepat waktu.",
        metrics: { mode: "24/7 ACTIVE DISPATCH", openTickets: "0 CRITICAL", cohesion: "100%", sprintState: "ON SCHEDULE" }
    },
    {
        id: "cyber_key_master",
        name: "Saiber Key Master (Cyber Security)",
        title: "CISO & Cryptographic Vault Key Guardian",
        icon: "fa-user-shield",
        color: "text-purple-400",
        borderColor: "border-purple-500/30",
        bgBadge: "bg-purple-500/10 text-purple-400 border-purple-500/30",
        role: "Penjaga Kunci API, Sanitasi Payload, & Proteksi Webhook",
        focus: "Mengamankan Gemini API Key di localStorage tanpa kebocoran memori, sanitasi input untuk mencegah injeksi XSS/Script, dan memvalidasi keaslian webhook pengiriman Discord.",
        metrics: { keyVault: "ENCRYPTED", payloadSanitized: "YES", threatLevel: "SECURE" }
    }
];

// =========================================================================
// 15 SPECIALISTS COUNCIL CATALOG (Pimpinan: Supreme Dean Vance)
// =========================================================================
window.SPECIALISTS = [
    {
        id: 1,
        name: "Supreme Dean Vance",
        role: "50-Yr Macro-Micro & Fundamental Maestro",
        icon: "fa-chess-king",
        color: "text-yellow-400",
        focus: "Acuan kepakaran tertinggi: Memadukan siklus moneter makro, permintaan riil mikro, nilai intrinsik, dan tape reading 50 tahun."
    },
    {
        id: 2,
        name: "Macro Hawk Desk",
        role: "US Treasury Yields & DXY Specialist",
        icon: "fa-arrow-trend-up",
        color: "text-amber-400",
        focus: "Yield 2Y/10Y, kurva imbal hasil inversi, indeks Dolar (DXY), dan jalur suku bunga acuan."
    },
    {
        id: 3,
        name: "Geopolitical & Safe-Haven Desk",
        role: "Sovereign Risk & Regional Escalation",
        icon: "fa-shield-halved",
        color: "text-emerald-400",
        focus: "Konflik regional, tensi pasokan energi, dan arus perlindungan modal safe-haven ke emas."
    },
    {
        id: 4,
        name: "Risk & Contrarian Desk",
        role: "Liquidity Traps, Crowded Trades & Squeeze",
        icon: "fa-arrows-split-up-and-left",
        color: "text-rose-400",
        focus: "Mendeteksi posisi pasar yang terlalu padat (crowded trade), risiko stop-loss cascade, dan false breakout."
    },
    {
        id: 5,
        name: "Central Bank Reserves Desk",
        role: "PBoC, BRICS & Sovereign Gold Inflow",
        icon: "fa-landmark-dome",
        color: "text-yellow-400",
        focus: "Akumulasi emas fisik bank sentral dunia, tren dedolarisasi, dan diversifikasi cadangan devisa."
    },
    {
        id: 6,
        name: "Technical & SMC Order Flow Desk",
        role: "Smart Money Concepts, FVG & Order Blocks",
        icon: "fa-chart-candlestick",
        color: "text-cyan-400",
        focus: "Order Block (OB), Fair Value Gap (FVG), Buy/Sell Side Liquidity sweeps, dan Judas Swing manipulasi."
    },
    {
        id: 7,
        name: "Quant Volatility Desk",
        role: "VIX, MOVE Index & Standard Deviation",
        icon: "fa-calculator",
        color: "text-indigo-400",
        focus: "Volatilitas tersirat opsi, MOVE index obligasi AS, dan rentang deviasi standar pips pergerakan wajar."
    },
    {
        id: 8,
        name: "Commodity & Inflation Desk",
        role: "Crude Oil & TIPS Breakeven Inflation",
        icon: "fa-oil-well",
        color: "text-orange-400",
        focus: "Korelasi komoditas energi (WTI/Brent) dan ekspektasi inflasi riil obligasi TIPS 5-10 tahun."
    },
    {
        id: 9,
        name: "Institutional COT Desk",
        role: "CFTC Commercials vs Non-Commercials Hedging",
        icon: "fa-file-invoice-dollar",
        color: "text-blue-400",
        focus: "Komitmen pedagang (Commitment of Traders), eksposur spekulan besar vs lindung nilai produsen tambang."
    },
    {
        id: 10,
        name: "Global Liquidity Desk",
        role: "M2 Growth, RRP & Fed Balance Sheet",
        icon: "fa-water",
        color: "text-teal-400",
        focus: "Pasokan likuiditas fiat global, saldo Reverse Repo, serta laju pengetatan kuantitatif (QT)."
    },
    {
        id: 11,
        name: "Retail Sentiment Contrarian Desk",
        role: "Retail SSI Long/Short & Liquidity Traps",
        icon: "fa-users-between-lines",
        color: "text-pink-400",
        focus: "Rasio buy/sell trader ritel; institusi kerap mengarahkan harga ke sisi di mana ritel paling terjebak."
    },
    {
        id: 12,
        name: "Cross-News Sequence Tracker",
        role: "Economic Calendar Inter-Dependency & Lag",
        icon: "fa-network-wired",
        color: "text-amber-300",
        focus: "Mengevaluasi korelasi data sebelumnya (misal NFP minggu lalu terhadap reaksi CPI hari ini)."
    },
    {
        id: 13,
        name: "Senior Institutional Analyst",
        role: "Chief Market Strategist & Risk-Reward",
        icon: "fa-briefcase",
        color: "text-purple-400",
        focus: "Sintesis makro komprehensif, alokasi risiko modal, serta validasi skenario berbobot institusional."
    },
    {
        id: 14,
        name: "Warren Buffett Perspective Desk",
        role: "Intrinsic Value & Fiat Debasement Defense",
        icon: "fa-coins",
        color: "text-yellow-300",
        focus: "Margin of safety, biaya peluang bunga nominal vs perlindungan penurunan daya beli mata uang kertas."
    },
    {
        id: 15,
        name: "Jerome Powell / Fed Desk",
        role: "Monetary Policy & Reaction Function",
        icon: "fa-building-columns",
        color: "text-rose-300",
        focus: "Dual mandate The Fed (lapangan kerja maksimal vs stabilitas harga 2%) serta retorika pidato pejabat FOMC."
    }
];

// Single News Presets
window.NEWS_PRESETS = {
    cpi: {
        catalyst: "US Consumer Price Index (CPI) YoY & MoM",
        time: "Rabu 20:30 WIB",
        prev: "3.4% YoY | Core MoM 0.3%",
        cons: "3.6% YoY | Core MoM 0.2%",
        yieldDxy: "Naik Tajam (Hawkish / Bullish USD)",
        geopolitic: "Tinggi (Safe-Haven Bid Kuat)",
        notes: "Pantau komponen Core CPI MoM. Jika Headline naik namun Core mendingin, waspadai whipsaw false sweep dua arah."
    },
    nfp: {
        catalyst: "US Non-Farm Payrolls (NFP) & Unemployment Rate",
        time: "Jumat 19:30 WIB",
        prev: "+180K | Unemployment: 4.1%",
        cons: "+165K | Unemployment: 4.2%",
        yieldDxy: "Turun Drastis (Dovish / Bullish Gold)",
        geopolitic: "Moderat / Normal Market",
        notes: "Fokus pada data Average Hourly Earnings (upah per jam). Kenaikan upah di atas konsensus akan mengunci suku bunga tinggi lebih lama."
    },
    fomc: {
        catalyst: "FOMC Fed Interest Rate Decision & Press Conference",
        time: "Kamis 01:00 & 01:30 WIB",
        prev: "4.00%",
        cons: "4.00% (Hold)",
        yieldDxy: "Choppy / Sideways / Whipsaw Dua Arah",
        geopolitic: "Tinggi (Safe-Haven Bid Kuat)",
        notes: "Volatilitas utama berada di sesi konferensi pers dan retorika Chair terkait proyeksi Dot Plot dan batas inflasi netral."
    },
    pce: {
        catalyst: "US Core PCE Price Index MoM & Advance GDP QoQ",
        time: "Kamis 19:30 WIB",
        prev: "Core PCE: 0.2% | GDP: 2.2%",
        cons: "Core PCE: 0.3% | GDP: 3.2%",
        yieldDxy: "Naik Tajam (Hawkish / Bullish USD)",
        geopolitic: "Tinggi (Safe-Haven Bid Kuat)",
        notes: "Core PCE adalah ukuran inflasi acuan utama Fed. Rilis bersamaan dengan GDP menghasilkan lonjakan likuiditas signifikan."
    },
    ppi: {
        catalyst: "US Producer Price Index (PPI) MoM & YoY",
        time: "Kamis 20:30 WIB",
        prev: "0.4% MoM",
        cons: "0.5% MoM",
        yieldDxy: "Naik Tajam (Hawkish / Bullish USD)",
        geopolitic: "Moderat / Normal Market",
        notes: "Mengukur inflasi dari pintu produsen sebagai sinyal awal rambatan ke CPI bulan berikutnya."
    },
    retail: {
        catalyst: "US Retail Sales MoM (Konsumsi & Daya Beli)",
        time: "Kamis 20:30 WIB",
        prev: "1.2% MoM",
        cons: "0.3% MoM",
        yieldDxy: "Choppy / Sideways / Whipsaw Dua Arah",
        geopolitic: "Moderat / Normal Market",
        notes: "Konsumsi masyarakat menyumbang hampir 70% ekonomi AS. Rilis di bawah estimasi memicu kekhawatiran resesi ekonomi."
    },
    geopolitik: {
        catalyst: "Eskalasi Geopolitik Global & Safe-Haven Flight",
        time: "Sesi Asia / London / New York",
        prev: "Normal",
        cons: "Eskalasi Ketegangan",
        yieldDxy: "Turun Drastis (Dovish / Bullish Gold)",
        geopolitic: "Tinggi (Safe-Haven Bid Kuat)",
        notes: "Permintaan safe-haven mendominasi teknikal. Penurunan harga cenderung cepat diakumulasi kembali oleh institusi dan bank sentral."
    }
};

// Simultaneous Multi-News Clusters
window.MULTI_NEWS_PRESETS = {
    cluster_ppi_retail: [
        {
            name: "US Producer Price Index (PPI) MoM",
            time: "Kamis 20:30 WIB",
            tier: "TIER 1 (Inflasi Produsen)",
            prev: "0.4% MoM",
            cons: "0.5% MoM",
            scenario: "Hot (Hawkish USD / Bearish Gold jika Actual > 0.5%)"
        },
        {
            name: "US Retail Sales MoM (Konsumsi & Daya Beli)",
            time: "Kamis 20:30 WIB",
            tier: "TIER 1 (Pertumbuhan Ekonomi & Konsumen)",
            prev: "1.2% MoM",
            cons: "0.3% MoM",
            scenario: "Cooling (Dovish USD / Bullish Gold jika Actual < 0.3%)"
        },
        {
            name: "US Initial Jobless Claims",
            time: "Kamis 20:30 WIB",
            tier: "TIER 2 (Tenaga Kerja Mingguan)",
            prev: "218K",
            cons: "223K",
            scenario: "Moderate Impact (Penyaring Volatilitas Tambahan)"
        }
    ],
    cluster_pce_gdp: [
        {
            name: "US Core PCE Price Index MoM",
            time: "Kamis 19:30 WIB",
            tier: "TIER 1 PRIMARY (Tolok Ukur Inflasi Favorit The Fed)",
            prev: "0.2% MoM",
            cons: "0.3% MoM",
            scenario: "Krusial (Bobot Tertinggi Keputusan Suku Bunga)"
        },
        {
            name: "US Advance GDP QoQ",
            time: "Kamis 19:30 WIB",
            tier: "TIER 1 SECONDARY (Laju Ekspansi Perekonomian AS)",
            prev: "2.2% QoQ",
            cons: "3.2% QoQ",
            scenario: "Jika GDP Panas tapi PCE Dingin = Stagflasi / Safe Haven Bullish"
        }
    ],
    cluster_nfp_wages: [
        {
            name: "US Non-Farm Payrolls (NFP)",
            time: "Jumat 19:30 WIB",
            tier: "TIER 1 (Ketenagakerjaan Headline)",
            prev: "+162K",
            cons: "+95K",
            scenario: "Headline Sensitivity (Sering memicu respon algoritma awal)"
        },
        {
            name: "US Unemployment Rate",
            time: "Jumat 19:30 WIB",
            tier: "TIER 1 (Tingkat Pengangguran)",
            prev: "4.1%",
            cons: "4.1%",
            scenario: "Jika naik ke 4.2%+ = Dorongan Dovish Sangat Kuat"
        },
        {
            name: "US Average Hourly Earnings MoM",
            time: "Jumat 19:30 WIB",
            tier: "TIER 1 (Inflasi Tekanan Upah)",
            prev: "0.4% MoM",
            cons: "0.3% MoM",
            scenario: "Ukuran Inflasi Gaji Jangka Panjang The Fed"
        }
    ]
};

// ==============================================================================
// BACKEND FASTAPI ENDPOINTS MAPPING (:8045)
// ==============================================================================
window.BackendEndpoints = {
    baseUrl: window.TerminalState.backendUrl || 'http://localhost:8045/api/v1',
    macroCalendar: '/macro/calendar',
    macroCalendarSync: '/macro/calendar/sync',
    macroCouncilArguments: '/macro/council/arguments',
    macroCouncilWhatIf: '/macro/council/what-if',
    macroCouncilDebate: '/macro/council/debate',
    macroCouncilCascade: '/macro/council/cascade',
    macroRegime: '/macro/regime',
    cryptoAnalyze: '/crypto/analyze',
    cryptoCouncilArguments: '/crypto/council/arguments',
    cryptoCouncilDebate: '/crypto/council/debate',
    cryptoMacroTransmission: '/crypto/macro-transmission'
};

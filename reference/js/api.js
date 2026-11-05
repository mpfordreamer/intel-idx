/**
 * AI TRADING COUNCIL - GEMINI API & DISCORD INTEGRATION CLIENT
 * Incorporating Supreme Dean Vance (50-Yr Veteran Macro-Micro Master) & Tech Directorate
 */

window.ApiClient = {
    TEXT_MODELS: ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash"],
    TTS_MODELS: ["gemini-2.5-flash", "gemini-2.0-flash"],

    hasValidKey: function() {
        return !!(window.TerminalState.apiKey && window.TerminalState.apiKey.trim().length > 10);
    },

    // =========================================================================
    // FASTAPI BACKEND CLIENT LAYER (:8045)
    // =========================================================================
    callBackend: async function(endpoint, options = {}) {
        const baseUrl = window.TerminalState?.backendUrl || 'http://localhost:8045/api/v1';
        const url = `${baseUrl}${endpoint}`;
        const defaultHeaders = { 'Content-Type': 'application/json' };
        const mergedOptions = {
            ...options,
            headers: { ...defaultHeaders, ...(options.headers || {}) }
        };
        try {
            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), options.timeout || 12000);
            mergedOptions.signal = controller.signal;
            const res = await fetch(url, mergedOptions);
            clearTimeout(timeoutId);
            if (!res.ok) {
                const errText = await res.text();
                throw new Error(`Backend Error (${res.status}): ${errText.substring(0, 200)}`);
            }
            if (window.TerminalState) window.TerminalState.backendStatus = 'connected';
            return await res.json();
        } catch (err) {
            if (window.TerminalState) window.TerminalState.backendStatus = 'disconnected';
            throw err;
        }
    },

    checkBackendHealth: async function() {
        try {
            const baseUrl = window.TerminalState?.backendUrl || 'http://localhost:8045/api/v1';
            const rootUrl = baseUrl.replace('/api/v1', '');
            const res = await fetch(`${rootUrl}/health`, { method: 'GET' });
            const data = await res.json();
            if (window.TerminalState) window.TerminalState.backendStatus = res.ok ? 'connected' : 'disconnected';
            return { connected: res.ok, data };
        } catch (e) {
            if (window.TerminalState) window.TerminalState.backendStatus = 'disconnected';
            return { connected: false, error: e.message };
        }
    },

    fetchCalendarEvents: async function(params = {}) {
        const query = new URLSearchParams(params).toString();
        return await this.callBackend(`/macro/calendar${query ? '?' + query : ''}`);
    },

    triggerCalendarSync: async function() {
        return await this.callBackend(`/macro/calendar/sync`, { method: 'POST' });
    },

    fetchMacroRegime: async function() {
        return await this.callBackend('/macro/regime');
    },

    fetchCryptoCouncilArguments: async function(symbol = 'BTCUSDT') {
        return await this.callBackend(`/crypto/council/arguments?symbol=${encodeURIComponent(symbol)}`);
    },

    conductCryptoDebate: async function(requestPayload) {
        return await this.callBackend('/crypto/council/debate', {
            method: 'POST',
            body: JSON.stringify(requestPayload)
        });
    },

    fetchCryptoMacroTransmission: async function() {
        return await this.callBackend('/crypto/macro-transmission');
    },

    fetchWithRetry: async function(url, options, maxRetries = 3) {
        let delay = 1000;
        for (let attempt = 0; attempt < maxRetries; attempt++) {
            try {
                const response = await fetch(url, options);
                if (response.ok) return response;
                if (response.status === 429 || response.status >= 500) {
                    await new Promise(r => setTimeout(r, delay));
                    delay *= 2;
                    continue;
                }
                return response;
            } catch (err) {
                if (attempt === maxRetries - 1) throw err;
                await new Promise(r => setTimeout(r, delay));
                delay *= 2;
            }
        }
        return fetch(url, options);
    },

    callGeminiWithFallback: async function(payloadBuilder) {
        const apiKey = window.TerminalState.apiKey.trim();
        let lastError = null;

        for (const model of this.TEXT_MODELS) {
            try {
                const apiUrl = `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${apiKey}`;
                const payload = payloadBuilder(model);
                
                const response = await this.fetchWithRetry(apiUrl, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(payload)
                });

                if (response.ok) {
                    const data = await response.json();
                    return { data, modelUsed: model };
                } else {
                    const errBody = await response.text();
                    lastError = new Error(`Model ${model} gagal (${response.status}): ${errBody.substring(0, 150)}`);
                }
            } catch (err) {
                lastError = err;
            }
        }
        throw lastError || new Error("Semua model Gemini gagal dihubungi.");
    },

    // 1. Google Search Grounding
    scanLiveWebNews: async function(query) {
        if (!this.hasValidKey()) {
            await new Promise(r => setTimeout(r, 1200));
            return {
                text: `[MODE SIMULASI INTELIJEN WEB]\nKatalis: ${query}\nJadwal Terpantau: Sesi New York Mendatang (20:30 WIB)\nData Sebelumnya: 3.4%\nKonsensus Analis Wall Street: 3.6%\nSentimen: Pasar memproyeksikan kenaikan volatilitas tinggi dengan bias korektif pada indeks Dolar (DXY).`,
                sources: [
                    { title: "Bloomberg Macro Calendar (Simulasi)", uri: "https://bloomberg.com" },
                    { title: "Reuters Global Economics Desk", uri: "https://reuters.com" }
                ],
                isSimulation: true
            };
        }

        const systemPrompt = `Anda adalah Institutional Macro Data Intelligence Officer.
Tugas Anda adalah menelusuri data ekonomi dan kalender berita terkini di web menggunakan Google Search.
Ekstrak secara presisi:
1. Nama Katalis Berita Resmi
2. Jadwal / Jam Rilis Pasti
3. Angka Previous (Data Sebelumnya)
4. Angka Consensus / Ekspektasi Pasar Terkini
5. Dampak Singkat ke Dolar AS (DXY) & Emas (XAU/USD).
Sajikan ringkasan singkat dalam bahasa Indonesia profesional.`;

        const { data } = await this.callGeminiWithFallback(() => ({
            contents: [{ parts: [{ text: `Cari informasi rilis data ekonomi terkini di web untuk: ${query}. Berikan data consensus, previous, jadwal rilis, dan proyeksi dampaknya.` }] }],
            tools: [{ "google_search": {} }],
            systemInstruction: { parts: [{ text: systemPrompt }] }
        }));

        const candidate = data.candidates?.[0];
        const resText = candidate?.content?.parts?.[0]?.text;
        let sources = [];

        if (candidate?.groundingMetadata?.groundingAttributions) {
            sources = candidate.groundingMetadata.groundingAttributions
                .map(attr => ({ uri: attr.web?.uri, title: attr.web?.title }))
                .filter(src => src.uri && src.title);
        }

        return { text: resText, sources, isSimulation: false };
    },

    // 2. Structured JSON What-If Matrix
    generateWhatIfMatrix: async function(catalyst, prev, cons) {
        // Priority 1: FastAPI Backend Port 8045
        if (window.TerminalState?.useBackendApi !== false) {
            try {
                const res = await this.callBackend('/macro/council/what-if', {
                    method: 'POST',
                    body: JSON.stringify({
                        catalyst: catalyst || "US Economic Catalyst",
                        previous_data: prev || "-",
                        consensus_data: cons || "-"
                    }),
                    timeout: 8000
                });
                if (res && res.scenarios && Array.isArray(res.scenarios)) {
                    const mapped = res.scenarios.map(s => ({
                        tier: s.tier_name || s.scenario_id,
                        title: s.condition || s.tier_name,
                        bias: s.bias,
                        pipsImpact: s.expected_move_pips,
                        marketDynamics: s.macro_rationale,
                        smcPlaybook: s.tactical_playbook
                    }));
                    return { matrix: mapped, isSimulation: false, source: 'backend' };
                }
            } catch (err) {
                console.warn("FastAPI backend what-if failed, falling back to Gemini/Mock:", err);
            }
        }

        if (!this.hasValidKey()) {
            await new Promise(r => setTimeout(r, 900));
            return {
                matrix: window.MockDataEngine.generateWhatIfMatrix(catalyst, prev, cons),
                isSimulation: true
            };
        }

        const prompt = `Anda adalah Kepala Ahli Kuantitatif & Volatilitas Pasar Modal (Quant Desk) di bawah bimbingan Grand Master Vance (50-Yr Veteran Macro-Micro Trader).
Susun matriks skenario reaksi pasar 3-tier untuk rilis data: ${catalyst} (Previous: ${prev}, Consensus: ${cons}) pada instrumen XAU/USD.
ATURAN KETAT: DILARANG MENCANTUMKAN HARGA NOMINAL DOLAR SPESIFIK ($2,300, dll). Gunakan Pips (misal: 150 - 300 Pips) dan struktur SMC (Order Block, FVG, High/Low sweep).

Kembalikan respon JSON dengan 3 skenario:
1. Hawkish / Hot Surprise (Actual > Consensus)
2. In-Line / Choppy (Actual ≈ Consensus)
3. Dovish / Cool Miss (Actual < Consensus)`;

        const { data } = await this.callGeminiWithFallback(() => ({
            contents: [{ parts: [{ text: prompt }] }],
            generationConfig: {
                responseMimeType: "application/json",
                responseSchema: {
                    type: "ARRAY",
                    items: {
                        type: "OBJECT",
                        properties: {
                            "tier": { "type": "STRING" },
                            "title": { "type": "STRING" },
                            "bias": { "type": "STRING" },
                            "pipsImpact": { "type": "STRING" },
                            "marketDynamics": { "type": "STRING" },
                            "smcPlaybook": { "type": "STRING" }
                        },
                        "propertyOrdering": ["tier", "title", "bias", "pipsImpact", "marketDynamics", "smcPlaybook"]
                    }
                }
            }
        }));

        const jsonText = data.candidates?.[0]?.content?.parts?.[0]?.text;
        return {
            matrix: JSON.parse(jsonText),
            isSimulation: false
        };
    },

    // 3. Single Partial Analysis for Vault Item
    analyzeSingleVaultItem: async function(item) {
        if (!this.hasValidKey()) {
            await new Promise(r => setTimeout(r, 500));
            const isHawkish = item.scenario.toLowerCase().includes('hawkish') || item.name.toLowerCase().includes('ppi');
            return {
                bias: isHawkish ? "BEARISH" : "BULLISH",
                pipsImpact: "140 - 240 Pips",
                summary: `Data ${item.name} menunjukkan tekanan ${isHawkish ? 'pengetatan moneter' : 'pelonggaran pasar'} dengan ekspektasi volatilitas kuat di sesi awal rilis.`,
                fedFocus: `Komite FOMC memantau persistensi angka terhadap target inflasi 2%.`
            };
        }

        const prompt = `Bertindaklah sebagai Senior Macro Specialist untuk instrumen XAU/USD.
Lakukan ANALISIS PARSIAL TUNGGAL untuk 1 data berita ini:
- Nama Katalis: ${item.name} (${item.time})
- Bobot Tingkat Pengaruh: ${item.tier}
- Previous: ${item.prev} | Consensus: ${item.cons}
- Skenario Trader: ${item.scenario}

ATURAN KETAT:
- DILARANG MENCANTUMKAN HARGA NOMINAL DOLAR SPESIFIK ($2,300, dll).
- Wajib menggunakan estimasi Pips (misal: 100-200 Pips).
- Tentukan bias mandiri data ini jika rilis melampaui atau sesuai ekspektasi.

Kembalikan respon JSON:
{
  "bias": "BULLISH|BEARISH|CHOPPY",
  "pipsImpact": "Rentang Pips (misal: 130 - 240 Pips)",
  "summary": "Ringkasan analisis mandiri 1-2 kalimat padat",
  "fedFocus": "Fokus penafsiran The Fed terhadap data spesifik ini"
}`;

        const { data } = await this.callGeminiWithFallback(() => ({
            contents: [{ parts: [{ text: prompt }] }],
            generationConfig: { responseMimeType: "application/json" }
        }));

        const jsonText = data.candidates?.[0]?.content?.parts?.[0]?.text;
        return JSON.parse(jsonText);
    },

    // 4. 15 AI Specialist Council Full Debate Engine (With Supreme Dean Vance)
    runCouncilDebate: async function(params) {
        // Priority 1: FastAPI Backend Port 8045
        if (window.TerminalState?.useBackendApi !== false) {
            try {
                const res = await this.callBackend('/macro/council/debate', {
                    method: 'POST',
                    body: JSON.stringify({
                        catalyst: params.catalyst || "US Economic Catalyst",
                        previous_data: params.prev || "-",
                        consensus_data: params.cons || "-",
                        yield_dxy_context: params.yieldDxy || "Tertahan di resistance",
                        geopolitical_context: params.geopolitic || "Tinggi",
                        notes: params.notes || ""
                    }),
                    timeout: 15000
                });
                if (res && res.debate_transcript) {
                    return { reportText: res.debate_transcript, isSimulation: false, source: 'backend' };
                }
            } catch (err) {
                console.warn("FastAPI backend /macro/council/debate failed, falling back to Gemini/Mock:", err);
            }
        }

        if (!this.hasValidKey()) {
            await new Promise(r => setTimeout(r, 1200));
            return {
                reportText: window.MockDataEngine.generateDebateReport(
                    params.catalyst, params.newsTime, params.prev, params.cons,
                    params.yieldDxy, params.geopolitic, params.notes
                ),
                isSimulation: true
            };
        }

        const prompt = `Bertindaklah sebagai 15 AI Trading Council tingkat institusional khusus aset XAU/USD.
Dewan Dipimpin Langsung oleh:
👑 Grand Master Vance: Supreme Dean of Council, pakar analisis makroekonomi & mikroekonomi, ahli analisis fundamental murni, dan trader legendaris berpengalaman 50 tahun di pasar modal global.

Dewan Terdiri Dari 15 Kursi Spesialis:
1. Supreme Dean Vance (Pakar Makro-Mikro, Fundamental Maestro, & 50-Yr Tape Reading Master)
2. Macro Hawk (Yields US Treasury, DXY, & Jalur Suku Bunga)
3. Geopolitical & Safe-Haven Specialist (Ketegangan Regional & Penyangga Emas)
4. Risk & Contrarian Specialist (Liquidity Traps & Stop-Hunt Squeeze)
5. Central Bank & Gold Reserve Specialist (PBoC, BRICS, & Akumulasi Emas Fisik)
6. Technical & Order Flow Specialist (Order Blocks, FVG, Liquidity Sweeps)
7. Quant & Volatility Specialist (VIX & MOVE Index Dynamics)
8. Commodity & Inflation Specialist (Minyak Mentah & TIPS Breakeven)
9. Institutional COT & Flow Specialist (Smart Money & Commercial Hedgers)
10. Global Liquidity Specialist (M2 & Bank Reserves)
11. Behavioral Sentiment Specialist (Retail Long/Short Ratio Contrarian)
12. Cross-News & Historical Data Tracker (Korelasi berantai data kalender ekonomi)
13. Senior Institutional Analyst (Integritas tinggi, analisis fundamental & risiko objektif)
14. Warren Buffett Perspective (Alokasi modal jangka panjang, margin of safety, & nilai intrinsik lindung nilai fiat debasement)
15. Jerome Powell / Fed Chair Perspective (Jalur suku bunga, dot plot, dual mandate)

Data Skenario Berita:
- Katalis Utama: ${params.catalyst} ${params.newsTime ? '(' + params.newsTime + ')' : ''}
- Previous: ${params.prev || 'Tidak ditentukan'} | Consensus: ${params.cons || 'Tidak ditentukan'}
- Actual Status: ${params.act || 'Belum Rilis'}
- Proyeksi Arah Yield & DXY: ${params.yieldDxy}
- Konteks Geopolitik & Safe-Haven: ${params.geopolitic}
- Catatan Tambahan / Konteks Rilis Terkini: ${params.notes || 'Tidak ada'}

ATURAN KETAT INSTITUSIONAL:
- DILARANG MENCANTUMKAN ANGKA HARGA NOMINAL DOLAR SPESIFIK ($2,300, dll).
- WAJIB MENGGUNAKAN ESTIMASI RENTANG DAMPAK DALAM PIPS (misal: 180-320 Pips).
- WAJIB MENYERTAKAN PUTUSAN KHUSUS "SUPREME DEAN RULING: GRAND MASTER VANCE (50-YR VETERAN)" di bagian atas!

Format Markdown Wajib:
# 🏛️ KEPUTUSAN DESK 15 AI TRADING COUNCIL
### 👑 SUPREME DEAN RULING: GRAND MASTER VANCE (50-YR MASTER TRADER & MAKRO-MIKRO MAESTRO)
- Kutipan hikmah pasar 50 tahun terkait data ini.
- Tinjauan Sintesis Makro-Mikro (Suku bunga riil vs Penawaran/Permintaan fisik emas).
- Aturan Emas Eksekusi (Tape Reading Rule).

### 1. Sintesis Strategis 15 AI Council
- Soroti poin krusial dari Agen 2 (Macro Hawk), Agen 5 (Central Bank), Agen 6 (SMC Desk), Agen 12 (Cross-News), dan Agen 15 (Jerome Powell Desk).

### 2. Bias Arah Final & Probabilitas
- Tentukan Bias: (BULLISH, BEARISH, atau NEUTRAL / CHOPPY)
- Tingkat Probabilitas / Confidence: (misal: 78% - 85%)

### 3. Estimasi Dampak Volatilitas (Impact Range Desk)
- Proyeksi Fluktuasi Pergerakan: Estimasi rentang pergerakan dalam Pips (misal: 180 - 320 Pips).
- Dinamika 2-Fase: Fase 1 (Initial Spike / False Liquidity Sweep) vs Fase 2 (Real Directional Expansion).

### 4. Rekomendasi Taktik Eksekusi & Struktur Taktis (Tanpa Angka Dolar)
- **Zona Entry Taktis**: Berdasarkan struktur SMC (rejection wick di Order Block / FVG M15).
- **Trigger Invalidasi / Stop Loss**: Penutupan candle H1 di luar swing low/high pre-news.
- **Target Likuiditas**: Target pool likuiditas BSL/SSL terdekat.`;

        const { data } = await this.callGeminiWithFallback(() => ({
            contents: [{ parts: [{ text: prompt }] }]
        }));

        const reportText = data?.candidates?.[0]?.content?.parts?.[0]?.text;
        return { reportText, isSimulation: false };
    },

    // 5. Multi-News Cascade Confluence Debate
    runCascadeDebate: async function(vaultItems, yieldDxy, geopolitic, notes) {
        // Priority 1: FastAPI Backend Port 8045
        if (window.TerminalState?.useBackendApi !== false) {
            try {
                const res = await this.callBackend('/macro/council/cascade', {
                    method: 'POST',
                    body: JSON.stringify({
                        cluster_items: vaultItems || [],
                        yield_dxy_context: yieldDxy || "Neutral",
                        geopolitical_context: geopolitic || "Normal",
                        notes: notes || ""
                    }),
                    timeout: 15000
                });
                if (res && res.arbitration_report) {
                    return { reportText: res.arbitration_report, isSimulation: false, source: 'backend' };
                }
            } catch (err) {
                console.warn("FastAPI backend /macro/council/cascade failed, falling back to Gemini/Mock:", err);
            }
        }

        if (!this.hasValidKey()) {
            await new Promise(r => setTimeout(r, 1200));
            return {
                reportText: window.MockDataEngine.generateMultiNewsDebate(vaultItems, yieldDxy, geopolitic, notes),
                isSimulation: true
            };
        }

        const vaultBriefing = vaultItems.map((item, i) => `
BERITA #${i + 1}: ${item.name} (${item.time})
- Bobot Tingkat Pengaruh: ${item.tier}
- Data: Previous: ${item.prev} | Consensus: ${item.cons}
- Keputusan Mandiri yang Ditampung: Bias ${item.verdict?.bias || 'N/A'}, Est Impact: ${item.verdict?.pipsImpact || 'N/A'}
- Intisari Mandiri: ${item.verdict?.summary || 'N/A'}
- Kunci Fed: ${item.verdict?.fedFocus || 'N/A'}
`).join('\n');

        const prompt = `Bertindaklah sebagai 15 AI Trading Council tingkat institusional khusus instrumen XAU/USD (Spot Gold) dipimpin oleh Supreme Dean Vance (50-Yr Master Trader).
KASUS KHUSUS: RILIS BANYAK BERITA EKONOMI HIGH-IMPACT SECARA BERSAMAAN (SIMULTANEOUS MULTI-NEWS).

SISTEM SUDAH MENGANALISIS DAN MENAMPUNG KEPUTUSAN TIAP BERITA SEBAGAI BERIKUT:
${vaultBriefing}

KONDISI MAKRO & ORDER FLOW SAAT RILIS:
- Sentimen Awal Yield US10Y & DXY: ${yieldDxy}
- Konteks Geopolitik & Safe-Haven Demand: ${geopolitic}
- Catatan Tambahan Trader: ${notes || 'Tidak ada catatan'}

TUGAS DEBAT KELANJUTAN 15 AI COUNCIL (TAHAP 2):
Lakukan sintesis mendalam ketika SELURUH BERITA INI SUDAH RILIS SECARA BERSAMAAN.
Wajib sertakan "SUPREME DEAN ARBITRATION: GRAND MASTER VANCE (50-YR VETERAN)" yang menentukan katalis mana yang menang saat terjadi split data!

ATURAN KETAT INSTITUSIONAL:
- DILARANG MENCANTUMKAN HARGA NOMINAL DOLAR SPESIFIK ($2,300, dll).
- WAJIB MENGGUNAKAN ESTIMASI RENTANG PIPS (misal: 180 - 320 Pips).
- WAJIB MENGGUNAKAN STRUKTUR SMC (Order Block, FVG, High/Low sweep, Judas Swing).

FORMAT LAPORAN WAJIB (MARKDOWN):
# ⚡ KEPUTUSAN ARBITRASE 15 AI: SKENARIO KELANJUTAN PASCA SEMUA NEWS RILIS
### 👑 SUPREME DEAN ARBITRATION: GRAND MASTER VANCE (50-YR VETERAN)
- Keputusan hierarki data The Fed: Mengapa satu data mengalahkan data lainnya saat split data terjadi.

### 1. Rekapitulasi & Matriks Benturan Keputusan (The Confluence / Conflict Matrix)
- **Tingkat Divergensi / Split Data:** [DIVERGENSI TINGGI / MODERAT / SEARAH]
- **Katalis Dominan (The Deciding Driver):** Data yang memegang bobot tertinggi institusional.
- **Katalis Sekunder / Kebisingan (The Noise):** Reaksi awal sementara.

### 2. Anatomi 3-Fase Reaksi Pasar Pasca Seluruh Data Beredar
- **Fase 1: Menit 0 - 3 (Algorithmic Shock & False Sweep):** Judas Swing trap zone.
- **Fase 2: Menit 3 - 15 (Liquidity Absorption & Structural Shift):** Penyerapan volume smart money.
- **Fase 3: Menit 15 - 60+ (The True Directional Trend):** Ekspansi tren sejati.

### 3. Putusan Bersih Arah Market (Net Directional Verdict)
- **Net Directional Bias:** (NET BULLISH, NET BEARISH, atau WHIPSAW VOLATILITY CHOP)
- **Tingkat Keyakinan (Confidence):** (misal: 80% - 88%)
- **Estimasi Rentang Volatilitas Bersih:** Estimasi pergerakan bersih dalam Pips (misal: 200 - 350 Pips)

### 4. Playbook Eksekusi Taktis Tanpa Angka Dolar
- **Taktik Masuk Pasar:** Tunggu penyerapan sweep di atas/bawah area struktur M15 pasca rilis menit ke-5.
- **Trigger Invalidasi:** Penutupan candle struktur H1 / breakout FVG acuan.
- **Target Likuiditas:** Target pool likuiditas terdekat.`;

        const { data } = await this.callGeminiWithFallback(() => ({
            contents: [{ parts: [{ text: prompt }] }]
        }));

        const reportText = data?.candidates?.[0]?.content?.parts?.[0]?.text;
        return { reportText, isSimulation: false };
    },

    // 6. Gemini 2.5 Flash TTS Audio Synthesis
    generateSpeechAudio: async function(scriptText) {
        const apiKey = window.TerminalState.apiKey.trim();
        if (!this.hasValidKey()) {
            return { wavBlob: null, useFallback: true };
        }

        const apiUrl = `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent?key=${apiKey}`;
        const payload = {
            contents: [{ parts: [{ text: scriptText }] }],
            generationConfig: {
                responseModalities: ["AUDIO"],
                speechConfig: {
                    voiceConfig: {
                        prebuiltVoiceConfig: { voiceName: "Kore" }
                    }
                }
            }
        };

        const response = await this.fetchWithRetry(apiUrl, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        if (!response.ok) {
            throw new Error(`TTS API gagal (${response.status})`);
        }

        const result = await response.json();
        const part = result?.candidates?.[0]?.content?.parts?.[0];
        const audioData = part?.inlineData?.data;
        const mimeType = part?.inlineData?.mimeType;

        if (audioData && mimeType && mimeType.startsWith("audio/")) {
            const sampleRateMatch = mimeType.match(/rate=(\d+)/);
            const sampleRate = sampleRateMatch ? parseInt(sampleRateMatch[1], 10) : 24000;
            const pcmBuffer = this.base64ToArrayBuffer(audioData);
            const pcm16 = new Int16Array(pcmBuffer);
            const wavBlob = this.pcmToWav(pcm16, sampleRate);
            return { wavBlob, useFallback: false };
        }

        throw new Error("Respon audio tidak valid dari Gemini TTS.");
    },

    base64ToArrayBuffer: function(base64) {
        const binaryString = atob(base64);
        const len = binaryString.length;
        const bytes = new Uint8Array(len);
        for (let i = 0; i < len; i++) {
            bytes[i] = binaryString.charCodeAt(i);
        }
        return bytes.buffer;
    },

    pcmToWav: function(pcm16, sampleRate) {
        const numChannels = 1;
        const bitsPerSample = 16;
        const byteRate = (sampleRate * numChannels * bitsPerSample) / 8;
        const blockAlign = (numChannels * bitsPerSample) / 8;
        const dataSize = pcm16.byteLength;
        const buffer = new ArrayBuffer(44 + dataSize);
        const view = new DataView(buffer);

        function writeString(offset, str) {
            for (let i = 0; i < str.length; i++) {
                view.setUint8(offset + i, str.charCodeAt(i));
            }
        }

        writeString(0, 'RIFF');
        view.setUint32(4, 36 + dataSize, true);
        writeString(8, 'WAVE');
        writeString(12, 'fmt ');
        view.setUint32(16, 16, true);
        view.setUint16(20, 1, true);
        view.setUint16(22, numChannels, true);
        view.setUint32(24, sampleRate, true);
        view.setUint32(28, byteRate, true);
        view.setUint16(32, blockAlign, true);
        view.setUint16(34, bitsPerSample, true);
        writeString(36, 'data');
        view.setUint32(40, dataSize, true);

        const pcmBytes = new Uint8Array(pcm16.buffer, pcm16.byteOffset, pcm16.byteLength);
        new Uint8Array(buffer, 44).set(pcmBytes);

        return new Blob([buffer], { type: 'audio/wav' });
    },

    // 7. Discord Webhook Dispatcher
    sendDiscordWebhook: async function(title, reportText, sourceBadge) {
        const webhookUrl = window.TerminalState.discordWebhook.trim();
        if (!webhookUrl) {
            throw new Error("Discord Webhook URL belum diisi di menu Pengaturan!");
        }

        let embedColor = 16098851; // Gold
        const upper = reportText.toUpperCase();
        if (upper.includes('BULLISH')) embedColor = 5763719; // Emerald Green
        if (upper.includes('BEARISH')) embedColor = 15548997; // Rose Red

        const payload = {
            username: "AI Trading Council Terminal",
            avatar_url: "https://cdn-icons-png.flaticon.com/512/6556/6556219.png",
            embeds: [{
                title: `🏛️ ${title}`,
                description: reportText.substring(0, 4000),
                color: embedColor,
                footer: { text: `AI Trading Council Institutional Terminal • Supreme Dean Vance (50-Yr Master) • ${sourceBadge || 'Gemini Multi-Modal'}` },
                timestamp: new Date().toISOString()
            }]
        };

        const response = await fetch(webhookUrl, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        if (!response.ok) {
            throw new Error(`Gagal mengirim ke Discord (${response.status})`);
        }
        return true;
    },

    // 8. Fetch 15 Individual Agent Arguments Desk
    fetchAgentArguments: async function(params = {}) {
        const catalyst = params.catalyst || 'US High-Impact Catalyst';
        const prev = params.prev || '-';
        const cons = params.cons || '-';
        const yieldDxy = params.yieldDxy || 'Tertahan di Resistance';
        const geopolitic = params.geopolitic || 'Tinggi';

        // Priority 1: FastAPI Backend Port 8045
        if (window.TerminalState?.useBackendApi !== false) {
            try {
                const query = new URLSearchParams({
                    catalyst: catalyst,
                    previous: prev,
                    consensus: cons
                });
                const res = await this.callBackend(`/macro/council/arguments?${query.toString()}`, {
                    method: 'GET',
                    timeout: 8000
                });
                if (res && res.agent_arguments && Array.isArray(res.agent_arguments) && res.agent_arguments.length > 0) {
                    const enriched = res.agent_arguments.map((item, idx) => {
                        const meta = window.SPECIALISTS?.find(s => s.id === item.agent_id) || window.SPECIALISTS?.[idx] || {};
                        return {
                            agentId: item.agent_id || meta.id || (idx + 1),
                            name: item.name || meta.name,
                            role: item.role || meta.role,
                            seatTitle: `Kursi #${item.agent_id || (idx + 1)}`,
                            icon: meta.icon || 'fa-user-tie',
                            color: meta.color || 'text-amber-400',
                            borderColor: (item.agent_id === 1 || meta.id === 1) ? 'border-yellow-500/50' : 'border-slate-800',
                            badgeBg: (item.agent_id === 1 || meta.id === 1) ? 'bg-yellow-500/10 text-yellow-400 border-yellow-500/30' : 'bg-slate-800/80 text-slate-300 border-slate-700',
                            isSupreme: (item.agent_id === 1 || meta.id === 1),
                            bias: (item.bias || 'BULLISH').toUpperCase(),
                            confidence: item.confidence || 85,
                            pipsImpact: item.pips_impact || '+200 s/d +300 Pips',
                            argument: item.argument_text || '',
                            keyMetrics: Array.isArray(item.key_metrics) ? item.key_metrics : ['US10Y Yield', 'DXY Index', 'FVG Zone'],
                            tacticalPlaybook: item.smc_tactics || 'Konfirmasi Market Structure Shift pada timeframe M15 sebelum entri.'
                        };
                    });
                    return { arguments: enriched, isSimulation: false, consensusVote: res.consensus_distribution, source: 'backend' };
                }
            } catch (err) {
                console.warn("FastAPI backend /macro/council/arguments failed, falling back to Gemini/Mock:", err);
            }
        }

        if (!this.hasValidKey()) {
            await new Promise(r => setTimeout(r, 600));
            return {
                arguments: window.MockDataEngine.generateAllAgentArguments(catalyst, prev, cons, yieldDxy, geopolitic),
                isSimulation: true
            };
        }

        // Live Gemini Generation with fallback
        try {
            const prompt = `Anda adalah 15 AI Specialist Trading Council XAU/USD dipimpin oleh Supreme Dean Vance (50-Yr Master Trader).
Susun argumen independen dan mendalam untuk MASING-MASING dari 15 AI Specialist untuk katalis: ${catalyst} (Prev: ${prev}, Cons: ${cons}, Yield: ${yieldDxy}, Geopolitik: ${geopolitic}).

ATURAN KETAT:
- DILARANG MENCANTUMKAN HARGA NOMINAL DOLAR SPESIFIK ($2,300, dll). Gunakan Pips dan struktur SMC.
- Wajib mengembalikan 15 item JSON dalam format array:
[
  {
    "agentId": 1 s/d 15,
    "name": "Nama Spesialis",
    "role": "Peran Spesialis",
    "bias": "BULLISH" | "BEARISH" | "NEUTRAL",
    "confidence": 70 - 96,
    "pipsImpact": "Rentang pips (misal: +240 s/d +350 Pips)",
    "argument": "Argumen institusional 2-3 kalimat padat sesuai sudut pandang spesialis ini",
    "keyMetrics": ["Metrik 1", "Metrik 2", "Metrik 3", "Metrik 4"],
    "tacticalPlaybook": "Aturan eksekusi taktis SMC spesifik"
  }
]`;
            const { data } = await this.callGeminiWithFallback(() => ({
                contents: [{ parts: [{ text: prompt }] }],
                generationConfig: { responseMimeType: "application/json" }
            }));
            const jsonText = data.candidates?.[0]?.content?.parts?.[0]?.text;
            const parsed = JSON.parse(jsonText);
            if (Array.isArray(parsed) && parsed.length >= 10) {
                const enriched = parsed.map((item, idx) => {
                    const meta = window.SPECIALISTS.find(s => s.id === item.agentId) || window.SPECIALISTS[idx] || {};
                    return {
                        agentId: item.agentId || meta.id || (idx + 1),
                        name: item.name || meta.name,
                        role: item.role || meta.role,
                        seatTitle: `Kursi #${item.agentId || (idx + 1)}`,
                        icon: meta.icon || 'fa-user-tie',
                        color: meta.color || 'text-amber-400',
                        borderColor: (item.agentId === 1 || meta.id === 1) ? 'border-yellow-500/50' : 'border-slate-800',
                        badgeBg: (item.agentId === 1 || meta.id === 1) ? 'bg-yellow-500/10 text-yellow-400 border-yellow-500/30' : 'bg-slate-800/80 text-slate-300 border-slate-700',
                        isSupreme: (item.agentId === 1 || meta.id === 1),
                        bias: (item.bias || 'BULLISH').toUpperCase(),
                        confidence: item.confidence || 85,
                        pipsImpact: item.pipsImpact || '+200 s/d +300 Pips',
                        argument: item.argument || '',
                        keyMetrics: Array.isArray(item.keyMetrics) ? item.keyMetrics : ['US10Y Yield', 'DXY Index', 'FVG Zone', 'SMC Liquidity'],
                        tacticalPlaybook: item.tacticalPlaybook || 'Konfirmasi Market Structure Shift pada timeframe M15 sebelum entri.'
                    };
                });
                return { arguments: enriched, isSimulation: false };
            }
        } catch (e) {
            console.warn("Live Gemini agent arguments fallback to MockDataEngine:", e);
        }

        return {
            arguments: window.MockDataEngine.generateAllAgentArguments(catalyst, prev, cons, yieldDxy, geopolitic),
            isSimulation: true
        };
    }
};

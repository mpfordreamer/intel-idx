/**
 * AI TRADING COUNCIL - DEBATE, VAULT & SCENARIO ENGINE
 */

window.CouncilEngine = {
    // 1. Toggle Single vs Multi-News Mode
    setScenarioMode: function(mode) {
        window.TerminalState.scenarioMode = mode;
        const singleContainer = document.getElementById('singleNewsContainer');
        const multiContainer = document.getElementById('multiNewsContainer');
        const singleBtn = document.getElementById('modeBtnSingle');
        const multiBtn = document.getElementById('modeBtnMulti');

        if (mode === 'multi') {
            singleContainer.classList.add('hidden');
            multiContainer.classList.remove('hidden');

            multiBtn.className = 'flex-1 sm:flex-initial px-4 py-2 rounded-xl text-xs font-bold transition flex items-center justify-center space-x-2 bg-cyan-500 text-black shadow-md cursor-pointer';
            singleBtn.className = 'flex-1 sm:flex-initial px-4 py-2 rounded-xl text-xs font-bold transition flex items-center justify-center space-x-2 text-slate-400 hover:text-white hover:bg-slate-900 border border-transparent cursor-pointer';

            if (window.TerminalState.multiNewsItems.length === 0) {
                this.applyMultiNewsCluster('cluster_ppi_retail');
            }
        } else {
            multiContainer.classList.add('hidden');
            singleContainer.classList.remove('hidden');

            singleBtn.className = 'flex-1 sm:flex-initial px-4 py-2 rounded-xl text-xs font-bold transition flex items-center justify-center space-x-2 bg-amber-500 text-black shadow-md cursor-pointer';
            multiBtn.className = 'flex-1 sm:flex-initial px-4 py-2 rounded-xl text-xs font-bold transition flex items-center justify-center space-x-2 text-slate-400 hover:text-white hover:bg-slate-900 border border-transparent cursor-pointer';
        }
    },

    // 2. Apply Single News Preset
    applySinglePreset: function(presetKey) {
        if (presetKey === 'custom') {
            window.UI.showToast('Mode manual murni aktif. Silakan ketik bebas.', 'info');
            return;
        }
        const p = window.NEWS_PRESETS[presetKey];
        if (!p) return;

        document.getElementById('catalyst').value = p.catalyst;
        document.getElementById('newsTime').value = p.time;
        document.getElementById('prevData').value = p.prev;
        document.getElementById('consData').value = p.cons;
        document.getElementById('yieldDxy').value = p.yieldDxy;
        document.getElementById('geopolitic').value = p.geopolitic;
        document.getElementById('notes').value = p.notes;

        window.UI.showToast(`Template [${p.catalyst.split('(')[0].trim()}] diterapkan!`, 'success');
    },

    // 3. Multi-News Item Cluster Management
    applyMultiNewsCluster: function(clusterKey) {
        const cluster = window.MULTI_NEWS_PRESETS[clusterKey];
        if (!cluster) return;
        window.TerminalState.multiNewsItems = JSON.parse(JSON.stringify(cluster));
        
        this.syncVaultWithItems();
        this.renderMultiNewsInputs();
        this.renderNewsVault();
        window.UI.showToast(`Klaster [${cluster[0].name.split('(')[0].trim()}] diterapkan!`, 'success');
    },

    syncVaultWithItems: function() {
        window.TerminalState.newsVault = window.TerminalState.multiNewsItems.map((item, idx) => {
            const existing = window.TerminalState.newsVault[idx];
            if (existing && existing.name === item.name && existing.verdict) {
                return { ...item, verdict: existing.verdict, status: 'analyzed' };
            }
            return { ...item, verdict: null, status: 'pending' };
        });
        this.updateVaultBadge();
    },

    addMultiNewsItem: function() {
        if (window.TerminalState.multiNewsItems.length >= 4) {
            window.UI.showToast('Maksimal 4 berita simultan untuk analisis presisi!', 'warning');
            return;
        }
        window.TerminalState.multiNewsItems.push({
            name: "Katalis Berita Simultan " + (window.TerminalState.multiNewsItems.length + 1),
            time: "20:30 WIB",
            tier: "TIER 1 (High Impact)",
            prev: "-",
            cons: "-",
            scenario: "Skenario Reaksi Pasar"
        });
        this.syncVaultWithItems();
        this.renderMultiNewsInputs();
        this.renderNewsVault();
    },

    removeMultiNewsItem: function(index) {
        if (window.TerminalState.multiNewsItems.length <= 1) {
            window.UI.showToast('Minimal 1 berita diperlukan dalam klaster!', 'warning');
            return;
        }
        window.TerminalState.multiNewsItems.splice(index, 1);
        this.syncVaultWithItems();
        this.renderMultiNewsInputs();
        this.renderNewsVault();
    },

    updateMultiNewsField: function(idx, field, value) {
        if (window.TerminalState.multiNewsItems[idx]) {
            window.TerminalState.multiNewsItems[idx][field] = value;
            this.syncVaultWithItems();
            this.renderNewsVault();
        }
    },

    renderMultiNewsInputs: function() {
        const container = document.getElementById('multiNewsItemsList');
        if (!container) return;

        container.innerHTML = window.TerminalState.multiNewsItems.map((item, idx) => `
            <div class="bg-slate-950 p-4 rounded-xl border border-slate-800 space-y-3 relative group">
                <div class="flex items-center justify-between">
                    <div class="flex items-center space-x-2">
                        <span class="w-6 h-6 rounded-lg bg-cyan-500/20 text-cyan-300 border border-cyan-500/30 flex items-center justify-center text-xs font-bold font-mono">
                            #${idx + 1}
                        </span>
                        <span class="text-xs font-bold text-white">Data Simultan #${idx + 1}</span>
                    </div>
                    <div class="flex items-center space-x-2">
                        <select onchange="window.CouncilEngine.updateMultiNewsField(${idx}, 'tier', this.value)" class="bg-slate-900 border border-slate-700 text-cyan-300 text-[10px] rounded px-2 py-1 focus:outline-none">
                            <option value="TIER 1 PRIMARY (Prioritas Tertinggi The Fed)" ${item.tier.includes('PRIMARY') ? 'selected' : ''}>Tier 1 Primary (Bobot Tertinggi)</option>
                            <option value="TIER 1 (High Impact Market Mover)" ${(!item.tier.includes('PRIMARY') && item.tier.includes('TIER 1')) ? 'selected' : ''}>Tier 1 High Impact</option>
                            <option value="TIER 2 (Secondary / Macro Filter)" ${item.tier.includes('TIER 2') ? 'selected' : ''}>Tier 2 Secondary</option>
                        </select>
                        <button onclick="window.CouncilEngine.removeMultiNewsItem(${idx})" class="text-slate-500 hover:text-rose-400 p-1 text-xs cursor-pointer" title="Hapus Berita Ini">
                            <i class="fa-solid fa-trash-can"></i>
                        </button>
                    </div>
                </div>

                <div class="grid grid-cols-1 sm:grid-cols-12 gap-2.5">
                    <div class="sm:col-span-6">
                        <label class="block text-[10px] text-slate-400 mb-0.5">Nama Berita / Indikator</label>
                        <input type="text" value="${item.name}" onchange="window.CouncilEngine.updateMultiNewsField(${idx}, 'name', this.value)"
                               placeholder="Nama Berita..." class="w-full bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-cyan-500">
                    </div>

                    <div class="sm:col-span-2">
                        <label class="block text-[10px] text-slate-400 mb-0.5">Jam Rilis</label>
                        <input type="text" value="${item.time}" onchange="window.CouncilEngine.updateMultiNewsField(${idx}, 'time', this.value)"
                               placeholder="20:30 WIB" class="w-full bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-amber-300 font-mono focus:outline-none focus:border-cyan-500">
                    </div>

                    <div class="sm:col-span-2">
                        <label class="block text-[10px] text-slate-400 mb-0.5">Previous</label>
                        <input type="text" value="${item.prev}" onchange="window.CouncilEngine.updateMultiNewsField(${idx}, 'prev', this.value)"
                               placeholder="0.4%" class="w-full bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-cyan-500">
                    </div>

                    <div class="sm:col-span-2">
                        <label class="block text-[10px] text-amber-400 mb-0.5">Consensus</label>
                        <input type="text" value="${item.cons}" onchange="window.CouncilEngine.updateMultiNewsField(${idx}, 'cons', this.value)"
                               placeholder="0.5%" class="w-full bg-slate-900 border border-amber-500/30 rounded-lg px-2.5 py-1.5 text-xs text-amber-300 font-bold focus:outline-none focus:border-cyan-500">
                    </div>
                </div>

                <div>
                    <label class="block text-[10px] text-slate-400 mb-0.5">Ekspektasi / Potensi Skenario Kontradiksi</label>
                    <input type="text" value="${item.scenario || ''}" onchange="window.CouncilEngine.updateMultiNewsField(${idx}, 'scenario', this.value)"
                           placeholder="Misal: Hawkish jika naik melampaui konsensus, atau memicu tekanan inflasi upah..."
                           class="w-full bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-300 focus:outline-none focus:border-cyan-500">
                </div>
            </div>
        `).join('');
    },

    // 4. News Vault Storage
    updateVaultBadge: function() {
        const badge = document.getElementById('vaultCountBadge');
        if (!badge) return;
        const total = window.TerminalState.newsVault.length;
        const done = window.TerminalState.newsVault.filter(v => v.status === 'analyzed').length;
        badge.innerText = `${done}/${total} Teranalisis`;
        if (done === total && total > 0) {
            badge.className = 'text-[9px] bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 px-2 py-0.5 rounded font-mono font-bold';
        } else {
            badge.className = 'text-[9px] bg-cyan-500/20 text-cyan-300 border border-cyan-500/30 px-2 py-0.5 rounded font-mono font-bold';
        }
    },

    renderNewsVault: function() {
        const container = document.getElementById('newsVaultGrid');
        if (!container) return;

        if (!window.TerminalState.newsVault || window.TerminalState.newsVault.length === 0) {
            container.innerHTML = `<div class="col-span-full py-8 text-center text-slate-500 text-xs italic">
                Belum ada berita dalam klaster. Pilih klaster preset di Tab 1 untuk memulai.
            </div>`;
            this.updateVaultBadge();
            return;
        }

        container.innerHTML = window.TerminalState.newsVault.map((item, idx) => {
            const isAnalyzed = item.status === 'analyzed' && item.verdict;
            const v = item.verdict || {};

            let badgeColor = 'bg-slate-800 text-slate-400 border-slate-700';
            if (isAnalyzed) {
                if (v.bias === 'BULLISH') badgeColor = 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40';
                else if (v.bias === 'BEARISH') badgeColor = 'bg-rose-500/20 text-rose-300 border-rose-500/40';
                else badgeColor = 'bg-amber-500/20 text-amber-300 border-amber-500/40';
            }

            return `
            <div class="bg-slate-950 p-4 rounded-xl border ${isAnalyzed ? 'border-cyan-500/40' : 'border-slate-800'} space-y-3 flex flex-col justify-between relative">
                <div class="space-y-2">
                    <div class="flex items-center justify-between">
                        <span class="text-[10px] font-bold px-2 py-0.5 rounded border ${badgeColor} font-mono">
                            ${isAnalyzed ? v.bias : 'MENUNGGU ANALISIS'}
                        </span>
                        <span class="text-[10px] text-amber-400 font-mono">${item.time}</span>
                    </div>

                    <div>
                        <h4 class="text-xs font-bold text-white">${item.name}</h4>
                        <p class="text-[10px] text-slate-400 mt-0.5">Prev: <span class="text-white">${item.prev}</span> | Cons: <span class="text-amber-400 font-bold">${item.cons}</span></p>
                    </div>

                    ${isAnalyzed ? `
                    <div class="bg-slate-900 p-2.5 rounded-lg border border-slate-800 text-[11px] space-y-1.5 code-font">
                        <div class="flex justify-between items-center text-[10px]">
                            <span class="text-slate-400">Impact Standalone:</span>
                            <span class="text-amber-300 font-bold">${v.pipsImpact || '120-220 Pips'}</span>
                        </div>
                        <p class="text-slate-300 leading-snug">${v.summary}</p>
                        <div class="text-[10px] text-cyan-300/90 italic pt-1 border-t border-slate-800">
                            <strong>Kunci Fed:</strong> ${v.fedFocus}
                        </div>
                    </div>
                    ` : `
                    <div class="bg-slate-900/60 p-3 rounded-lg border border-slate-800/80 text-[11px] text-slate-500 italic">
                        Klik tombol di bawah untuk menganalisis dan menampung keputusan data ini secara parsial...
                    </div>
                    `}
                </div>

                <div class="pt-2">
                    <button onclick="window.CouncilEngine.analyzeSingleNewsVaultItem(${idx})" id="btnAnalyzeVault-${idx}" class="w-full py-2 bg-slate-900 hover:bg-slate-800 text-cyan-300 hover:text-white border border-slate-700 hover:border-cyan-500/50 text-xs font-bold rounded-lg transition flex items-center justify-center space-x-1.5 cursor-pointer">
                        <i class="fa-solid ${isAnalyzed ? 'fa-arrows-rotate' : 'fa-magnifying-glass'} text-[11px]"></i>
                        <span>${isAnalyzed ? 'Analisis Ulang Berita Ini' : 'Analisis Parsial Berita Ini'}</span>
                    </button>
                </div>
            </div>
            `;
        }).join('');

        this.updateVaultBadge();
    },

    analyzeSingleNewsVaultItem: async function(idx) {
        const item = window.TerminalState.newsVault[idx];
        if (!item) return;

        const btn = document.getElementById(`btnAnalyzeVault-${idx}`);
        if (btn) {
            btn.disabled = true;
            btn.innerHTML = `<i class="fa-solid fa-circle-notch fa-spin text-xs"></i> <span>Menganalisis...</span>`;
        }

        try {
            const verdict = await window.ApiClient.analyzeSingleVaultItem(item);
            window.TerminalState.newsVault[idx].verdict = verdict;
            window.TerminalState.newsVault[idx].status = 'analyzed';
            this.renderNewsVault();
            window.UI.showToast(`Keputusan untuk [${item.name.split('(')[0].trim()}] ditampung!`, 'success');
        } catch (err) {
            window.UI.showToast(`Gagal analisis: ${err.message}`, 'error');
        } finally {
            if (btn) btn.disabled = false;
        }
    },

    analyzeAllNewsIndividually: async function() {
        if (window.TerminalState.isGenerating) return;
        if (!window.TerminalState.newsVault || window.TerminalState.newsVault.length === 0) {
            window.UI.showToast('Belum ada berita simultan dalam klaster!', 'warning');
            return;
        }

        window.TerminalState.isGenerating = true;
        const btn = document.getElementById('btnAnalyzeAllIndividual');
        const icon = document.getElementById('analyzeAllIcon');
        const text = document.getElementById('analyzeAllText');

        btn.disabled = true;
        btn.classList.add('opacity-75', 'cursor-not-allowed');
        icon.className = 'fa-solid fa-circle-notch fa-spin text-base';
        text.innerText = 'MENGANALISIS SEMUA BERITA...';

        window.UI.switchTab('tab-multinews');

        for (let i = 0; i < window.TerminalState.newsVault.length; i++) {
            text.innerText = `MENGANALISIS BERITA ${i + 1} DARI ${window.TerminalState.newsVault.length}...`;
            await this.analyzeSingleNewsVaultItem(i);
        }

        btn.disabled = false;
        btn.classList.remove('opacity-75', 'cursor-not-allowed');
        icon.className = 'fa-solid fa-list-check text-base';
        text.innerText = 'TAHAP 1: ANALISIS & TAMPUNG SETIAP BERITA';
        window.TerminalState.isGenerating = false;

        window.UI.showToast('Semua keputusan berita tersimpan di Vault! Sekarang lanjutkan Tahap 2.', 'success');
    },

    // 5. Cascade Debate (Stage 2)
    runCascadeDebateFromVault: async function() {
        if (window.TerminalState.isGenerating) return;

        if (!window.TerminalState.newsVault || window.TerminalState.newsVault.length === 0) {
            window.UI.showToast('Masukkan berita simultan terlebih dahulu di Tab 1!', 'warning');
            return;
        }

        const unanalyzed = window.TerminalState.newsVault.filter(v => v.status !== 'analyzed' || !v.verdict);
        if (unanalyzed.length > 0) {
            window.UI.showToast(`Menganalisis ${unanalyzed.length} berita yang belum terisi...`, 'info');
            await this.analyzeAllNewsIndividually();
        }

        window.TerminalState.isGenerating = true;
        const btn = document.getElementById('multiRunBtn');
        const btnText = document.getElementById('multiRunText');
        const btnIcon = document.getElementById('multiRunIcon');

        btn.disabled = true;
        btn.classList.add('opacity-75', 'cursor-not-allowed');
        btnIcon.className = 'fa-solid fa-circle-notch fa-spin text-base';
        btnText.innerText = '15 AI SPECIALISTS SEDANG MENSINTESIS DATA...';

        window.UI.switchTab('tab-multinews');

        const yieldDxy = document.getElementById('multiYieldDxy')?.value || "Choppy / Terkompresi Menunggu Rilis";
        const geopolitic = document.getElementById('multiGeopolitic')?.value || "Tinggi";
        const notes = document.getElementById('multiNotes')?.value.trim() || "";

        try {
            const { reportText, isSimulation } = await window.ApiClient.runCascadeDebate(
                window.TerminalState.newsVault, yieldDxy, geopolitic, notes
            );

            window.TerminalState.latestMultiNewsReport = reportText;
            const container = document.getElementById('multiNewsReportContent');
            if (container) {
                container.innerHTML = window.UI.formatMarkdownReport(reportText);
            }

            if (isSimulation) {
                window.UI.showToast('Debat Selesai (Mode Simulasi Institusional)! Masukkan API Key di Settings untuk Live Gemini.', 'info');
            } else {
                window.UI.showToast('Debat Kelanjutan 15 AI Berhasil Selesai!', 'success');
            }
        } catch (err) {
            window.UI.showToast(`Gagal menjalankan debat kelanjutan: ${err.message}`, 'error');
        } finally {
            btn.disabled = false;
            btn.classList.remove('opacity-75', 'cursor-not-allowed');
            btnIcon.className = 'fa-solid fa-scale-balanced text-base';
            btnText.innerText = 'TAHAP 2: DEBAT KELANJUTAN SKENARIO AKHIR';
            window.TerminalState.isGenerating = false;
        }
    },

    // 6. Single News Council Debate
    runSingleDebate: async function() {
        if (window.TerminalState.isGenerating) return;

        const catalyst = document.getElementById('catalyst').value.trim();
        if (!catalyst) {
            window.UI.showToast('Masukkan Nama Catalyst / Berita terlebih dahulu!', 'warning');
            document.getElementById('catalyst').focus();
            return;
        }

        window.TerminalState.isGenerating = true;
        const btn = document.getElementById('runBtn');
        const btnText = document.getElementById('btnText');
        const btnIcon = document.getElementById('btnIcon');

        btn.disabled = true;
        btn.classList.add('opacity-75', 'cursor-not-allowed');
        btnIcon.className = 'fa-solid fa-circle-notch fa-spin text-base';
        btnText.innerText = '15 AI SPECIALISTS SEDANG BERDEBAT...';

        const params = {
            catalyst,
            newsTime: document.getElementById('newsTime').value.trim(),
            prev: document.getElementById('prevData').value.trim(),
            cons: document.getElementById('consData').value.trim(),
            act: document.getElementById('actData').value.trim(),
            yieldDxy: document.getElementById('yieldDxy').value,
            geopolitic: document.getElementById('geopolitic').value,
            notes: document.getElementById('notes').value.trim()
        };

        try {
            const { reportText, isSimulation } = await window.ApiClient.runCouncilDebate(params);
            window.TerminalState.latestReport = reportText;

            const container = document.getElementById('reportContent');
            if (container) {
                container.innerHTML = window.UI.formatMarkdownReport(reportText);
            }

            // Update interactive meters
            window.UI.updateMetersFromReport(reportText);

            // Also synchronize and update all 15 individual agent arguments
            try {
                const argRes = await window.ApiClient.fetchAgentArguments(params);
                window.TerminalState.agentArguments = argRes.arguments;
                this.renderAgentArguments();
                this.updateConsensusSummaryBar();
            } catch (argErr) {
                console.warn("Could not generate individual arguments during debate:", argErr);
            }

            window.UI.switchTab('tab-verdict');

            if (isSimulation) {
                window.UI.showToast('Debat 15 AI selesai (Mode Simulasi). Tambahkan Gemini API Key untuk data live!', 'info');
            } else {
                window.UI.showToast('Debat 15 AI Specialist selesai!', 'success');
            }
        } catch (err) {
            window.UI.showToast(`Gagal menjalankan debat: ${err.message}`, 'error');
        } finally {
            btn.disabled = false;
            btn.classList.remove('opacity-75', 'cursor-not-allowed');
            btnIcon.className = 'fa-solid fa-users-gear text-base';
            btnText.innerText = 'JALANKAN DEBAT 15 AI COUNCIL';
            window.TerminalState.isGenerating = false;
        }
    },

    // 7. Generate What-If Matrix
    generateWhatIfMatrix: async function() {
        const catalyst = document.getElementById('catalyst').value.trim() || 'US High Impact News';
        const prev = document.getElementById('prevData').value.trim() || 'Data Sebelumnya';
        const cons = document.getElementById('consData').value.trim() || 'Konsensus';

        const btn = document.getElementById('whatIfBtn');
        const icon = document.getElementById('whatIfIcon');
        const text = document.getElementById('whatIfText');

        btn.disabled = true;
        icon.className = 'fa-solid fa-circle-notch fa-spin text-base';
        text.innerText = 'MENYUSUN MATRIKS WHAT-IF...';

        try {
            const { matrix, isSimulation } = await window.ApiClient.generateWhatIfMatrix(catalyst, prev, cons);
            window.TerminalState.latestWhatIfMatrix = matrix;
            this.renderWhatIfCards(matrix);
            window.UI.switchTab('tab-whatif');

            if (isSimulation) {
                window.UI.showToast('Matriks What-If disusun (Simulasi Institusional)!', 'info');
            } else {
                window.UI.showToast('Matriks What-If berhasil dibuat via Gemini Structured AI!', 'success');
            }
        } catch (err) {
            window.UI.showToast(`Gagal membuat matriks: ${err.message}`, 'error');
        } finally {
            btn.disabled = false;
            icon.className = 'fa-solid fa-diagram-project text-base';
            text.innerText = 'GENERATE MATRIKS WHAT-IF (JSON AI)';
        }
    },

    renderWhatIfCards: function(matrix) {
        const container = document.getElementById('whatIfCardsContainer');
        if (!container || !Array.isArray(matrix)) return;

        const colorMap = {
            'BEARISH': { border: 'border-rose-500/40', badge: 'bg-rose-500/20 text-rose-300 border-rose-500/30', icon: 'fa-arrow-trend-down text-rose-400' },
            'BULLISH': { border: 'border-emerald-500/40', badge: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30', icon: 'fa-arrow-trend-up text-emerald-400' },
            'CHOPPY': { border: 'border-amber-500/40', badge: 'bg-amber-500/20 text-amber-300 border-amber-500/30', icon: 'fa-arrows-left-right text-amber-400' }
        };

        container.innerHTML = matrix.map(m => {
            const upperBias = (m.bias || '').toUpperCase();
            const style = upperBias.includes('BEARISH') ? colorMap['BEARISH'] : (upperBias.includes('BULLISH') ? colorMap['BULLISH'] : colorMap['CHOPPY']);

            return `
            <div class="glass-panel rounded-2xl p-4 sm:p-5 border ${style.border} flex flex-col justify-between space-y-3 shadow-xl">
                <div>
                    <div class="flex items-center justify-between mb-2">
                        <span class="text-[10px] font-black uppercase tracking-wider px-2 py-0.5 rounded ${style.badge}">
                            ${m.tier || 'SKENARIO'}
                        </span>
                        <i class="fa-solid ${style.icon}"></i>
                    </div>
                    <h3 class="text-sm font-bold text-white mb-1">${m.title}</h3>
                    <div class="inline-block px-2.5 py-1 rounded-lg bg-slate-900 border border-slate-800 text-xs text-amber-400 font-mono font-bold mb-2">
                        <i class="fa-solid fa-arrows-up-down text-[10px] mr-1"></i> ${m.pipsImpact}
                    </div>
                    <p class="text-xs text-slate-300 leading-relaxed mb-3">${m.marketDynamics}</p>
                </div>

                <div class="bg-slate-950 p-3 rounded-xl border border-slate-800/80 text-[11px] space-y-1">
                    <strong class="text-amber-400 block text-xs">SMC Execution Playbook:</strong>
                    <p class="text-slate-400 leading-snug mono-font">${m.smcPlaybook}</p>
                </div>
            </div>`;
        }).join('');
    },

    // 8. Live Google Search Grounding Scanner
    scanLiveWebNews: async function() {
        const query = document.getElementById('webSearchQuery').value.trim();
        if (!query) {
            window.UI.showToast('Masukkan topik atau nama berita yang ingin dicari di web!', 'warning');
            return;
        }

        const btn = document.getElementById('scanNewsBtn');
        const icon = document.getElementById('scanNewsIcon');
        const text = document.getElementById('scanNewsText');
        const resultBox = document.getElementById('groundingResultBox');
        const summaryEl = document.getElementById('groundingSummaryText');
        const sourcesEl = document.getElementById('groundingSourcesContainer');

        btn.disabled = true;
        icon.className = 'fa-solid fa-circle-notch fa-spin text-xs';
        text.innerText = 'Scanning Live Web...';

        try {
            const { text: resText, sources, isSimulation } = await window.ApiClient.scanLiveWebNews(query);
            summaryEl.innerHTML = resText.replace(/\n/g, '<br>');
            
            if (sources && sources.length > 0) {
                sourcesEl.innerHTML = '<strong>Sumber Terverifikasi:</strong> ' + sources.slice(0, 4).map(s => 
                    `<a href="${s.uri}" target="_blank" class="px-2 py-0.5 bg-slate-800 hover:bg-slate-700 text-blue-400 rounded border border-slate-700 underline truncate max-w-[200px] inline-block">${s.title}</a>`
                ).join(' ');
            } else {
                sourcesEl.innerHTML = `<span class="text-slate-500">${isSimulation ? 'Mode simulasi kalender ekonomi aktif.' : 'Pencarian Google Search Grounding selesai.'}</span>`;
            }

            window.TerminalState.scannedWebData = { text: resText, query: query };
            resultBox.classList.remove('hidden');
            window.UI.showToast('Data berita terkini berhasil diekstrak!', 'success');
        } catch (err) {
            window.UI.showToast(`Gagal scan web: ${err.message}`, 'error');
        } finally {
            btn.disabled = false;
            icon.className = 'fa-solid fa-bolt text-xs';
            text.innerText = 'Scan Web Real-Time';
        }
    },

    applyScannedDataToForm: function() {
        if (!window.TerminalState.scannedWebData) return;
        document.getElementById('catalyst').value = window.TerminalState.scannedWebData.query;
        document.getElementById('notes').value = `Data terverifikasi via Google Grounding: ${window.TerminalState.scannedWebData.text.substring(0, 300)}...`;
        window.UI.showToast('Data intelijen web diterapkan ke formulir!', 'success');
    },

    // 9. Spoken Audio Briefing Desk
    generateAudioBriefing: async function() {
        const reportToSpeak = window.TerminalState.latestMultiNewsReport || window.TerminalState.latestReport;
        if (!reportToSpeak) {
            window.UI.showToast('Jalankan Debat AI terlebih dahulu untuk membuat naskah audio!', 'warning');
            window.UI.switchTab('tab-input');
            return;
        }

        window.UI.switchTab('tab-audio');

        const btn = document.getElementById('btnGenAudioVoice');
        const icon = document.getElementById('genAudioIcon');
        const text = document.getElementById('genAudioText');

        btn.disabled = true;
        icon.className = 'fa-solid fa-circle-notch fa-spin text-xs';
        text.innerText = 'Synthesizing Audio...';

        const cleanText = reportToSpeak.replace(/[*#_`]/g, '').replace(/\n+/g, ' ').substring(0, 700);
        const speechScript = `Say in a firm, authoritative institutional market analyst voice: Laporan Keputusan Desk 15 AI Trading Council. ${cleanText}. Sekian ringkasan eksekutif sebelum berita rilis.`;
        document.getElementById('audioScriptText').innerText = speechScript;

        try {
            const { wavBlob, useFallback } = await window.ApiClient.generateSpeechAudio(speechScript);

            if (wavBlob) {
                if (window.TerminalState.audioUrl) URL.revokeObjectURL(window.TerminalState.audioUrl);
                window.TerminalState.audioUrl = URL.createObjectURL(wavBlob);
                window.TerminalState.audioBlob = wavBlob;

                const player = document.getElementById('nativeAudioPlayer');
                player.src = window.TerminalState.audioUrl;
                player.classList.remove('hidden');

                document.getElementById('audioStatusTitle').innerText = "Audio Briefing Siap Didengar";
                document.getElementById('audioStatusSubtitle').innerText = "Disintesis dengan Gemini TTS (Suara Institusional: Kore)";
                document.getElementById('audioPlayPauseBtn').disabled = false;
                document.getElementById('btnDownloadAudio').classList.remove('hidden');

                player.play();
                document.getElementById('playPauseIcon').className = 'fa-solid fa-pause';
                window.UI.showToast('Audio briefing berhasil disintesis!', 'success');
            } else if (useFallback) {
                this.fallbackWebSpeech(speechScript);
                window.UI.showToast('Menggunakan Browser Speech Synthesizer bawaan (Fallback).', 'info');
            }
        } catch (err) {
            window.UI.showToast(`TTS Gemini gagal (${err.message}). Beralih ke suara browser...`, 'info');
            this.fallbackWebSpeech(speechScript);
        } finally {
            btn.disabled = false;
            icon.className = 'fa-solid fa-wand-magic-sparkles text-xs';
            text.innerText = 'Synthesize Gemini Audio';
        }
    },

    toggleAudioPlayback: function() {
        const player = document.getElementById('nativeAudioPlayer');
        const icon = document.getElementById('playPauseIcon');
        if (!player) return;

        if (player.paused) {
            player.play();
            icon.className = 'fa-solid fa-pause';
        } else {
            player.pause();
            icon.className = 'fa-solid fa-play';
        }
    },

    fallbackWebSpeech: function(text) {
        if ('speechSynthesis' in window) {
            window.speechSynthesis.cancel();
            const utter = new SpeechSynthesisUtterance(text.substring(0, 500));
            utter.lang = 'id-ID';
            utter.rate = 1.0;
            window.speechSynthesis.speak(utter);
            document.getElementById('audioStatusTitle').innerText = "Memutar Audio (Browser Speech Engine)";
            document.getElementById('audioStatusSubtitle').innerText = "Voice Fallback Mode Aktif";
        }
    },

    downloadAudioWav: function() {
        if (!window.TerminalState.audioBlob) {
            window.UI.showToast('Belum ada file audio WAV untuk diunduh!', 'warning');
            return;
        }
        const a = document.createElement('a');
        a.href = window.TerminalState.audioUrl;
        a.download = `AI-Council-Briefing-${Date.now()}.wav`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.UI.showToast('Audio briefing diunduh (.wav)!', 'success');
    },

    // =========================================================================
    // 10. MEJA ARGUMEN 15 AI AGENT INDEPENDEN (ARGUMENT DESK)
    // =========================================================================
    currentArgumentFilter: 'all',
    currentArgumentSearch: '',

    initAgentArguments: async function() {
        const catalyst = document.getElementById('catalyst')?.value?.trim() || 'US CPI (Consumer Price Index)';
        const prev = document.getElementById('prevData')?.value?.trim() || '3.4%';
        const cons = document.getElementById('consData')?.value?.trim() || '3.6%';
        const yieldDxy = document.getElementById('yieldDxy')?.value || 'Tertahan di Resistance';
        const geopolitic = document.getElementById('geopolitic')?.value || 'Tinggi';

        if (!window.TerminalState.agentArguments || window.TerminalState.agentArguments.length === 0) {
            window.TerminalState.agentArguments = window.MockDataEngine.generateAllAgentArguments(
                catalyst, prev, cons, yieldDxy, geopolitic
            );
        }
        this.renderAgentArguments();
        this.updateConsensusSummaryBar();

        // Asynchronously check live FastAPI backend for institutional 15 arguments
        try {
            if (window.ApiClient && typeof window.ApiClient.fetchAgentArguments === 'function') {
                const liveRes = await window.ApiClient.fetchAgentArguments({
                    catalyst, prev, cons, yieldDxy, geopolitic
                });
                if (liveRes && liveRes.arguments && liveRes.arguments.length > 0 && liveRes.source === 'backend') {
                    window.TerminalState.agentArguments = liveRes.arguments;
                    this.renderAgentArguments();
                    this.updateConsensusSummaryBar();
                    console.log("[Council] 15 Specialist Arguments loaded live from FastAPI (:8045)");
                }
            }
        } catch (err) {
            console.warn("[Council] Live backend argument sync note:", err.message);
        }
    },

    setArgumentFilter: function(filterType) {
        this.currentArgumentFilter = filterType;
        const buttons = {
            all: document.getElementById('filterBtn-all'),
            bullish: document.getElementById('filterBtn-bullish'),
            bearish: document.getElementById('filterBtn-bearish'),
            neutral: document.getElementById('filterBtn-neutral')
        };

        const activeClasses = {
            all: 'bg-amber-500 text-black border-amber-500 font-bold shadow-md',
            bullish: 'bg-emerald-500 text-black border-emerald-500 font-bold shadow-md',
            bearish: 'bg-rose-500 text-white border-rose-500 font-bold shadow-md',
            neutral: 'bg-amber-400 text-black border-amber-400 font-bold shadow-md'
        };

        const inactiveClass = 'bg-slate-900/80 text-slate-400 hover:text-white hover:bg-slate-800 border-slate-800 font-medium';

        Object.keys(buttons).forEach(k => {
            const btn = buttons[k];
            if (!btn) return;
            if (k === filterType) {
                btn.className = `px-3.5 py-1.5 rounded-xl border text-xs transition flex items-center space-x-1.5 cursor-pointer ${activeClasses[k]}`;
            } else {
                btn.className = `px-3.5 py-1.5 rounded-xl border text-xs transition flex items-center space-x-1.5 cursor-pointer ${inactiveClass}`;
            }
        });

        this.renderAgentArguments();
    },

    searchAgentArguments: function(query) {
        this.currentArgumentSearch = (query || '').toLowerCase().trim();
        this.renderAgentArguments();
    },

    clearArgumentSearch: function() {
        const input = document.getElementById('agentSearchInput');
        if (input) input.value = '';
        this.currentArgumentSearch = '';
        this.renderAgentArguments();
    },

    updateConsensusSummaryBar: function() {
        const args = window.TerminalState.agentArguments || [];
        if (args.length === 0) return;

        let bullCount = 0;
        let bearCount = 0;
        let neutCount = 0;

        args.forEach(a => {
            const b = (a.bias || '').toUpperCase();
            if (b.includes('BULL')) bullCount++;
            else if (b.includes('BEAR')) bearCount++;
            else neutCount++;
        });

        const total = args.length;
        const bullPct = Math.round((bullCount / total) * 100);
        const bearPct = Math.round((bearCount / total) * 100);
        const neutPct = Math.max(0, 100 - bullPct - bearPct);

        // Update counts in filter badges
        const countAll = document.getElementById('count-all');
        const countBullish = document.getElementById('count-bullish');
        const countBearish = document.getElementById('count-bearish');
        const countNeutral = document.getElementById('count-neutral');

        if (countAll) countAll.innerText = total;
        if (countBullish) countBullish.innerText = bullCount;
        if (countBearish) countBearish.innerText = bearCount;
        if (countNeutral) countNeutral.innerText = neutCount;

        // Update Consensus Progress Bar
        const barBull = document.getElementById('consensusBarBullish');
        const barBear = document.getElementById('consensusBarBearish');
        const barNeut = document.getElementById('consensusBarNeutral');

        if (barBull) barBull.style.width = `${bullPct}%`;
        if (barBear) barBear.style.width = `${bearPct}%`;
        if (barNeut) barNeut.style.width = `${neutPct}%`;

        // Update Consensus Badges in Header
        const consensusBadge = document.getElementById('consensusVerdictBadge');
        if (consensusBadge) {
            if (bullCount >= 10) {
                consensusBadge.innerHTML = `<span class="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span><span class="text-emerald-400 font-bold uppercase tracking-wider">KONSENSUS KUAT: BULLISH (${bullCount}/${total} Suara)</span>`;
                consensusBadge.className = "px-3 py-1 bg-emerald-500/10 border border-emerald-500/30 rounded-full text-xs flex items-center space-x-2";
            } else if (bearCount >= 10) {
                consensusBadge.innerHTML = `<span class="w-2 h-2 rounded-full bg-rose-400 animate-pulse"></span><span class="text-rose-400 font-bold uppercase tracking-wider">KONSENSUS KUAT: BEARISH (${bearCount}/${total} Suara)</span>`;
                consensusBadge.className = "px-3 py-1 bg-rose-500/10 border border-rose-500/30 rounded-full text-xs flex items-center space-x-2";
            } else {
                consensusBadge.innerHTML = `<span class="w-2 h-2 rounded-full bg-amber-400 animate-pulse"></span><span class="text-amber-400 font-bold uppercase tracking-wider">KONSENSUS DIVERSIFIKASI: ${bullCount} BULL / ${bearCount} BEAR / ${neutCount} NEUT</span>`;
                consensusBadge.className = "px-3 py-1 bg-amber-500/10 border border-amber-500/30 rounded-full text-xs flex items-center space-x-2";
            }
        }

        const catalystLabel = document.getElementById('argumentActiveCatalyst');
        if (catalystLabel) {
            const curCat = document.getElementById('catalyst')?.value?.trim() || 'US CPI (Consumer Price Index)';
            catalystLabel.innerText = curCat;
        }
    },

    renderAgentArguments: function() {
        const container = document.getElementById('agentArgumentsGrid');
        if (!container) return;

        const allArgs = window.TerminalState.agentArguments || [];
        const filter = this.currentArgumentFilter;
        const search = this.currentArgumentSearch;

        const filtered = allArgs.filter(arg => {
            const bias = (arg.bias || '').toUpperCase();
            if (filter === 'bullish' && !bias.includes('BULL')) return false;
            if (filter === 'bearish' && !bias.includes('BEAR')) return false;
            if (filter === 'neutral' && (bias.includes('BULL') || bias.includes('BEAR'))) return false;

            if (search) {
                const combined = [
                    arg.name || '',
                    arg.role || '',
                    arg.argument || '',
                    (arg.keyMetrics || []).join(' '),
                    arg.tacticalPlaybook || '',
                    arg.pipsImpact || ''
                ].join(' ').toLowerCase();

                if (!combined.includes(search)) return false;
            }

            return true;
        });

        if (filtered.length === 0) {
            container.innerHTML = `
                <div class="col-span-full py-16 text-center bg-slate-900/40 rounded-2xl border border-slate-800">
                    <div class="w-16 h-16 rounded-full bg-slate-800/80 text-slate-500 flex items-center justify-center mx-auto mb-4 text-2xl border border-slate-700">
                        <i class="fa-solid fa-filter-circle-xmark"></i>
                    </div>
                    <h4 class="text-base font-bold text-slate-300">Tidak ada argumen agent yang sesuai</h4>
                    <p class="text-xs text-slate-500 mt-1 max-w-md mx-auto">Coba ubah filter bias atau hapus kata kunci pencarian "${search}".</p>
                    <button onclick="window.CouncilEngine.clearArgumentSearch(); window.CouncilEngine.setArgumentFilter('all');" class="mt-4 px-4 py-2 bg-amber-500 text-black font-bold text-xs rounded-xl hover:bg-amber-400 transition cursor-pointer">
                        Reset Filter & Tampilkan Semua 15 Agent
                    </button>
                </div>
            `;
            return;
        }

        container.innerHTML = filtered.map(arg => {
            const isSupreme = arg.isSupreme || arg.agentId === 1;
            const bias = (arg.bias || 'BULLISH').toUpperCase();

            let biasBadge = '';
            let biasBorder = '';
            let progressBg = '';

            if (bias.includes('BULL')) {
                biasBadge = `<span class="px-2.5 py-1 bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 rounded-lg text-xs font-bold flex items-center space-x-1.5"><i class="fa-solid fa-arrow-trend-up text-emerald-400"></i><span>BULLISH</span></span>`;
                biasBorder = 'border-emerald-500/30 hover:border-emerald-500/60';
                progressBg = 'bg-emerald-400';
            } else if (bias.includes('BEAR')) {
                biasBadge = `<span class="px-2.5 py-1 bg-rose-500/20 text-rose-300 border border-rose-500/40 rounded-lg text-xs font-bold flex items-center space-x-1.5"><i class="fa-solid fa-arrow-trend-down text-rose-400"></i><span>BEARISH</span></span>`;
                biasBorder = 'border-rose-500/30 hover:border-rose-500/60';
                progressBg = 'bg-rose-400';
            } else {
                biasBadge = `<span class="px-2.5 py-1 bg-amber-500/20 text-amber-300 border border-amber-500/40 rounded-lg text-xs font-bold flex items-center space-x-1.5"><i class="fa-solid fa-arrows-left-right text-amber-400"></i><span>NEUTRAL / CHOPPY</span></span>`;
                biasBorder = 'border-amber-500/30 hover:border-amber-500/60';
                progressBg = 'bg-amber-400';
            }

            const metricsHtml = (arg.keyMetrics || []).map(m => `
                <span class="inline-flex items-center space-x-1 px-2.5 py-1 bg-slate-900/90 text-slate-300 border border-slate-700/80 rounded-lg text-[11px] mono-font">
                    <i class="fa-solid fa-circle-check text-[9px] text-amber-400/80"></i>
                    <span>${m}</span>
                </span>
            `).join('');

            return `
                <div class="glass-panel rounded-2xl p-5 sm:p-6 border transition-all duration-300 relative flex flex-col justify-between group ${isSupreme ? 'border-yellow-500/50 bg-gradient-to-br from-[#121008] via-slate-900 to-[#171206] shadow-2xl shadow-yellow-500/10' : biasBorder + ' bg-slate-900/70'}">
                    
                    ${isSupreme ? `
                        <div class="absolute -top-3 left-6 bg-gradient-to-r from-yellow-500 to-amber-600 text-black text-[10px] font-black uppercase tracking-wider px-3 py-1 rounded-full shadow-lg flex items-center space-x-1.5">
                            <i class="fa-solid fa-crown text-black"></i>
                            <span>KURSI #1 • SUPREME COUNCIL BENCHMARK</span>
                        </div>
                    ` : ''}

                    <div>
                        <!-- Header: Agent Identity & Stance -->
                        <div class="flex items-start justify-between gap-3 ${isSupreme ? 'mt-2' : ''} pb-4 border-b border-slate-800/80">
                            <div class="flex items-start space-x-3.5">
                                <div class="w-12 h-12 rounded-xl flex items-center justify-center shrink-0 border shadow-inner ${isSupreme ? 'bg-yellow-500/20 border-yellow-500/40 text-yellow-400 text-xl' : 'bg-slate-800/80 border-slate-700 ' + (arg.color || 'text-amber-400') + ' text-lg'}">
                                    <i class="fa-solid ${arg.icon || 'fa-user-tie'}"></i>
                                </div>
                                <div>
                                    <div class="flex items-center space-x-2">
                                        <span class="text-[10px] mono-font uppercase tracking-wider px-2 py-0.5 rounded border ${isSupreme ? 'bg-yellow-500/10 text-yellow-300 border-yellow-500/30 font-bold' : 'bg-slate-800 text-slate-400 border-slate-700'}">
                                            Kursi #${arg.agentId}
                                        </span>
                                        <span class="text-xs text-slate-400 mono-font">${arg.pipsImpact || ''}</span>
                                    </div>
                                    <h3 class="text-base sm:text-lg font-bold text-white mt-1 group-hover:text-amber-300 transition">
                                        ${arg.name}
                                    </h3>
                                    <p class="text-xs text-slate-400">${arg.role}</p>
                                </div>
                            </div>
                            <div class="shrink-0 flex flex-col items-end space-y-1.5">
                                ${biasBadge}
                                <button onclick="window.CouncilEngine.copyAgentArgument(${arg.agentId})" class="text-[10px] text-slate-400 hover:text-white flex items-center space-x-1 px-2 py-1 bg-slate-800/60 hover:bg-slate-800 rounded border border-slate-700/60 transition cursor-pointer" title="Salin argumen ini">
                                    <i class="fa-regular fa-copy"></i>
                                    <span>Salin</span>
                                </button>
                            </div>
                        </div>

                        <!-- Confidence Meter Bar -->
                        <div class="py-3 border-b border-slate-800/60">
                            <div class="flex justify-between items-center text-xs mb-1.5">
                                <span class="text-slate-400 font-medium flex items-center space-x-1.5">
                                    <i class="fa-solid fa-gauge-high text-slate-500 text-[10px]"></i>
                                    <span>Tingkat Keyakinan (Conviction Level):</span>
                                </span>
                                <span class="font-bold text-white mono-font">${arg.confidence || 85}%</span>
                            </div>
                            <div class="w-full bg-slate-800/80 h-2 rounded-full overflow-hidden border border-slate-700/60">
                                <div class="${progressBg} h-full rounded-full transition-all duration-700" style="width: ${arg.confidence || 85}%;"></div>
                            </div>
                        </div>

                        <!-- In-Depth Argument Narrative -->
                        <div class="py-4">
                            <h4 class="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2 flex items-center space-x-1.5">
                                <i class="fa-solid fa-comment-dots text-amber-400"></i>
                                <span>Argumen Spesifik Dari Perspektif Desk:</span>
                            </h4>
                            <div class="text-xs sm:text-sm text-slate-200 leading-relaxed space-y-2 bg-slate-950/40 p-4 rounded-xl border border-slate-800/80">
                                <p>${arg.argument}</p>
                            </div>
                        </div>

                        <!-- Key Metrics Watched -->
                        <div class="pb-4">
                            <h4 class="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2 flex items-center space-x-1.5">
                                <i class="fa-solid fa-chart-line text-blue-400"></i>
                                <span>Metrik Pasar & Indikator Kunci yang Dipantau:</span>
                            </h4>
                            <div class="flex flex-wrap gap-1.5">
                                ${metricsHtml}
                            </div>
                        </div>
                    </div>

                    <!-- Tactical SMC Playbook / Execution Rule Footer -->
                    <div class="pt-3 border-t border-slate-800/80 mt-2 bg-slate-950/60 -mx-5 -mb-5 sm:-mx-6 sm:-mb-6 p-4 rounded-b-2xl border-t border-slate-800">
                        <div class="flex items-start space-x-2.5">
                            <div class="w-6 h-6 rounded bg-amber-500/10 text-amber-400 border border-amber-500/20 flex items-center justify-center shrink-0 mt-0.5 text-xs">
                                <i class="fa-solid fa-chess-knight"></i>
                            </div>
                            <div>
                                <span class="text-[10px] font-bold text-amber-400 uppercase tracking-wider block">Playbook Eksekusi Taktis Desk:</span>
                                <p class="text-xs text-slate-300 mt-0.5 leading-snug">${arg.tacticalPlaybook}</p>
                            </div>
                        </div>
                    </div>
                </div>
            `;
        }).join('');
    },

    refreshAgentArguments: async function() {
        const btn = document.getElementById('btnRefreshArguments');
        const icon = document.getElementById('refreshArgumentsIcon');
        const text = document.getElementById('refreshArgumentsText');

        if (btn) {
            btn.disabled = true;
            if (icon) icon.className = 'fa-solid fa-circle-notch fa-spin text-xs';
            if (text) text.innerText = 'Mensintesis Suara 15 Agent...';
        }

        const catalyst = document.getElementById('catalyst')?.value?.trim() || 'US High-Impact Release';
        const prev = document.getElementById('prevData')?.value?.trim() || '-';
        const cons = document.getElementById('consData')?.value?.trim() || '-';
        const yieldDxy = document.getElementById('yieldDxy')?.value || 'Tertahan di Resistance';
        const geopolitic = document.getElementById('geopolitic')?.value || 'Tinggi';

        try {
            const res = await window.ApiClient.fetchAgentArguments({
                catalyst, prev, cons, yieldDxy, geopolitic
            });
            window.TerminalState.agentArguments = res.arguments;
            this.renderAgentArguments();
            this.updateConsensusSummaryBar();

            if (res.isSimulation) {
                window.UI.showToast('15 Argumen diperbarui (Mode Institusional Simulasi)! Masukkan Gemini Key di Settings untuk live sintesis.', 'info');
            } else {
                window.UI.showToast('15 Argumen Spesialis berhasil disintesis via Gemini AI!', 'success');
            }
        } catch (err) {
            window.UI.showToast(`Gagal memperbarui argumen: ${err.message}`, 'error');
        } finally {
            if (btn) {
                btn.disabled = false;
                if (icon) icon.className = 'fa-solid fa-rotate text-xs';
                if (text) text.innerText = 'Sintesis Ulang Suara 15 Agent';
            }
        }
    },

    copyAgentArgument: function(agentId) {
        const arg = (window.TerminalState.agentArguments || []).find(a => a.agentId === agentId);
        if (!arg) return;

        const textToCopy = `[AI Trading Council] ${arg.name} (${arg.role})
Stance: ${arg.bias} | Confidence: ${arg.confidence}% | Impact: ${arg.pipsImpact}
Argumen:
${arg.argument}

Metrik Kunci: ${(arg.keyMetrics || []).join(', ')}
Playbook Taktis: ${arg.tacticalPlaybook}`;

        navigator.clipboard.writeText(textToCopy).then(() => {
            window.UI.showToast(`Argumen dari [${arg.name}] berhasil disalin ke clipboard!`, 'success');
        }).catch(() => {
            window.UI.showToast('Gagal menyalin ke clipboard.', 'error');
        });
    }
};


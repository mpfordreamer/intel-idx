/**
 * AI TRADING COUNCIL - TRADINGVIEW-STYLE ECONOMIC CALENDAR CONTROLLER
 * Full 1-Year Coverage (Past, Today: 1 Nov 2026, Upcoming)
 */

window.CalendarController = {
    // Current Anchor Date: 2026-11-01 (Sunday)
    currentAnchorDate: new Date("2026-11-01T00:00:00Z"),
    selectedDateFilter: null, // null means entire week, or 'YYYY-MM-DD'
    activeCategory: 'Ekonomi', // 'Ekonomi' | 'Perolehan' | 'Dividen' | 'IPO'
    activeImpactFilter: 'all', // 'all' | '3' | '2' | '1'
    activeCountryFilter: 'all', // 'all' | 'USD' | 'EUR' | 'GBP' | etc.
    activeTimeframeFilter: 'all', // 'all' | 'today' | 'upcoming' | 'past'
    searchQuery: '',
    backendEvents: null,

    init: function() {
        this.renderCalendar();
        this.loadBackendCalendar();
    },

    loadBackendCalendar: async function() {
        try {
            if (window.ApiClient && typeof window.ApiClient.fetchCalendarEvents === 'function') {
                const res = await window.ApiClient.fetchCalendarEvents({ limit: 300 });
                if (res && res.data && Array.isArray(res.data) && res.data.length > 0) {
                    this.backendEvents = res.data.map(item => ({
                        id: item.event_hash || item.id || `ev-${Math.random()}`,
                        date: item.date || item.publication_date?.split('T')[0] || "2026-11-01",
                        time: item.time || "20:30 WIB",
                        country: item.country || "USD",
                        impact: item.impact || 3,
                        title: item.title || item.event_name || "Economic Release",
                        actual: item.actual || item.actual_value || "-",
                        previous: item.previous || item.previous_value || "-",
                        consensus: item.consensus || item.forecast_value || "-",
                        tier: item.tier || "TIER 1 (High Impact)",
                        currency: item.country || "USD"
                    }));
                    this.renderCalendar();
                    console.log(`[Calendar] Loaded ${this.backendEvents.length} events from FastAPI backend.`);
                }
            }
        } catch (e) {
            console.warn("[Calendar] Live backend calendar fetch fallback to local engine:", e);
        }
    },

    syncTradingViewLive: async function() {
        try {
            if (window.UI) window.UI.showToast('Memulai sinkronisasi TradingView dengan backend...', 'info');
            if (window.ApiClient && typeof window.ApiClient.triggerCalendarSync === 'function') {
                const syncRes = await window.ApiClient.triggerCalendarSync();
                if (window.UI) window.UI.showToast(`Sinkronisasi Sukses: ${syncRes.total_events || 0} data kalender diperbarui!`, 'success');
                await this.loadBackendCalendar();
            }
        } catch (e) {
            if (window.UI) window.UI.showToast(`Gagal sinkronisasi backend: ${e.message}`, 'error');
        }
    },

    // Go to "Today" (1 Nov 2026)
    goToToday: function() {
        this.currentAnchorDate = new Date("2026-11-01T00:00:00Z");
        this.selectedDateFilter = "2026-11-01";
        this.activeTimeframeFilter = 'all';
        this.renderCalendar();
        window.UI.showToast('Menampilkan data kalender Hari Ini (1 Nov 2026)', 'info');
    },

    // Navigate Weeks (< >)
    navigateWeek: function(direction) {
        // direction: -1 (prev week) or 1 (next week)
        const newDate = new Date(this.currentAnchorDate);
        newDate.setUTCDate(newDate.getUTCDate() + (direction * 7));
        this.currentAnchorDate = newDate;
        this.selectedDateFilter = null; // show whole week
        this.renderCalendar();
    },

    // Jump to specific Month
    jumpToMonth: function(yearMonthStr) {
        // format: "2026-10", "2026-11", etc.
        const [y, m] = yearMonthStr.split('-');
        this.currentAnchorDate = new Date(Date.UTC(parseInt(y), parseInt(m) - 1, 1));
        this.selectedDateFilter = null;
        this.renderCalendar();
    },

    // Select Day in Week Strip
    selectDay: function(dateStr) {
        if (this.selectedDateFilter === dateStr) {
            this.selectedDateFilter = null; // toggle off to show full week
        } else {
            this.selectedDateFilter = dateStr;
        }
        this.renderCalendar();
    },

    // Filter Updates
    setCategory: function(cat) {
        this.activeCategory = cat;
        this.renderCalendar();
    },

    setTimeframe: function(tf) {
        this.activeTimeframeFilter = tf;
        if (tf === 'today') {
            this.currentAnchorDate = new Date("2026-11-01T00:00:00Z");
            this.selectedDateFilter = "2026-11-01";
        } else {
            this.selectedDateFilter = null;
        }
        this.renderCalendar();
    },

    setCountryFilter: function(country) {
        this.activeCountryFilter = country;
        this.renderCalendar();
    },

    setImpactFilter: function(impact) {
        this.activeImpactFilter = impact;
        this.renderCalendar();
    },

    setSearch: function(q) {
        this.searchQuery = q.trim().toLowerCase();
        this.renderCalendar();
    },

    // Helper: Get Monday of the current anchor's week
    getWeekDays: function(anchorDate) {
        const d = new Date(anchorDate);
        const day = d.getUTCDay(); // 0 is Sun, 1 is Mon
        const diff = d.getUTCDate() - day + (day === 0 ? -6 : 1); // adjust when day is sunday
        const monday = new Date(d.setUTCDate(diff));

        const week = [];
        const dayNames = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"];
        const fullDayNames = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"];

        for (let i = 0; i < 7; i++) {
            const current = new Date(monday);
            current.setUTCDate(monday.getUTCDate() + i);
            const dateStr = current.toISOString().split('T')[0];
            const stats = window.CalendarDataEngine.getDayStats(dateStr);

            week.push({
                dateStr: dateStr,
                dayShort: dayNames[i],
                dayFull: fullDayNames[i],
                dayNum: current.getUTCDate(),
                monthShort: this.getMonthShort(current.getUTCMonth()),
                isToday: dateStr === window.CalendarDataEngine.TODAY_STR,
                stats: stats
            });
        }
        return week;
    },

    getMonthShort: function(m) {
        const months = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];
        return months[m] || "";
    },

    getMonthFull: function(m) {
        const months = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"];
        return months[m] || "";
    },

    formatDateHeader: function(dateStr) {
        const d = new Date(dateStr + "T00:00:00Z");
        const days = ["Minggu", "Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"];
        const dayName = days[d.getUTCDay()];
        const dayNum = d.getUTCDate();
        const monthName = this.getMonthFull(d.getUTCMonth());
        const year = d.getUTCFullYear();
        return `${dayName}, ${dayNum} ${monthName} ${year}`;
    },

    // Master Render Method
    renderCalendar: function() {
        const container = document.getElementById('tradingViewCalendarContainer');
        if (!container) return;

        const weekDays = this.getWeekDays(this.currentAnchorDate);
        const firstDay = weekDays[0];
        const lastDay = weekDays[6];
        const weekRangeStr = `${firstDay.dayNum} ${firstDay.monthShort} — ${lastDay.dayNum} ${lastDay.monthShort} ${this.currentAnchorDate.getUTCFullYear()}`;

        // Get and filter all events from FastAPI backend (if connected) or fallback to 1-year calendar engine
        const allEvents = (this.backendEvents && this.backendEvents.length > 0) 
            ? this.backendEvents 
            : window.CalendarDataEngine.generateYearCalendar();
        const todayStr = window.CalendarDataEngine.TODAY_STR;

        const filteredEvents = allEvents.filter(ev => {
            // Category filter
            if (this.activeCategory !== 'Ekonomi') {
                return false; // in this version, corporate earnings/dividends are counted in tabs
            }

            // Timeframe / Date filter
            if (this.selectedDateFilter) {
                if (ev.date !== this.selectedDateFilter) return false;
            } else if (this.activeTimeframeFilter === 'today') {
                if (ev.date !== todayStr) return false;
            } else if (this.activeTimeframeFilter === 'upcoming') {
                if (ev.date < todayStr) return false;
            } else if (this.activeTimeframeFilter === 'past') {
                if (ev.date >= todayStr) return false;
            } else {
                // Default: show within current week range
                if (ev.date < firstDay.dateStr || ev.date > lastDay.dateStr) return false;
            }

            // Country Filter
            if (this.activeCountryFilter !== 'all' && ev.country !== this.activeCountryFilter) {
                return false;
            }

            // Impact Filter
            if (this.activeImpactFilter !== 'all' && ev.impact !== parseInt(this.activeImpactFilter)) {
                return false;
            }

            // Search query
            if (this.searchQuery) {
                const matchTitle = ev.title.toLowerCase().includes(this.searchQuery);
                const matchCountry = ev.country.toLowerCase().includes(this.searchQuery);
                const matchSub = (ev.subCategory || '').toLowerCase().includes(this.searchQuery);
                if (!matchTitle && !matchCountry && !matchSub) return false;
            }

            return true;
        });

        // Group filtered events by date
        const groupedByDate = {};
        filteredEvents.forEach(ev => {
            if (!groupedByDate[ev.date]) groupedByDate[ev.date] = [];
            groupedByDate[ev.date].push(ev);
        });

        // HTML Output Construction
        container.innerHTML = `
            <!-- Top TradingView Navigation Header Bar -->
            <div class="glass-panel p-4 rounded-2xl border border-slate-800 space-y-4 shadow-2xl bg-gradient-to-r from-slate-950 via-slate-900 to-slate-950">
                <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-3 pb-3 border-b border-slate-800">
                    <div class="flex items-center space-x-3">
                        <div class="w-9 h-9 rounded-xl bg-blue-500/20 text-blue-400 border border-blue-500/30 flex items-center justify-center font-bold text-sm">
                            <i class="fa-solid fa-calendar-days"></i>
                        </div>
                        <div>
                            <div class="flex items-center space-x-2">
                                <h3 class="text-base font-bold text-white tracking-tight">Kalender Peristiwa Finansial & Ekonomi</h3>
                                <span class="px-2 py-0.5 text-[9px] font-bold rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 mono-font">FULL 1 TAHUN</span>
                            </div>
                            <p class="text-[11px] text-slate-400">Jadwal rilis makro masa lampau, hari ini, dan masa depan berstandar TradingView</p>
                        </div>
                    </div>

                    <!-- Date Navigation Controls -->
                    <div class="flex items-center space-x-2 flex-wrap gap-y-2">
                        <button onclick="window.CalendarController.syncTradingViewLive()" class="px-3 py-1.5 bg-blue-950/80 hover:bg-blue-900 text-blue-300 border border-blue-500/40 text-xs font-bold rounded-xl transition flex items-center space-x-1.5 cursor-pointer shadow-sm shadow-blue-950/50" title="Sinkronisasi rilis terkini dari TradingView via Backend FastAPI (:8045)">
                            <i class="fa-solid fa-arrows-rotate text-blue-400 text-xs"></i>
                            <span>Sync TradingView</span>
                        </button>

                        <button onclick="window.CalendarController.goToToday()" class="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 hover:border-amber-500/50 text-xs font-bold rounded-xl transition flex items-center space-x-1.5 cursor-pointer">
                            <i class="fa-solid fa-clock-rotate-left text-amber-400 text-xs"></i>
                            <span>Hari Ini</span>
                        </button>

                        <div class="flex items-center bg-slate-950 border border-slate-800 rounded-xl px-1.5 py-1">
                            <button onclick="window.CalendarController.navigateWeek(-1)" class="w-7 h-7 rounded-lg hover:bg-slate-800 text-slate-300 flex items-center justify-center transition cursor-pointer" title="Minggu Sebelumnya">
                                <i class="fa-solid fa-chevron-left text-xs"></i>
                            </button>
                            <span class="px-3 text-xs font-bold text-white mono-font">${weekRangeStr}</span>
                            <button onclick="window.CalendarController.navigateWeek(1)" class="w-7 h-7 rounded-lg hover:bg-slate-800 text-slate-300 flex items-center justify-center transition cursor-pointer" title="Minggu Berikutnya">
                                <i class="fa-solid fa-chevron-right text-xs"></i>
                            </button>
                        </div>

                        <!-- 1-Year Fast Month Jumper -->
                        <select onchange="window.CalendarController.jumpToMonth(this.value)" class="bg-slate-950 border border-slate-700 text-amber-400 text-xs rounded-xl px-3 py-1.5 font-bold focus:outline-none focus:border-amber-500">
                            <option value="2026-01">Januari 2026 (Past)</option>
                            <option value="2026-03">Maret 2026 (Past)</option>
                            <option value="2026-06">Juni 2026 (Past)</option>
                            <option value="2026-09">September 2026 (Past)</option>
                            <option value="2026-10" ${this.currentAnchorDate.getUTCMonth() === 9 ? 'selected' : ''}>Oktober 2026</option>
                            <option value="2026-11" ${this.currentAnchorDate.getUTCMonth() === 10 ? 'selected' : ''}>November 2026 (Aktif)</option>
                            <option value="2026-12" ${this.currentAnchorDate.getUTCMonth() === 11 ? 'selected' : ''}>Desember 2026 (Upcoming)</option>
                            <option value="2027-01">Januari 2027 (Future)</option>
                        </select>
                    </div>
                </div>

                <!-- Weekday Navigator Strip (Sen, Sel, Rab, Kam, Jum, Sab, Min) matching TradingView -->
                <div class="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-7 gap-2">
                    ${weekDays.map(d => {
                        const isSelected = this.selectedDateFilter === d.dateStr;
                        const cardBg = isSelected 
                            ? 'bg-amber-500/20 border-amber-500 shadow-lg shadow-amber-500/10' 
                            : (d.isToday ? 'bg-slate-900 border-blue-500/80' : 'bg-slate-950 hover:bg-slate-900 border-slate-800');
                        
                        return `
                        <div onclick="window.CalendarController.selectDay('${d.dateStr}')" class="rounded-xl border p-2.5 transition cursor-pointer flex flex-col justify-between ${cardBg}">
                            <div class="flex items-center justify-between border-b border-slate-800/80 pb-1.5 mb-1.5">
                                <span class="text-xs font-black ${isSelected ? 'text-amber-400' : (d.isToday ? 'text-blue-400 font-bold' : 'text-slate-200')}">
                                    ${d.dayShort} ${d.dayNum}
                                </span>
                                ${d.isToday ? '<span class="px-1 text-[8px] bg-blue-500 text-white font-bold rounded">HARI INI</span>' : ''}
                            </div>
                            <div class="space-y-1 text-[10px] mono-font">
                                <div class="flex justify-between items-center text-slate-300">
                                    <span>Ekonomi</span>
                                    <span class="font-bold text-amber-400">${d.stats.ekonomi}</span>
                                </div>
                                <div class="flex justify-between items-center text-slate-500">
                                    <span>Perolehan</span>
                                    <span>${d.stats.perolehan}</span>
                                </div>
                                <div class="flex justify-between items-center text-slate-500">
                                    <span>Dividen</span>
                                    <span>${d.stats.dividen}</span>
                                </div>
                                <div class="flex justify-between items-center text-slate-500">
                                    <span>IPO</span>
                                    <span>${d.stats.ipo}</span>
                                </div>
                            </div>
                        </div>
                        `;
                    }).join('')}
                </div>

                <!-- Sub-Navigation Category Pills & Filters -->
                <div class="flex flex-col md:flex-row md:items-center justify-between gap-3 pt-2">
                    <!-- Categories (Ekonomi, Perolehan, Dividen, IPO) -->
                    <div class="flex items-center space-x-1.5 bg-slate-950 p-1 rounded-xl border border-slate-800 text-xs font-bold w-fit">
                        <button onclick="window.CalendarController.setCategory('Ekonomi')" class="px-3.5 py-1.5 rounded-lg transition ${this.activeCategory === 'Ekonomi' ? 'bg-amber-500 text-black shadow-md' : 'text-slate-400 hover:text-white'}">
                            Ekonomi
                        </button>
                        <button onclick="window.CalendarController.setCategory('Perolehan'); window.UI.showToast('Kategori Laba Perusahaan dimuat', 'info');" class="px-3.5 py-1.5 rounded-lg transition ${this.activeCategory === 'Perolehan' ? 'bg-amber-500 text-black shadow-md' : 'text-slate-400 hover:text-white'}">
                            Perolehan
                        </button>
                        <button onclick="window.CalendarController.setCategory('Dividen'); window.UI.showToast('Jadwal Dividen Emiten dimuat', 'info');" class="px-3.5 py-1.5 rounded-lg transition ${this.activeCategory === 'Dividen' ? 'bg-amber-500 text-black shadow-md' : 'text-slate-400 hover:text-white'}">
                            Dividen
                        </button>
                        <button onclick="window.CalendarController.setCategory('IPO'); window.UI.showToast('Jadwal IPO Pasar Modal dimuat', 'info');" class="px-3.5 py-1.5 rounded-lg transition ${this.activeCategory === 'IPO' ? 'bg-amber-500 text-black shadow-md' : 'text-slate-400 hover:text-white'}">
                            IPO
                        </button>
                    </div>

                    <!-- Timeframe Scope Tabs -->
                    <div class="flex items-center space-x-1 text-xs">
                        <button onclick="window.CalendarController.setTimeframe('all')" class="px-2.5 py-1 rounded-lg border ${this.activeTimeframeFilter === 'all' ? 'bg-slate-800 text-amber-400 border-amber-500/40 font-bold' : 'bg-slate-950 text-slate-400 border-slate-800'}">
                            Minggu Ini
                        </button>
                        <button onclick="window.CalendarController.setTimeframe('today')" class="px-2.5 py-1 rounded-lg border ${this.activeTimeframeFilter === 'today' ? 'bg-slate-800 text-blue-400 border-blue-500/40 font-bold' : 'bg-slate-950 text-slate-400 border-slate-800'}">
                            Hari Ini
                        </button>
                        <button onclick="window.CalendarController.setTimeframe('upcoming')" class="px-2.5 py-1 rounded-lg border ${this.activeTimeframeFilter === 'upcoming' ? 'bg-slate-800 text-emerald-400 border-emerald-500/40 font-bold' : 'bg-slate-950 text-slate-400 border-slate-800'}">
                            Akan Datang
                        </button>
                        <button onclick="window.CalendarController.setTimeframe('past')" class="px-2.5 py-1 rounded-lg border ${this.activeTimeframeFilter === 'past' ? 'bg-slate-800 text-purple-400 border-purple-500/40 font-bold' : 'bg-slate-950 text-slate-400 border-slate-800'}">
                            Masa Lampau (Archive)
                        </button>
                    </div>
                </div>

                <!-- Secondary Filter Bar (Currency, Impact, Search) -->
                <div class="grid grid-cols-1 md:grid-cols-12 gap-2.5 pt-1">
                    <div class="md:col-span-3">
                        <select onchange="window.CalendarController.setCountryFilter(this.value)" class="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-amber-500">
                            <option value="all">🌍 Semua Negara / Mata Uang</option>
                            <option value="USD">🇺🇸 USD (Amerika Serikat)</option>
                            <option value="EUR">🇪🇺 EUR (Zona Euro)</option>
                            <option value="DEU">🇩🇪 EUR (Jerman)</option>
                            <option value="GBP">🇬🇧 GBP (Inggris)</option>
                            <option value="JPY">🇯🇵 JPY (Jepang)</option>
                            <option value="CNY">🇨🇳 CNY (Tiongkok)</option>
                            <option value="AUD">🇦🇺 AUD (Australia)</option>
                        </select>
                    </div>

                    <div class="md:col-span-3">
                        <select onchange="window.CalendarController.setImpactFilter(this.value)" class="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-amber-500">
                            <option value="all">⚡ Semua Tingkat Dampak</option>
                            <option value="3">🔴 High Impact (Tier 1 ★★★)</option>
                            <option value="2">🟠 Medium Impact (Tier 2 ★★)</option>
                            <option value="1">🟢 Low Impact (Tier 3 ★)</option>
                        </select>
                    </div>

                    <div class="md:col-span-6">
                        <div class="relative">
                            <i class="fa-solid fa-magnifying-glass absolute left-3.5 top-2.5 text-slate-500 text-xs"></i>
                            <input type="text" placeholder="Cari nama katalis (misal: CPI, NFP, ISM, Suku Bunga, GDP)..."
                                   oninput="window.CalendarController.setSearch(this.value)"
                                   class="w-full bg-slate-950 border border-slate-800 rounded-xl pl-9 pr-3.5 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-amber-500">
                        </div>
                    </div>
                </div>
            </div>

            <!-- Economic Events List Table -->
            <div class="glass-panel rounded-2xl border border-slate-800 overflow-hidden shadow-2xl">
                <!-- Table Header Column Names matching TradingView -->
                <div class="bg-slate-950 border-b border-slate-800/90 px-4 py-2.5 text-[11px] font-bold text-slate-400 grid grid-cols-12 gap-2 uppercase tracking-wider mono-font">
                    <div class="col-span-2 sm:col-span-1">Waktu</div>
                    <div class="col-span-2 sm:col-span-1">Negara</div>
                    <div class="col-span-1 hidden sm:block">Dampak</div>
                    <div class="col-span-6 sm:col-span-5">Peristiwa / Katalis</div>
                    <div class="col-span-2 sm:col-span-1 text-right">Aktual</div>
                    <div class="col-span-2 sm:col-span-1 text-right">Prakiraan</div>
                    <div class="col-span-2 sm:col-span-1 text-right hidden sm:block">Sebelumnya</div>
                    <div class="col-span-1 text-center hidden md:block">Aksi</div>
                </div>

                <!-- Table Rows Body Grouped by Date -->
                <div class="divide-y divide-slate-800/60">
                    ${Object.keys(groupedByDate).length > 0 ? Object.keys(groupedByDate).map(dateKey => `
                        <div class="space-y-0">
                            <!-- Date Header Separator -->
                            <div class="bg-slate-900/90 px-4 py-2 text-xs font-bold text-amber-400 flex items-center justify-between border-y border-slate-800">
                                <div class="flex items-center space-x-2">
                                    <i class="fa-solid fa-calendar-day text-amber-500/80"></i>
                                    <span>${this.formatDateHeader(dateKey)}</span>
                                    ${dateKey === todayStr ? '<span class="px-2 py-0.2 text-[9px] bg-blue-500/20 text-blue-300 border border-blue-500/30 rounded mono-font">HARI INI</span>' : ''}
                                </div>
                                <span class="text-[10px] text-slate-400 mono-font">${groupedByDate[dateKey].length} Peristiwa</span>
                            </div>

                            <!-- List of events for this day -->
                            ${groupedByDate[dateKey].map(ev => {
                                const country = window.CalendarDataEngine.COUNTRIES[ev.country] || { flag: '🌐', code: ev.country };
                                
                                // Impact Bar Indicator (3 bars blue/red style like TradingView)
                                const impactBars = `
                                    <div class="flex items-end space-x-0.5 h-3.5" title="Dampak Tingkat ${ev.impact}">
                                        <div class="w-1 bg-blue-500 rounded-xs h-1.5"></div>
                                        <div class="w-1 ${ev.impact >= 2 ? 'bg-blue-500' : 'bg-slate-700'} rounded-xs h-2.5"></div>
                                        <div class="w-1 ${ev.impact >= 3 ? 'bg-blue-500' : 'bg-slate-700'} rounded-xs h-3.5"></div>
                                    </div>
                                `;

                                // Actual number styling
                                let actualColor = 'text-slate-300';
                                if (ev.actual !== '—') {
                                    actualColor = 'text-emerald-400 font-bold';
                                }

                                return `
                                <div class="px-4 py-3 hover:bg-slate-900/60 transition grid grid-cols-12 gap-2 items-center text-xs">
                                    <!-- Time -->
                                    <div class="col-span-2 sm:col-span-1 text-slate-300 font-mono font-semibold text-[11px]">
                                        ${ev.time}
                                    </div>

                                    <!-- Country / Flag -->
                                    <div class="col-span-2 sm:col-span-1 flex items-center space-x-1.5">
                                        <span class="text-base">${country.flag}</span>
                                        <span class="text-[10px] text-slate-400 mono-font hidden lg:inline">${ev.country}</span>
                                    </div>

                                    <!-- Impact Bars -->
                                    <div class="col-span-1 hidden sm:flex items-center">
                                        ${impactBars}
                                    </div>

                                    <!-- Event Title & Category -->
                                    <div class="col-span-6 sm:col-span-5">
                                        <div class="font-bold text-white leading-tight hover:text-amber-400 transition cursor-pointer" onclick="window.CalendarController.injectToCouncil('${ev.id}')">
                                            ${ev.title}
                                        </div>
                                        <div class="text-[10px] text-slate-400 flex items-center space-x-2 mt-0.5">
                                            <span class="text-cyan-400/90 mono-font">${ev.subCategory || 'Makro'}</span>
                                            ${ev.notes ? `<span>• ${ev.notes.substring(0, 45)}...</span>` : ''}
                                        </div>
                                    </div>

                                    <!-- Actual -->
                                    <div class="col-span-2 sm:col-span-1 text-right mono-font ${actualColor}">
                                        ${ev.actual}
                                    </div>

                                    <!-- Forecast -->
                                    <div class="col-span-2 sm:col-span-1 text-right mono-font text-amber-300 font-medium">
                                        ${ev.forecast}
                                    </div>

                                    <!-- Previous -->
                                    <div class="col-span-2 sm:col-span-1 text-right mono-font text-slate-400 hidden sm:block">
                                        ${ev.previous}
                                    </div>

                                    <!-- Action Button: Send to 15 AI Council -->
                                    <div class="col-span-1 flex items-center justify-center hidden md:flex">
                                        <button onclick="window.CalendarController.injectToCouncil('${ev.id}')" 
                                                class="px-2 py-1 bg-amber-500/20 hover:bg-amber-500 text-amber-300 hover:text-black border border-amber-500/30 rounded-lg text-[10px] font-bold transition flex items-center space-x-1 cursor-pointer"
                                                title="Analisis Katalis Ini dengan 15 AI Council">
                                            <i class="fa-solid fa-bolt text-[9px]"></i>
                                            <span>Analisis</span>
                                        </button>
                                    </div>
                                </div>
                                `;
                            }).join('')}
                        </div>
                    `).join('') : `
                        <div class="py-16 text-center text-slate-500 text-xs italic space-y-2">
                            <i class="fa-solid fa-calendar-xmark text-2xl text-slate-600 block mb-1"></i>
                            <span>Tidak ada jadwal peristiwa rilis yang cocok dengan filter tanggal/kategori ini.</span>
                            <br>
                            <button onclick="window.CalendarController.goToToday()" class="mt-2 px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-amber-400 font-bold rounded-lg border border-slate-700 text-xs transition">
                                Kembali ke Hari Ini (1 Nov 2026)
                            </button>
                        </div>
                    `}
                </div>
            </div>
        `;
    },

    // Inject Calendar item into the 15 AI Council form (Tab 1 & Tab 3)
    injectToCouncil: function(eventId) {
        const events = window.CalendarDataEngine.generateYearCalendar();
        const ev = events.find(e => e.id === eventId);
        if (!ev) return;

        // Switch to single news mode
        window.CouncilEngine.setScenarioMode('single');

        // Populate fields in Tab 1
        const catalystInput = document.getElementById('catalyst');
        const newsTimeInput = document.getElementById('newsTime');
        const prevInput = document.getElementById('prevData');
        const consInput = document.getElementById('consData');
        const actInput = document.getElementById('actData');
        const notesInput = document.getElementById('notes');

        if (catalystInput) catalystInput.value = `${ev.country} - ${ev.title}`;
        if (newsTimeInput) newsTimeInput.value = `${ev.date} ${ev.time} WIB`;
        if (prevInput) prevInput.value = ev.previous || '-';
        if (consInput) consInput.value = ev.forecast || '-';
        if (actInput) actInput.value = ev.actual !== '—' ? ev.actual : 'Belum Rilis (Simulasi Pre-News)';
        if (notesInput) notesInput.value = `Data Kalender Resmi: ${ev.notes || ''} Kategori: ${ev.subCategory || 'Makro'}.`;

        window.UI.switchTab('tab-input');
        window.UI.showToast(`Katalis [${ev.title}] berhasil dimasukkan ke form analisis!`, 'success');
    }
};


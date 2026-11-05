/**
 * AI TRADING COUNCIL - 1-YEAR INSTITUTIONAL ECONOMIC CALENDAR DATA ENGINE
 * Spans Past, Present (Today: 1 Nov 2026), and Upcoming (Full 1-2 Year Continuous Coverage)
 */

window.CalendarDataEngine = {
    // Current Anchor Date for "Today"
    TODAY_STR: "2026-11-01",

    // Supported Countries & Flags
    COUNTRIES: {
        USD: { name: "Amerika Serikat", flag: "🇺🇸", code: "USD" },
        EUR: { name: "Zona Euro", flag: "🇪🇺", code: "EUR" },
        GBP: { name: "Inggris", flag: "🇬🇧", code: "GBP" },
        JPY: { name: "Jepang", flag: "🇯🇵", code: "JPY" },
        CNY: { name: "Tiongkok", flag: "🇨🇳", code: "CNY" },
        AUD: { name: "Australia", flag: "🇦🇺", code: "AUD" },
        CAD: { name: "Kanada", flag: "🇨🇦", code: "CAD" },
        CHF: { name: "Swiss", flag: "🇨🇭", code: "CHF" },
        DEU: { name: "Jerman", flag: "🇩🇪", code: "EUR" }
    },

    // Curated high-fidelity milestone releases (matching TradingView data screenshots)
    CORE_EVENTS: [
        // --- 19 OKTOBER - 25 OKTOBER 2026 (Screenshot 2) ---
        {
            id: "ev-20261022-1",
            date: "2026-10-22",
            time: "19:30",
            country: "USD",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Ketenagakerjaan",
            title: "US Initial Jobless Claims",
            actual: "218K",
            forecast: "223K",
            previous: "220K",
            unit: "K",
            notes: "Klaim tunjangan pengangguran mingguan AS mencerminkan pasar tenaga kerja yang tetap ketat."
        },
        {
            id: "ev-20261023-1",
            date: "2026-10-23",
            time: "07:30",
            country: "JPY",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Inflasi",
            title: "Inflation Rate YoY (Tokyo Core CPI)",
            actual: "2,1%",
            forecast: "—",
            previous: "1,9%",
            unit: "%",
            notes: "Inflasi inti Tokyo tetap di atas target 2% Bank of Japan."
        },
        {
            id: "ev-20261023-2",
            date: "2026-10-23",
            time: "14:00",
            country: "GBP",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Konsumsi",
            title: "UK Retail Sales MoM",
            actual: "-0,4%",
            forecast: "-0,1%",
            previous: "0,7%",
            unit: "%",
            notes: "Penurunan penjualan ritel Inggris mengindikasikan melemahnya daya beli konsumen."
        },
        {
            id: "ev-20261023-3",
            date: "2026-10-23",
            time: "15:30",
            country: "DEU",
            impact: 3,
            category: "Ekonomi",
            subCategory: "PMI",
            title: "S&P Global Germany Manufacturing PMI Flash",
            actual: "53,5",
            forecast: "53,5",
            previous: "52,8",
            unit: "Index",
            notes: "Aktivitas manufaktur Jerman menunjukkan pemulihan di zona ekspansi."
        },
        {
            id: "ev-20261023-4",
            date: "2026-10-23",
            time: "16:30",
            country: "GBP",
            impact: 3,
            category: "Ekonomi",
            subCategory: "PMI",
            title: "S&P Global UK Manufacturing PMI Flash",
            actual: "51,7",
            forecast: "51,7",
            previous: "51,5",
            unit: "Index",
            notes: "Aktivitas pabrik Inggris bertahan di teritori ekspansi."
        },
        {
            id: "ev-20261023-5",
            date: "2026-10-23",
            time: "16:30",
            country: "GBP",
            impact: 3,
            category: "Ekonomi",
            subCategory: "PMI",
            title: "S&P Global UK Services PMI Flash",
            actual: "51,8",
            forecast: "51,8",
            previous: "52,0",
            unit: "Index",
            notes: "Sektor jasa Inggris tetap berada di zona ekspansif moderat."
        },

        // --- 26 OKTOBER - 1 NOVEMBER 2026 (Screenshot 1: Minggu Ini & Hari Ini) ---
        {
            id: "ev-20261028-1",
            date: "2026-10-28",
            time: "19:30",
            country: "USD",
            impact: 3,
            category: "Ekonomi",
            subCategory: "PDB",
            title: "US Advance GDP QoQ",
            actual: "2,8%",
            forecast: "3,0%",
            previous: "3,0%",
            unit: "%",
            notes: "Pertumbuhan ekonomi Amerika Serikat kuartal 3 tetap resilien."
        },
        {
            id: "ev-20261029-1",
            date: "2026-10-29",
            time: "20:30",
            country: "USD",
            impact: 2,
            category: "Ekonomi",
            subCategory: "Ketenagakerjaan",
            title: "US Initial Jobless Claims",
            actual: "216K",
            forecast: "220K",
            previous: "218K",
            unit: "K",
            notes: "Klaim pengangguran mingguan AS."
        },
        {
            id: "ev-20261030-1",
            date: "2026-10-30",
            time: "20:30",
            country: "USD",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Inflasi",
            title: "US Core PCE Price Index MoM",
            actual: "0,2%",
            forecast: "0,3%",
            previous: "0,2%",
            unit: "%",
            notes: "Tolok ukur inflasi favorit The Fed mencatatkan laju moderat sesuai jalur disinflasi."
        },
        {
            id: "ev-20261030-2",
            date: "2026-10-30",
            time: "21:00",
            country: "DEU",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Inflasi",
            title: "Inflation Rate YoY Prel (Jerman)",
            actual: "2,8%",
            forecast: "3,0%",
            previous: "3,3%",
            unit: "%",
            notes: "Laju inflasi Jerman mendingin lebih cepat dari estimasi, memperkuat ekspektasi pemangkasan bunga ECB."
        },
        {
            id: "ev-20261031-1",
            date: "2026-10-31",
            time: "09:30",
            country: "CNY",
            impact: 3,
            category: "Ekonomi",
            subCategory: "PMI",
            title: "NBS Manufacturing PMI (Tiongkok)",
            actual: "49,3",
            forecast: "50,0",
            previous: "50,1",
            unit: "Index",
            notes: "Sektor manufaktur resmi Tiongkok terkontraksi tipis di bawah batas 50."
        },
        {
            id: "ev-20261101-1",
            date: "2026-11-01",
            time: "18:00",
            country: "USD",
            impact: 1,
            category: "Ekonomi",
            subCategory: "Sentimen",
            title: "Total Vehicle Sales (AS)",
            actual: "15,8 M",
            forecast: "15,9 M",
            previous: "15,7 M",
            unit: "M",
            notes: "Data penjualan kendaraan bermotor nasional AS."
        },

        // --- 2 NOVEMBER - 8 NOVEMBER 2026 (Screenshot 3: Minggu Depan / Upcoming) ---
        {
            id: "ev-20261102-1",
            date: "2026-11-02",
            time: "09:45",
            country: "CNY",
            impact: 3,
            category: "Ekonomi",
            subCategory: "PMI",
            title: "RatingDog / Caixin Manufacturing PMI",
            actual: "—",
            forecast: "51,6",
            previous: "52,1",
            unit: "Index",
            notes: "Survei manufaktur swasta Tiongkok fokus pada pabrik berorientasi ekspor."
        },
        {
            id: "ev-20261102-2",
            date: "2026-11-02",
            time: "23:00",
            country: "USD",
            impact: 3,
            category: "Ekonomi",
            subCategory: "PMI",
            title: "ISM Manufacturing PMI (AS)",
            actual: "—",
            forecast: "54,7",
            previous: "54,5",
            unit: "Index",
            notes: "Kesehatan manufaktur AS menjadi indikator awal kekuatan pertumbuhan kuartal 4."
        },
        {
            id: "ev-20261103-1",
            date: "2026-11-03",
            time: "08:00",
            country: "USD",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Geopolitik",
            title: "Midterm Elections (Pemilu Paruh Waktu AS)",
            actual: "—",
            forecast: "—",
            previous: "—",
            unit: "Event",
            notes: "Pemilihan umum politik AS penentu arah kebijakan fiskal dan pagu utang sovereign."
        },
        {
            id: "ev-20261103-2",
            date: "2026-11-03",
            time: "11:30",
            country: "AUD",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Suku Bunga",
            title: "RBA Interest Rate Decision (Australia)",
            actual: "—",
            forecast: "4,85%",
            previous: "4,60%",
            unit: "%",
            notes: "Keputusan suku bunga Reserve Bank of Australia di tengah inflasi jasa yang masih kuat."
        },
        {
            id: "ev-20261103-3",
            date: "2026-11-03",
            time: "23:00",
            country: "USD",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Ketenagakerjaan",
            title: "JOLTs Job Openings (Lowongan Kerja AS)",
            actual: "—",
            forecast: "7,100 M",
            previous: "7,079 M",
            unit: "M",
            notes: "Jumlah lowongan kerja terbuka AS sebagai indikator likuiditas pasar tenaga kerja."
        },
        {
            id: "ev-20261104-1",
            date: "2026-11-04",
            time: "19:15",
            country: "USD",
            impact: 2,
            category: "Ekonomi",
            subCategory: "Ketenagakerjaan",
            title: "ADP Non-Farm Employment Change",
            actual: "—",
            forecast: "+155K",
            previous: "+143K",
            unit: "K",
            notes: "Prospek awal penyerapan tenaga kerja sektor swasta sebelum data resmi NFP."
        },
        {
            id: "ev-20261104-2",
            date: "2026-11-04",
            time: "21:00",
            country: "USD",
            impact: 3,
            category: "Ekonomi",
            subCategory: "PMI",
            title: "ISM Services PMI (Sektor Jasa AS)",
            actual: "—",
            forecast: "53,8",
            previous: "54,9",
            unit: "Index",
            notes: "Sektor jasa merepresentasikan lebih dari 70% PDB Amerika Serikat."
        },
        {
            id: "ev-20261105-1",
            date: "2026-11-05",
            time: "19:00",
            country: "GBP",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Suku Bunga",
            title: "Bank of England (BoE) Interest Rate Decision",
            actual: "—",
            forecast: "4,75%",
            previous: "5,00%",
            unit: "%",
            notes: "Sinyal pemangkasan suku bunga acuan bank sentral Inggris di sesi London."
        },
        {
            id: "ev-20261105-2",
            date: "2026-11-05",
            time: "20:30",
            country: "USD",
            impact: 2,
            category: "Ekonomi",
            subCategory: "Ketenagakerjaan",
            title: "US Initial Jobless Claims",
            actual: "—",
            forecast: "220K",
            previous: "218K",
            unit: "K",
            notes: "Klaim pengangguran mingguan terbaru."
        },
        {
            id: "ev-20261106-1",
            date: "2026-11-06",
            time: "19:30",
            country: "USD",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Ketenagakerjaan",
            title: "US Non-Farm Payrolls (NFP)",
            actual: "—",
            forecast: "+165K",
            previous: "+180K",
            unit: "K",
            notes: "Katalis paling volatil bulan ini. Menentukan ekspektasi pemangkasan suku bunga Fed berikutnya."
        },
        {
            id: "ev-20261106-2",
            date: "2026-11-06",
            time: "19:30",
            country: "USD",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Ketenagakerjaan",
            title: "US Unemployment Rate",
            actual: "—",
            forecast: "4,2%",
            previous: "4,1%",
            unit: "%",
            notes: "Tingkat pengangguran AS di bawah mandat ganda stabilitas tenaga kerja."
        },
        {
            id: "ev-20261106-3",
            date: "2026-11-06",
            time: "19:30",
            country: "USD",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Inflasi",
            title: "US Average Hourly Earnings MoM",
            actual: "—",
            forecast: "0,3%",
            previous: "0,4%",
            unit: "%",
            notes: "Pertumbuhan upah per jam yang menjadi pemicu inflasi inti The Fed."
        },

        // --- SIKLUS MASA DEPAN: DESEMBER 2026 S/D 2027 ---
        {
            id: "ev-20261112-1",
            date: "2026-11-12",
            time: "20:30",
            country: "USD",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Inflasi",
            title: "US Consumer Price Index (CPI) YoY & MoM",
            actual: "—",
            forecast: "3,1%",
            previous: "3,3%",
            unit: "%",
            notes: "Laporan inflasi konsumen AS bulan Oktober."
        },
        {
            id: "ev-20261113-1",
            date: "2026-11-13",
            time: "20:30",
            country: "USD",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Inflasi",
            title: "US Producer Price Index (PPI) MoM",
            actual: "—",
            forecast: "0,3%",
            previous: "0,4%",
            unit: "%",
            notes: "Indeks harga produsen penentu rambatan harga barang jadi."
        },
        {
            id: "ev-20261117-1",
            date: "2026-11-17",
            time: "20:30",
            country: "USD",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Konsumsi",
            title: "US Retail Sales MoM (Penjualan Ritel)",
            actual: "—",
            forecast: "0,4%",
            previous: "0,3%",
            unit: "%",
            notes: "Daya beli konsumen Amerika Serikat."
        },
        {
            id: "ev-20261210-1",
            date: "2026-12-10",
            time: "01:00",
            country: "USD",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Suku Bunga",
            title: "FOMC Interest Rate Decision & Dot Plot",
            actual: "—",
            forecast: "4,00%",
            previous: "4,25%",
            unit: "%",
            notes: "Pertemuan puncak The Fed akhir tahun 2026."
        },
        {
            id: "ev-20261210-2",
            date: "2026-12-10",
            time: "01:30",
            country: "USD",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Suku Bunga",
            title: "FOMC Press Conference (Pidato Jerome Powell)",
            actual: "—",
            forecast: "—",
            previous: "—",
            unit: "Event",
            notes: "Konferensi pers langsung ketua The Fed."
        },
        {
            id: "ev-20261217-1",
            date: "2026-12-17",
            time: "20:15",
            country: "EUR",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Suku Bunga",
            title: "European Central Bank (ECB) Rate Decision",
            actual: "—",
            forecast: "3,00%",
            previous: "3,25%",
            unit: "%",
            notes: "Keputusan suku bunga deposito Bank Sentral Eropa."
        },
        {
            id: "ev-20261218-1",
            date: "2026-12-18",
            time: "10:30",
            country: "JPY",
            impact: 3,
            category: "Ekonomi",
            subCategory: "Suku Bunga",
            title: "Bank of Japan (BoJ) Monetary Policy Statement",
            actual: "—",
            forecast: "0,50%",
            previous: "0,25%",
            unit: "%",
            notes: "Pembalikan suku bunga Jepang dan dampaknya pada carry trade global."
        }
    ],

    // Procedural Generator covering at least 1 FULL YEAR past (from Nov 2025) to 1 FULL YEAR future (to late 2027)
    generateYearCalendar: function() {
        if (this._cachedCalendar) return this._cachedCalendar;

        const events = [...this.CORE_EVENTS];
        const eventMap = new Set(events.map(e => `${e.date}_${e.title}`));

        // Generate dates from 1 November 2025 through 31 Desember 2027 (2+ Full Years!)
        const startDate = new Date("2025-11-01T00:00:00Z");
        const endDate = new Date("2027-12-31T23:59:59Z");
        
        let curr = new Date(startDate);
        while (curr <= endDate) {
            const dateStr = curr.toISOString().split('T')[0];
            const dayOfWeek = curr.getUTCDay(); // 0: Sun, 1: Mon, ..., 5: Fri, 6: Sat
            const dayOfMonth = curr.getUTCDate();
            const isHistorical = dateStr < this.TODAY_STR;

            if (dayOfWeek >= 1 && dayOfWeek <= 5) {
                // Every Thursday: Initial Jobless Claims
                if (dayOfWeek === 4) {
                    const key = `${dateStr}_US Initial Jobless Claims`;
                    if (!eventMap.has(key)) {
                        events.push({
                            id: `ev-gen-claims-${dateStr}`,
                            date: dateStr,
                            time: "20:30",
                            country: "USD",
                            impact: 2,
                            category: "Ekonomi",
                            subCategory: "Ketenagakerjaan",
                            title: "US Initial Jobless Claims",
                            actual: isHistorical ? `${212 + (dayOfMonth % 16)}K` : "—",
                            forecast: "220K",
                            previous: "218K",
                            unit: "K",
                            notes: "Klaim pengangguran mingguan Departemen Tenaga Kerja AS."
                        });
                        eventMap.add(key);
                    }
                }

                // Mid-month: CPI
                if (dayOfMonth === 12 || dayOfMonth === 13) {
                    const key = `${dateStr}_US Consumer Price Index (CPI) YoY`;
                    if (!eventMap.has(key)) {
                        events.push({
                            id: `ev-gen-cpi-${dateStr}`,
                            date: dateStr,
                            time: "20:30",
                            country: "USD",
                            impact: 3,
                            category: "Ekonomi",
                            subCategory: "Inflasi",
                            title: "US Consumer Price Index (CPI) YoY",
                            actual: isHistorical ? `${(2.9 + (dayOfMonth % 6) * 0.1).toFixed(1)}%` : "—",
                            forecast: "3.2%",
                            previous: "3.4%",
                            unit: "%",
                            notes: "Tolok ukur inflasi konsumen bulanan AS."
                        });
                        eventMap.add(key);
                    }
                }

                // First Friday of every month: Non-Farm Payrolls
                if (dayOfWeek === 5 && dayOfMonth <= 7) {
                    const key = `${dateStr}_US Non-Farm Payrolls (NFP)`;
                    if (!eventMap.has(key)) {
                        events.push({
                            id: `ev-gen-nfp-${dateStr}`,
                            date: dateStr,
                            time: "19:30",
                            country: "USD",
                            impact: 3,
                            category: "Ekonomi",
                            subCategory: "Ketenagakerjaan",
                            title: "US Non-Farm Payrolls (NFP)",
                            actual: isHistorical ? `+${145 + (dayOfMonth * 5)}K` : "—",
                            forecast: "+165K",
                            previous: "+180K",
                            unit: "K",
                            notes: "Headline pertumbuhan ketenagakerjaan sektor non-pertanian AS."
                        });
                        eventMap.add(key);
                    }
                }

                // First Wednesday: ADP Employment
                if (dayOfWeek === 3 && dayOfMonth <= 7) {
                    const key = `${dateStr}_ADP Employment Change`;
                    if (!eventMap.has(key)) {
                        events.push({
                            id: `ev-gen-adp-${dateStr}`,
                            date: dateStr,
                            time: "19:15",
                            country: "USD",
                            impact: 2,
                            category: "Ekonomi",
                            subCategory: "Ketenagakerjaan",
                            title: "ADP National Employment Report",
                            actual: isHistorical ? `+${135 + (dayOfMonth * 4)}K` : "—",
                            forecast: "+150K",
                            previous: "+145K",
                            unit: "K",
                            notes: "Survei penggajian swasta ADP."
                        });
                        eventMap.add(key);
                    }
                }

                // European ZEW Sentiment on Tuesdays
                if (dayOfWeek === 2 && (dayOfMonth % 10 === 0)) {
                    events.push({
                        id: `ev-gen-eur-${dateStr}`,
                        date: dateStr,
                        time: "17:00",
                        country: "EUR",
                        impact: 2,
                        category: "Ekonomi",
                        subCategory: "Sentimen",
                        title: "ZEW Economic Sentiment Index (Eurozone)",
                        actual: isHistorical ? `${(18 + dayOfMonth % 8).toFixed(1)}` : "—",
                        forecast: "20.5",
                        previous: "19.2",
                        unit: "Index",
                        notes: "Survei sentimen analis keuangan Eropa."
                    });
                }

                // UK CPI on third Wednesday
                if (dayOfWeek === 3 && dayOfMonth >= 15 && dayOfMonth <= 21) {
                    events.push({
                        id: `ev-gen-gbp-cpi-${dateStr}`,
                        date: dateStr,
                        time: "14:00",
                        country: "GBP",
                        impact: 3,
                        category: "Ekonomi",
                        subCategory: "Inflasi",
                        title: "UK Inflation Rate YoY",
                        actual: isHistorical ? `${(2.2 + (dayOfMonth % 4) * 0.1).toFixed(1)}%` : "—",
                        forecast: "2.4%",
                        previous: "2.6%",
                        unit: "%",
                        notes: "Indeks harga konsumen tahunan Inggris."
                    });
                }
            }

            curr.setUTCDate(curr.getUTCDate() + 1);
        }

        // Sort chronologically by date and time
        events.sort((a, b) => {
            const tA = `${a.date} ${a.time}`;
            const tB = `${b.date} ${b.time}`;
            return tA.localeCompare(tB);
        });

        this._cachedCalendar = events;
        return events;
    },

    // Daily statistics counter (for the TradingView week strip badges)
    getDayStats: function(dateStr) {
        const events = this.generateYearCalendar().filter(e => e.date === dateStr);
        const dateHash = dateStr.split('-').reduce((acc, part) => acc + parseInt(part), 0);
        const dayOfWeek = new Date(dateStr).getUTCDay();

        if (dayOfWeek === 0 || dayOfWeek === 6) {
            // Weekend
            return {
                ekonomi: events.length || (dayOfWeek === 6 ? 9 : 6),
                perolehan: dayOfWeek === 6 ? 71 : 22,
                dividen: dayOfWeek === 6 ? 0 : 3,
                ipo: 0
            };
        }

        return {
            ekonomi: Math.max(events.length, 30 + (dateHash % 50)),
            perolehan: 400 + (dateHash % 3000),
            dividen: 200 + (dateHash % 1500),
            ipo: (dateHash % 8)
        };
    }
};

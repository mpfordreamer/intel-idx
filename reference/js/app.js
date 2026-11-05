/**
 * AI TRADING COUNCIL - APPLICATION BOOTSTRAP & CONTROLLERS
 * Updated with TradingView 1-Year Calendar Engine, 5 Tech Personas & Supreme Dean Vance
 */

document.addEventListener('DOMContentLoaded', () => {
    // 1. Initialize UI components
    window.UI.initMarketClocks();
    window.UI.initDynamicTicker();
    window.UI.renderSupremeDeanShowcase();
    window.UI.renderTechDirectorateGrid();
    window.UI.renderSpecialistsGrid();

    // 2. Initialize TradingView 1-Year Economic Calendar
    if (window.CalendarController) {
        window.CalendarController.init();
    }

    // 3. Initial Council Data Loading
    window.CouncilEngine.renderMultiNewsInputs();
    window.CouncilEngine.renderNewsVault();
    window.CouncilEngine.initAgentArguments();

    // Update API Key Status Indicator in Header
    updateApiKeyBadge();

    // 4. Initialize Tech Guardian 24/7 Sentinel & Client Vitals
    if (window.TechGuardian) {
        window.TechGuardian.measureClientVitals();
        window.TechGuardian.init247Sentinel();
    }

    // 5. Audio Player Event Listeners
    const audioEl = document.getElementById('nativeAudioPlayer');
    if (audioEl) {
        audioEl.addEventListener('ended', () => {
            const icon = document.getElementById('playPauseIcon');
            if (icon) icon.className = 'fa-solid fa-play';
        });
        audioEl.addEventListener('pause', () => {
            const icon = document.getElementById('playPauseIcon');
            if (icon) icon.className = 'fa-solid fa-play';
        });
        audioEl.addEventListener('play', () => {
            const icon = document.getElementById('playPauseIcon');
            if (icon) icon.className = 'fa-solid fa-pause';
        });
    }

    console.log("AI Trading Council Institutional Terminal Initialized with 1-Year Calendar & Personas.");
});

async function updateApiKeyBadge() {
    const badge = document.getElementById('apiStatusBadge');
    if (!badge) return;

    let isBackendLive = false;
    if (window.ApiClient && typeof window.ApiClient.checkBackendHealth === 'function') {
        const health = await window.ApiClient.checkBackendHealth();
        isBackendLive = health.connected;
    }

    const hasGemini = window.ApiClient && typeof window.ApiClient.hasValidKey === 'function' ? window.ApiClient.hasValidKey() : false;

    if (isBackendLive && hasGemini) {
        badge.innerHTML = `<span class="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span><span class="text-emerald-400 font-bold">BACKEND :8045 & GEMINI LIVE</span>`;
        badge.className = "px-2 py-1 bg-emerald-500/10 border border-emerald-500/30 rounded-lg text-[10px] flex items-center space-x-1.5 cursor-pointer";
        badge.title = "FastAPI Backend (:8045) & Gemini API Aktif";
    } else if (isBackendLive) {
        badge.innerHTML = `<span class="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span><span class="text-emerald-400 font-bold">BACKEND :8045 LIVE</span>`;
        badge.className = "px-2 py-1 bg-emerald-500/10 border border-emerald-500/30 rounded-lg text-[10px] flex items-center space-x-1.5 cursor-pointer";
        badge.title = "FastAPI Backend Port 8045 Aktif & Terhubung (15 AI Desks + 180 Kalender Live)";
    } else if (hasGemini) {
        badge.innerHTML = `<span class="w-2 h-2 rounded-full bg-emerald-400"></span><span class="text-emerald-400 font-bold">GEMINI API ACTIVE</span>`;
        badge.className = "px-2 py-1 bg-emerald-500/10 border border-emerald-500/30 rounded-lg text-[10px] flex items-center space-x-1.5 cursor-pointer";
        badge.title = "Gemini API Key Aktif & Terhubung";
    } else {
        badge.innerHTML = `<span class="w-2 h-2 rounded-full bg-amber-400"></span><span class="text-amber-400 font-bold">SIMULATION / STANDALONE</span>`;
        badge.className = "px-2 py-1 bg-amber-500/10 border border-amber-500/30 rounded-lg text-[10px] flex items-center space-x-1.5 cursor-pointer";
        badge.title = "Mode Simulasi Standalone. Nyalakan Backend di port 8045 atau masukkan API Key.";
    }
}

// Modal Controllers
function openSettingsModal() {
    const backendInput = document.getElementById('backendUrlInput');
    if (backendInput) backendInput.value = window.TerminalState.backendUrl || 'http://localhost:8045/api/v1';
    document.getElementById('apiKeyInput').value = window.TerminalState.apiKey;
    document.getElementById('webhookInput').value = window.TerminalState.discordWebhook;
    document.getElementById('settingsModal').classList.remove('hidden');
}

function closeSettingsModal() {
    document.getElementById('settingsModal').classList.add('hidden');
}

function saveTerminalSettings() {
    const backendUrl = document.getElementById('backendUrlInput')?.value?.trim() || 'http://localhost:8045/api/v1';
    const key = document.getElementById('apiKeyInput').value.trim();
    const webhook = document.getElementById('webhookInput').value.trim();
    window.TerminalState.backendUrl = backendUrl;
    window.TerminalState.apiKey = key;
    window.TerminalState.discordWebhook = webhook;

    localStorage.setItem('backend_api_url', backendUrl);

    if (key) localStorage.setItem('gemini_api_key', key);
    else localStorage.removeItem('gemini_api_key');

    if (webhook) localStorage.setItem('discord_webhook_url', webhook);
    else localStorage.removeItem('discord_webhook_url');

    updateApiKeyBadge();
    closeSettingsModal();
    window.UI.showToast('Pengaturan Backend URL & API berhasil disimpan!', 'success');
}

function clearTerminalSettings() {
    localStorage.removeItem('backend_api_url');
    localStorage.removeItem('gemini_api_key');
    localStorage.removeItem('discord_webhook_url');
    window.TerminalState.backendUrl = 'http://localhost:8045/api/v1';
    window.TerminalState.apiKey = '';
    window.TerminalState.discordWebhook = '';
    const backendInput = document.getElementById('backendUrlInput');
    if (backendInput) backendInput.value = 'http://localhost:8045/api/v1';
    document.getElementById('apiKeyInput').value = '';
    document.getElementById('webhookInput').value = '';
    updateApiKeyBadge();
    window.UI.showToast('Data pengaturan telah direset ke default.', 'info');
}

function resetAllFields() {
    document.getElementById('presetSelector').value = 'custom';
    document.getElementById('catalyst').value = '';
    document.getElementById('newsTime').value = '';
    document.getElementById('prevData').value = '';
    document.getElementById('consData').value = '';
    document.getElementById('actData').value = 'Belum Rilis (Simulasi Pre-News)';
    document.getElementById('notes').value = '';
    document.getElementById('webSearchQuery').value = '';
    document.getElementById('groundingResultBox').classList.add('hidden');
    window.TerminalState.multiNewsItems = [];
    window.TerminalState.newsVault = [];
    window.CouncilEngine.renderMultiNewsInputs();
    window.CouncilEngine.renderNewsVault();
    window.UI.showToast('Formulir berhasil dikosongkan.', 'info');
}

// Discord Dispatch Helpers
async function sendSingleReportToDiscord() {
    if (!window.TerminalState.discordWebhook) {
        window.UI.showToast('URL Webhook Discord belum diisi! Silakan buka menu API & Discord.', 'warning');
        openSettingsModal();
        return;
    }
    if (!window.TerminalState.latestReport) {
        window.UI.showToast('Jalankan Debat AI terlebih dahulu sebelum mengirim!', 'warning');
        return;
    }

    const catalyst = document.getElementById('catalyst').value.trim() || 'XAU/USD Dynamic Catalyst';
    const btn = document.getElementById('discordBtn');
    const originalHTML = btn.innerHTML;
    btn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i> <span>Mengirim...</span>';
    btn.disabled = true;

    try {
        await window.ApiClient.sendDiscordWebhook(`Keputusan 15 AI Council: ${catalyst}`, window.TerminalState.latestReport, "Single Catalyst Desk");
        window.UI.showToast('Laporan sukses terkirim ke server Discord!', 'success');
    } catch (err) {
        window.UI.showToast(`Gagal mengirim ke Discord: ${err.message}`, 'error');
    } finally {
        btn.innerHTML = originalHTML;
        btn.disabled = false;
    }
}

async function sendMultiReportToDiscord() {
    if (!window.TerminalState.discordWebhook) {
        window.UI.showToast('URL Webhook Discord belum diisi! Silakan buka menu API & Discord.', 'warning');
        openSettingsModal();
        return;
    }
    if (!window.TerminalState.latestMultiNewsReport) {
        window.UI.showToast('Jalankan Arbitrase Multi-News terlebih dahulu sebelum mengirim!', 'warning');
        return;
    }

    const btn = document.getElementById('multiDiscordBtn');
    const originalHTML = btn.innerHTML;
    btn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i> <span>Mengirim...</span>';
    btn.disabled = true;

    try {
        await window.ApiClient.sendDiscordWebhook("Arbitrase Rilis Simultan: Keputusan Multi-News", window.TerminalState.latestMultiNewsReport, "2-Stage Confluence Desk");
        window.UI.showToast('Laporan Arbitrase sukses terkirim ke server Discord!', 'success');
    } catch (err) {
        window.UI.showToast(`Gagal mengirim ke Discord: ${err.message}`, 'error');
    } finally {
        btn.innerHTML = originalHTML;
        btn.disabled = false;
    }
}

// Toggle Fullscreen Mode
function toggleFullScreen() {
    if (!document.fullscreenElement) {
        document.documentElement.requestFullscreen().catch(() => {});
        window.UI.showToast('Mode Layar Penuh Diaktifkan', 'info');
    } else {
        if (document.exitFullscreen) {
            document.exitFullscreen();
        }
    }
}

<script lang="ts">
  import { onMount } from "svelte";
  import { goto } from "$app/navigation";
  import Footer from "../../components/layout/Footer.svelte";
  import { authState, initAuthSession } from "../../controllers/authController";
  import { language, toggleLanguage } from "../../lib/i18n";
  import {
    deleteAdminUser,
    discoverAdminAiModels,
    fetchAdminAiSetup,
    fetchAdminLogs,
    fetchAdminOverview,
    fetchAdminSectorRecaps,
    fetchAdminUserActivity,
    fetchAdminUsers,
    probeAdminGateway,
    resetAdminCircuitBreakers,
    syncAdminSectorRecaps,
    updateAdminAiSetup,
    updateAdminUser,
    type AdminAiSetupConfig,
    type AdminAiSetupResponse,
    type AdminGatewayProbeResponse,
    type AdminLogEntry,
    type AdminOverviewResponse,
    type AdminSectorRecapsResponse,
    type AdminUserActivityResponse,
    type AdminUserRecord,
    type DiscoveredGatewayModels,
  } from "../../services/adminService";
  import {
    ArrowsClockwise,
    CaretLeft,
    CheckCircle,
    Cpu,
    Database,
    FileText,
    Globe,
    Key,
    List,
    MagnifyingGlass,
    Pulse,
    ShieldCheck,
    SlidersHorizontal,
    TerminalWindow,
    Trash,
    UserCheck,
    Users,
    WarningCircle,
    X,
  } from "phosphor-svelte";

  const SUPER_ADMIN_USERNAME = "ternakautomation";
  const ROUTER_OPTIONS = ["default", "bifrost", "hermes", "9router"] as const;
  const ENGINE_OPTIONS = ["hermes", "langgraph"] as const;

  let activeSection = "overview";
  let sidebarOpen = true;
  let bootLoaded = false;
  let globalLoading = false;
  let globalError: string | null = null;

  let overview: AdminOverviewResponse | null = null;
  let users: AdminUserRecord[] = [];
  let userSearch = "";
  let userRoleFilter = "all";
  let userStatusFilter = "all";
  let userMutationBusyId: number | null = null;
  let userFeedback: { type: "ok" | "err"; text: string } | null = null;

  let trackedUserData: AdminUserActivityResponse | null = null;
  let isLoadingTrack = false;
  let deleteTarget: AdminUserRecord | null = null;
  let isDeletingUser = false;

  let logs: AdminLogEntry[] = [];
  let logSource = "all";
  let logActor = "";
  let logLevel = "all";
  let logSearch = "";
  let isLoadingLogs = false;

  let aiSetup: AdminAiSetupResponse | null = null;
  let aiForm: AdminAiSetupConfig = {
    default_analysis_engine: "hermes",
    ai_router_mode: "default",
    xau_ai_router_mode: "bifrost",
    ihsg_ai_router_mode: "bifrost",
    stocks_ai_router_mode: "9router",
    broadcast_ai_router_mode: "9router",
    hermes_deep_router_mode: "hermes",
    llm_model_name: "default",
    nine_router_model: "free-model-combo",
    hermes_model: "hermes",
    updated_by: null,
    updated_at: null,
  };
  let isSavingAi = false;
  let aiFeedback: { type: "ok" | "err"; text: string } | null = null;
  let discoveredModels: DiscoveredGatewayModels[] = [];
  let isDiscoveringModels = false;
  let probeResults: Record<string, AdminGatewayProbeResponse> = {};
  let probingGateway: string | null = null;
  let isResettingBreakers = false;
  let sectorRecaps: AdminSectorRecapsResponse | null = null;
  let recapSectorFilter = "all";
  let recapYearFilter = "all";
  let isSyncingRecaps = false;

  $: isAuthenticated = $authState.authenticated;
  $: currentAccount = $authState.account;
  $: isSuperAdmin =
    $authState.initialized &&
    isAuthenticated &&
    (currentAccount?.username || "").trim().toLowerCase() === SUPER_ADMIN_USERNAME;
  $: isForbiddenUser =
    $authState.initialized &&
    isAuthenticated &&
    (currentAccount?.username || "").trim().toLowerCase() !== SUPER_ADMIN_USERNAME;

  $: if ($authState.initialized && !isAuthenticated && typeof window !== "undefined") {
    goto("/login", { replaceState: true });
  }

  $: if (isSuperAdmin && !bootLoaded) {
    bootLoaded = true;
    loadAllAdminData();
  }

  function scrollTo(id: string): void {
    activeSection = id;
    const el = document.getElementById(id);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  function formatTs(raw: string | null | undefined): string {
    if (!raw) return "-";
    const dt = new Date(raw);
    if (Number.isNaN(dt.getTime())) return raw;
    return dt.toLocaleString($language === "en" ? "en-US" : "id-ID", {
      month: "short",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  }

  async function loadAllAdminData(): Promise<void> {
    globalLoading = true;
    globalError = null;
    try {
      const [ov, usr, lg, ai, rec] = await Promise.all([
        fetchAdminOverview(),
        fetchAdminUsers({ search: userSearch, role: userRoleFilter, status: userStatusFilter }),
        fetchAdminLogs({ source: logSource, actor: logActor, level: logLevel, search: logSearch, limit: 120 }),
        fetchAdminAiSetup(),
        fetchAdminSectorRecaps({ sector: recapSectorFilter, year: recapYearFilter, limit: 30 }),
      ]);
      overview = ov;
      users = usr.users;
      logs = lg.logs;
      aiSetup = ai;
      aiForm = { ...ai.config };
      sectorRecaps = rec;
    } catch (err: any) {
      globalError = err?.message || "Failed to load Super Admin telemetry.";
    } finally {
      globalLoading = false;
    }
  }

  async function refreshUsers(): Promise<void> {
    try {
      const usr = await fetchAdminUsers({
        search: userSearch,
        role: userRoleFilter,
        status: userStatusFilter,
      });
      users = usr.users;
      if (overview) overview = { ...overview, users: usr.counts };
    } catch (err: any) {
      userFeedback = { type: "err", text: err?.message || "Failed to filter users." };
    }
  }

  async function handleRoleChange(user: AdminUserRecord, nextRole: string): Promise<void> {
    if (nextRole === user.role) return;
    userMutationBusyId = user.id;
    userFeedback = null;
    try {
      await updateAdminUser(user.id, { role: nextRole });
      userFeedback = {
        type: "ok",
        text: $language === "en"
          ? `Updated @${user.username} role to ${nextRole}.`
          : `Role @${user.username} diperbarui menjadi ${nextRole}.`,
      };
      await Promise.all([refreshUsers(), refreshLogs()]);
    } catch (err: any) {
      userFeedback = { type: "err", text: err?.message || "Role update failed." };
      await refreshUsers();
    } finally {
      userMutationBusyId = null;
    }
  }

  async function refreshSectorRecaps(): Promise<void> {
    try {
      sectorRecaps = await fetchAdminSectorRecaps({
        sector: recapSectorFilter,
        year: recapYearFilter,
        limit: 30,
      });
    } catch (err: any) {
      globalError = err?.message || "Failed to load recaps.";
    }
  }

  async function handleSyncRecaps(): Promise<void> {
    isSyncingRecaps = true;
    try {
      await syncAdminSectorRecaps();
      await Promise.all([refreshSectorRecaps(), refreshLogs()]);
    } catch (err: any) {
      globalError = err?.message || "Recap sync failed.";
    } finally {
      isSyncingRecaps = false;
    }
  }

  async function handleToggleActive(user: AdminUserRecord): Promise<void> {
    userMutationBusyId = user.id;
    userFeedback = null;
    try {
      await updateAdminUser(user.id, { is_active: !user.is_active });
      userFeedback = {
        type: "ok",
        text: $language === "en"
          ? `Account @${user.username} ${!user.is_active ? "activated" : "suspended"}.`
          : `Akun @${user.username} ${!user.is_active ? "diaktifkan" : "dinonaktifkan"}.`,
      };
      await Promise.all([refreshUsers(), refreshLogs()]);
    } catch (err: any) {
      userFeedback = { type: "err", text: err?.message || "Status update failed." };
    } finally {
      userMutationBusyId = null;
    }
  }

  async function handleVerifyEmail(user: AdminUserRecord): Promise<void> {
    userMutationBusyId = user.id;
    userFeedback = null;
    try {
      await updateAdminUser(user.id, { email_verified: true });
      userFeedback = {
        type: "ok",
        text: $language === "en"
          ? `Verified email for @${user.username}.`
          : `Email akun @${user.username} ditandai terverifikasi.`,
      };
      await Promise.all([refreshUsers(), refreshLogs()]);
    } catch (err: any) {
      userFeedback = { type: "err", text: err?.message || "Verification update failed." };
    } finally {
      userMutationBusyId = null;
    }
  }

  async function openUserTracker(user: AdminUserRecord): Promise<void> {
    isLoadingTrack = true;
    trackedUserData = null;
    try {
      trackedUserData = await fetchAdminUserActivity(user.id);
    } catch (err: any) {
      userFeedback = { type: "err", text: err?.message || "Failed to load user activity timeline." };
    } finally {
      isLoadingTrack = false;
    }
  }

  async function confirmDeleteUser(): Promise<void> {
    if (!deleteTarget || isDeletingUser) return;
    isDeletingUser = true;
    userFeedback = null;
    try {
      const uname = deleteTarget.username;
      await deleteAdminUser(deleteTarget.id);
      deleteTarget = null;
      userFeedback = {
        type: "ok",
        text: $language === "en" ? `Deleted account @${uname}.` : `Akun @${uname} telah dihapus.`,
      };
      await Promise.all([refreshUsers(), refreshLogs()]);
    } catch (err: any) {
      userFeedback = { type: "err", text: err?.message || "Delete failed." };
    } finally {
      isDeletingUser = false;
    }
  }

  async function refreshLogs(): Promise<void> {
    isLoadingLogs = true;
    try {
      const res = await fetchAdminLogs({
        source: logSource,
        actor: logActor,
        level: logLevel,
        search: logSearch,
        limit: 120,
      });
      logs = res.logs;
    } catch (err: any) {
      globalError = err?.message || "Failed to load Log Trail.";
    } finally {
      isLoadingLogs = false;
    }
  }

  function jumpToUserLogs(username: string): void {
    logActor = username;
    refreshLogs();
    scrollTo("logs");
  }

  async function handleSaveAiSetup(): Promise<void> {
    if (isSavingAi) return;
    isSavingAi = true;
    aiFeedback = null;
    try {
      const updated = await updateAdminAiSetup({
        default_analysis_engine: aiForm.default_analysis_engine,
        ai_router_mode: aiForm.ai_router_mode,
        xau_ai_router_mode: aiForm.xau_ai_router_mode,
        ihsg_ai_router_mode: aiForm.ihsg_ai_router_mode,
        stocks_ai_router_mode: aiForm.stocks_ai_router_mode,
        broadcast_ai_router_mode: aiForm.broadcast_ai_router_mode,
        hermes_deep_router_mode: aiForm.hermes_deep_router_mode,
        llm_model_name: aiForm.llm_model_name.trim(),
        nine_router_model: aiForm.nine_router_model.trim(),
        hermes_model: aiForm.hermes_model.trim(),
      });
      aiSetup = updated;
      aiForm = { ...updated.config };
      aiFeedback = {
        type: "ok",
        text: $language === "en"
          ? "AI Setup saved and synced across backend and worker."
          : "Konfigurasi AI Setup tersimpan dan tersinkron ke backend & worker.",
      };
      await Promise.all([refreshLogs(), fetchAdminOverview().then((ov) => (overview = ov))]);
    } catch (err: any) {
      aiFeedback = { type: "err", text: err?.message || "Failed to update AI Setup." };
    } finally {
      isSavingAi = false;
    }
  }

  async function handleDiscoverModels(): Promise<void> {
    isDiscoveringModels = true;
    aiFeedback = null;
    try {
      discoveredModels = await discoverAdminAiModels();
    } catch (err: any) {
      aiFeedback = { type: "err", text: err?.message || "Model discovery failed." };
    } finally {
      isDiscoveringModels = false;
    }
  }

  function applyDiscoveredModel(gateway: string, modelId: string): void {
    if (gateway === "bifrost") aiForm = { ...aiForm, llm_model_name: modelId };
    else if (gateway === "9router") aiForm = { ...aiForm, nine_router_model: modelId };
    else if (gateway === "hermes") aiForm = { ...aiForm, hermes_model: modelId };
    scrollTo("ai-setup");
  }

  async function handleProbeGateway(gateway: "bifrost" | "9router" | "hermes"): Promise<void> {
    probingGateway = gateway;
    try {
      const res = await probeAdminGateway(gateway);
      probeResults = { ...probeResults, [gateway]: res };
    } catch (err: any) {
      probeResults = {
        ...probeResults,
        [gateway]: {
          status: "error",
          gateway,
          reachable: false,
          http_status: null,
          latency_ms: 0,
          models_found: [],
          detail: err?.message || "Probe failed",
        },
      };
    } finally {
      probingGateway = null;
    }
  }

  async function handleResetBreakers(): Promise<void> {
    isResettingBreakers = true;
    aiFeedback = null;
    try {
      const res = await resetAdminCircuitBreakers();
      aiFeedback = { type: "ok", text: res.message };
      const refreshed = await fetchAdminAiSetup();
      aiSetup = refreshed;
      await refreshLogs();
    } catch (err: any) {
      aiFeedback = { type: "err", text: err?.message || "Failed to reset circuit breakers." };
    } finally {
      isResettingBreakers = false;
    }
  }

  function handleWindowKeydown(e: KeyboardEvent): void {
    if (e.key === "Escape") {
      if (deleteTarget) deleteTarget = null;
      else if (trackedUserData || isLoadingTrack) {
        trackedUserData = null;
        isLoadingTrack = false;
      }
    }
  }

  onMount(async () => {
    await initAuthSession();
  });
</script>

<svelte:window on:keydown={handleWindowKeydown} />

<svelte:head>
  <title>Super Admin Terminal | IDX-Intel AI</title>
</svelte:head>

<div class="min-h-screen bg-[#090D16] text-white flex flex-col tv-terminal">
  <header class="sticky top-0 z-40 backdrop-blur-md bg-[#090D16]/95 border-b border-white/5 px-4 sm:px-6 lg:px-8 py-3">
    <div class="max-w-7xl w-full mx-auto flex items-center justify-between gap-4">
      <div class="flex items-center gap-3 min-w-0">
        {#if isSuperAdmin}
          <button
            type="button"
            on:click={() => (sidebarOpen = !sidebarOpen)}
            aria-expanded={sidebarOpen}
            aria-controls="admin-sidebar"
            aria-label={sidebarOpen
              ? ($language === "en" ? "Close sidebar" : "Tutup sidebar")
              : ($language === "en" ? "Open sidebar" : "Buka sidebar")}
            title={sidebarOpen
              ? ($language === "en" ? "Close sidebar" : "Tutup sidebar")
              : ($language === "en" ? "Open sidebar" : "Buka sidebar")}
            class="inline-flex items-center justify-center min-h-[40px] min-w-[40px] rounded-lg bg-slate-900 hover:bg-slate-800 border border-white/10 text-slate-200 hover:text-white transition-all cursor-pointer shrink-0"
          >
            <List size={18} aria-hidden="true" />
          </button>
        {/if}

        <a
          href="/market-system?market=home"
          class="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 border border-white/10 text-sm font-semibold text-slate-200 hover:text-white transition-all min-h-[40px] sm:min-h-0"
          aria-label={$language === "en" ? "Back to Dashboard" : "Kembali ke Dashboard"}
        >
          <CaretLeft size={16} class="text-[#E1242E]" aria-hidden="true" />
          <span>{$language === "en" ? "Back" : "Kembali"}</span>
        </a>

        <div class="h-4 w-px bg-white/10 hidden sm:block"></div>

        <div class="flex items-center gap-2.5 min-w-0">
          <TerminalWindow size={18} class="text-[#E1242E] shrink-0 hidden sm:block" aria-hidden="true" />
          <span class="font-bold text-base md:text-lg text-white tracking-tight truncate">
            Super Admin
          </span>
          <span class="px-2.5 py-0.5 rounded-full text-xs font-mono font-semibold bg-[#E1242E]/15 text-red-300 border border-[#E1242E]/30 shrink-0">
            @{SUPER_ADMIN_USERNAME}
          </span>
        </div>
      </div>

      <div class="flex items-center gap-2 sm:gap-3 shrink-0">
        {#if isSuperAdmin}
          <button
            type="button"
            on:click={loadAllAdminData}
            disabled={globalLoading}
            aria-label={$language === "en" ? "Refresh" : "Muat ulang"}
            title={$language === "en" ? "Refresh" : "Muat ulang"}
            class="inline-flex items-center justify-center min-h-[40px] min-w-[40px] rounded-lg bg-slate-900 hover:bg-slate-800 disabled:opacity-50 border border-white/10 text-slate-200 transition-all cursor-pointer"
          >
            <ArrowsClockwise size={16} class={globalLoading ? "animate-spin text-emerald-400" : "text-emerald-400"} aria-hidden="true" />
          </button>
        {/if}

        <button
          on:click={toggleLanguage}
          type="button"
          class="inline-flex items-center gap-1.5 text-sm font-bold px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white transition-all cursor-pointer border border-white/10 min-h-[40px] sm:min-h-0"
          title={$language === "en" ? "Switch language" : "Ganti bahasa"}
        >
          <span>{$language === "id" ? "ID" : "EN"}</span>
        </button>
      </div>
    </div>
  </header>

  {#if !$authState.initialized || $authState.loading}
    <main class="flex-1 flex items-center justify-center p-8">
      <div class="rounded-xl border border-white/10 bg-[#0A0E17] p-6 text-sm text-slate-300">
        {$language === "en" ? "Checking Super Admin session..." : "Memeriksa sesi Super Admin..."}
      </div>
    </main>
  {:else if isForbiddenUser}
    <main class="flex-1 flex items-center justify-center p-6">
      <div class="max-w-md w-full rounded-xl border border-red-500/30 bg-[#0A0E17] p-6 space-y-4">
        <div class="flex items-center gap-2.5 text-red-300 font-semibold text-base">
          <ShieldCheck size={20} class="text-[#E1242E]" aria-hidden="true" />
          <h1>{$language === "en" ? "403 Access Restricted" : "403 Akses Ditolak"}</h1>
        </div>
        <p class="text-sm text-slate-300 leading-relaxed">
          {$language === "en"
            ? `This terminal is restricted strictly to @${SUPER_ADMIN_USERNAME}. Active session: @${currentAccount?.username || "unknown"}.`
            : `Terminal ini hanya dapat diakses oleh akun @${SUPER_ADMIN_USERNAME}. Akun aktif saat ini: @${currentAccount?.username || "unknown"}.`}
        </p>
        <a
          href="/market-system?market=home"
          class="inline-flex items-center justify-center min-h-[44px] px-4 py-2 rounded-lg bg-[#E1242E] hover:bg-[#c81e27] text-xs font-semibold text-white transition-colors"
        >
          {$language === "en" ? "Return to Dashboard" : "Kembali ke Dashboard"}
        </a>
      </div>
    </main>
  {:else if isSuperAdmin}
    <div class="max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 flex-1 flex flex-col md:flex-row gap-8">
      {#if sidebarOpen}
        <aside id="admin-sidebar" class="w-full md:w-64 lg:w-72 flex-shrink-0 md:sticky md:top-16 md:h-[calc(100vh-4rem)] md:overflow-y-auto py-6 pr-0 md:pr-3 border-b md:border-b-0 md:border-r border-white/5 scrollbar-none">
          <nav class="space-y-6 text-[13px] leading-[18px]" aria-label="Super Admin navigation">
          <div>
            <p class="px-3 text-xs font-semibold uppercase tracking-[0.04em] text-slate-400 mb-2">
              {$language === "en" ? "OVERVIEW" : "RINGKASAN"}
            </p>
            <div class="space-y-1">
              <button
                type="button"
                on:click={() => scrollTo("overview")}
                class={`w-full min-h-[40px] flex items-center gap-2.5 px-3 py-2 rounded-lg font-medium transition-all text-left cursor-pointer border ${
                  activeSection === "overview"
                    ? "bg-white/10 text-white font-semibold border-white/15"
                    : "border-transparent text-slate-400 hover:text-white hover:bg-white/5"
                }`}
              >
                <Pulse size={15} class="text-[#E1242E] shrink-0" aria-hidden="true" />
                <span>{$language === "en" ? "Overview" : "Ringkasan"}</span>
              </button>
            </div>
          </div>

          <div>
            <p class="px-3 text-xs font-semibold uppercase tracking-[0.04em] text-slate-400 mb-2">
              {$language === "en" ? "ACCOUNTS" : "AKUN & LOG"}
            </p>
            <div class="space-y-1">
              <button
                type="button"
                on:click={() => scrollTo("users")}
                class={`w-full min-h-[40px] flex items-center justify-between px-3 py-2 rounded-lg font-medium transition-all text-left cursor-pointer border ${
                  activeSection === "users"
                    ? "bg-white/10 text-white font-semibold border-white/15"
                    : "border-transparent text-slate-400 hover:text-white hover:bg-white/5"
                }`}
              >
                <span class="flex items-center gap-2.5">
                  <Users size={15} class="text-sky-400 shrink-0" aria-hidden="true" />
                  <span>{$language === "en" ? "Users" : "Daftar User"}</span>
                </span>
                {#if overview}
                  <span class="text-xs font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-200">{overview.users.total}</span>
                {/if}
              </button>
              <button
                type="button"
                on:click={() => scrollTo("logs")}
                class={`w-full min-h-[40px] flex items-center justify-between px-3 py-2 rounded-lg font-medium transition-all text-left cursor-pointer border ${
                  activeSection === "logs"
                    ? "bg-white/10 text-white font-semibold border-white/15"
                    : "border-transparent text-slate-400 hover:text-white hover:bg-white/5"
                }`}
              >
                <span class="flex items-center gap-2.5">
                  <FileText size={15} class="text-amber-300 shrink-0" aria-hidden="true" />
                  <span>Log Trail</span>
                </span>
                {#if logs.length > 0}
                  <span class="text-xs font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-200">{logs.length}</span>
                {/if}
              </button>
            </div>
          </div>

          <div>
            <p class="px-3 text-xs font-semibold uppercase tracking-[0.04em] text-slate-400 mb-2">
              {$language === "en" ? "AI & GATEWAY" : "AI & GATEWAY"}
            </p>
            <div class="space-y-1">
              <button
                type="button"
                on:click={() => scrollTo("ai-models")}
                class={`w-full min-h-[40px] flex items-center gap-2.5 px-3 py-2 rounded-lg font-medium transition-all text-left cursor-pointer border ${
                  activeSection === "ai-models"
                    ? "bg-white/10 text-white font-semibold border-white/15"
                    : "border-transparent text-slate-400 hover:text-white hover:bg-white/5"
                }`}
              >
                <Cpu size={15} class="text-emerald-400 shrink-0" aria-hidden="true" />
                <span>{$language === "en" ? "Models" : "Model AI"}</span>
              </button>
              <button
                type="button"
                on:click={() => scrollTo("ai-setup")}
                class={`w-full min-h-[40px] flex items-center gap-2.5 px-3 py-2 rounded-lg font-medium transition-all text-left cursor-pointer border ${
                  activeSection === "ai-setup"
                    ? "bg-white/10 text-white font-semibold border-white/15"
                    : "border-transparent text-slate-400 hover:text-white hover:bg-white/5"
                }`}
              >
                <SlidersHorizontal size={15} class="text-sky-400 shrink-0" aria-hidden="true" />
                <span>{$language === "en" ? "AI Setup" : "Konfigurasi AI"}</span>
              </button>
              <button
                type="button"
                on:click={() => scrollTo("gateways")}
                class={`w-full min-h-[40px] flex items-center gap-2.5 px-3 py-2 rounded-lg font-medium transition-all text-left cursor-pointer border ${
                  activeSection === "gateways"
                    ? "bg-white/10 text-white font-semibold border-white/15"
                    : "border-transparent text-slate-400 hover:text-white hover:bg-white/5"
                }`}
              >
                <Globe size={15} class="text-slate-300 shrink-0" aria-hidden="true" />
                <span>{$language === "en" ? "Gateways" : "Gateway"}</span>
              </button>
              <button
                type="button"
                on:click={() => scrollTo("recaps")}
                class={`w-full min-h-[40px] flex items-center gap-2.5 px-3 py-2 rounded-lg font-medium transition-all text-left cursor-pointer border ${
                  activeSection === "recaps"
                    ? "bg-white/10 text-white font-semibold border-white/15"
                    : "border-transparent text-slate-400 hover:text-white hover:bg-white/5"
                }`}
              >
                <Database size={15} class="text-amber-300 shrink-0" aria-hidden="true" />
                <span>{$language === "en" ? "Recaps RAG" : "Rekap RAG"}</span>
              </button>
            </div>
          </div>
        </nav>
      </aside>
      {/if}

      <main class="flex-1 min-w-0 py-6 md:py-8 space-y-10">
        {#if globalError}
          <div role="alert" class="rounded-xl border border-red-500/30 bg-red-950/30 px-5 py-3.5 text-sm text-red-200 flex items-center gap-2.5">
            <WarningCircle size={18} class="text-red-400 shrink-0" aria-hidden="true" />
            <span>{globalError}</span>
          </div>
        {/if}

        <!-- Section 1: System Overview -->
        <section id="overview" class="scroll-mt-24 space-y-5">
          <div class="space-y-1.5">
            <h1 class="text-2xl sm:text-[28px] leading-8 font-bold text-white tracking-tight">
              {$language === "en" ? "Super Admin Terminal" : "Terminal Super Admin"}
            </h1>
            <p class="text-sm text-slate-300 max-w-2xl">
              {$language === "en"
                ? "Manage users, logs, and AI models."
                : "Kelola akun, log, dan model AI."}
            </p>
          </div>

          {#if globalLoading && !overview}
            <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {#each [1, 2, 3, 4] as _}
                <div class="h-28 rounded-xl border border-white/10 bg-[#0A0E17] animate-pulse"></div>
              {/each}
            </div>
          {:else if overview}
            <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div class="rounded-xl border border-white/10 bg-[#0A0E17] p-5 sm:p-6 space-y-1.5">
                <div class="text-xs font-medium uppercase tracking-[0.04em] text-slate-400">{$language === "en" ? "Accounts" : "Akun"}</div>
                <div class="text-2xl font-bold text-white">{overview.users.total}</div>
                <div class="text-xs text-slate-400">
                  {overview.users.active} {$language === "en" ? "active" : "aktif"} · {overview.users.verified} {$language === "en" ? "verified" : "verifikasi"}
                </div>
              </div>

              <div class="rounded-xl border border-white/10 bg-[#0A0E17] p-5 sm:p-6 space-y-1.5">
                <div class="text-xs font-medium uppercase tracking-[0.04em] text-slate-400">{$language === "en" ? "Active Users" : "Aktif"}</div>
                <div class="text-2xl font-bold text-white">{overview.tracked_active_users}</div>
                <div class="text-xs text-slate-400">{$language === "en" ? "With API hits" : "Dengan jejak API"}</div>
              </div>

              <div class="rounded-xl border border-white/10 bg-[#0A0E17] p-5 sm:p-6 space-y-1.5">
                <div class="text-xs font-medium uppercase tracking-[0.04em] text-slate-400">{$language === "en" ? "Audit Logs" : "Log 24j"}</div>
                <div class="text-2xl font-bold text-white">{overview.audit_events_24h}</div>
                <div class="text-xs text-slate-400">
                  {$language === "en" ? "24h audit" : "Audit 24j"} · {overview.system_logs_cached} {$language === "en" ? "sys" : "sistem"}
                </div>
              </div>

              <div class="rounded-xl border border-white/10 bg-[#0A0E17] p-5 sm:p-6 space-y-1.5">
                <div class="text-xs font-medium uppercase tracking-[0.04em] text-slate-400">{$language === "en" ? "AI Engine" : "Engine AI"}</div>
                <div class="text-lg font-bold font-mono text-white uppercase">{overview.default_analysis_engine}</div>
                <div class="flex items-center gap-2 text-xs font-mono">
                  <span class={overview.postgres_ok ? "text-emerald-400" : "text-red-400"}>
                    PG:{overview.postgres_ok ? "OK" : "ERR"}
                  </span>
                  <span class={overview.redis_ok ? "text-emerald-400" : "text-red-400"}>
                    REDIS:{overview.redis_ok ? "OK" : "ERR"}
                  </span>
                  <span class="text-slate-400 uppercase">{overview.environment}</span>
                </div>
              </div>
            </div>
          {/if}
        </section>

        <!-- Section 2: User Management & Per-Account Tracker -->
        <section id="users" class="scroll-mt-24 space-y-5">
          <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
            <div>
              <h2 class="text-xl font-bold text-white flex items-center gap-2">
                <Users size={18} class="text-sky-400" aria-hidden="true" />
                <span>{$language === "en" ? "Users" : "Daftar User"}</span>
              </h2>
              <p class="text-sm text-slate-400 mt-1">
                {$language === "en"
                  ? "Roles, status, and user tracking."
                  : "Role, status, dan pelacakan user."}
              </p>
            </div>
          </div>

          {#if userFeedback}
            <div
              role="status"
              class={`rounded-xl border px-5 py-3.5 text-sm flex items-center gap-2.5 ${
                userFeedback.type === "ok"
                  ? "border-emerald-500/30 bg-emerald-950/30 text-emerald-200"
                  : "border-red-500/30 bg-red-950/30 text-red-200"
              }`}
            >
              {#if userFeedback.type === "ok"}
                <CheckCircle size={16} class="text-emerald-400 shrink-0" aria-hidden="true" />
              {:else}
                <WarningCircle size={16} class="text-red-400 shrink-0" aria-hidden="true" />
              {/if}
              <span>{userFeedback.text}</span>
            </div>
          {/if}

          <div class="rounded-xl border border-white/10 bg-[#0A0E17] p-5 sm:p-6 space-y-5">
            <form on:submit|preventDefault={refreshUsers} class="grid grid-cols-1 sm:grid-cols-4 gap-3.5">
              <div class="sm:col-span-2">
                <label for="admin-user-search" class="block text-xs font-medium text-slate-400 mb-1.5">
                  {$language === "en" ? "Search" : "Cari"}
                </label>
                <div class="relative">
                  <MagnifyingGlass size={15} class="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" aria-hidden="true" />
                  <input
                    id="admin-user-search"
                    type="text"
                    bind:value={userSearch}
                    placeholder="username / email"
                    class="w-full min-h-[42px] pl-10 pr-3.5 py-2.5 rounded-lg bg-[#060911] border border-white/10 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-[#E1242E]"
                  />
                </div>
              </div>

              <div>
                <label for="admin-user-role" class="block text-xs font-medium text-slate-400 mb-1.5">Role</label>
                <select
                  id="admin-user-role"
                  bind:value={userRoleFilter}
                  on:change={refreshUsers}
                  class="w-full min-h-[42px] px-3.5 py-2.5 rounded-lg bg-[#060911] border border-white/10 text-sm text-white focus:outline-none focus:border-[#E1242E] cursor-pointer"
                >
                  <option value="all">{$language === "en" ? "All roles" : "Semua role"}</option>
                  <option value="member">member</option>
                  <option value="pro">pro</option>
                  <option value="admin">admin</option>
                </select>
              </div>

              <div>
                <label for="admin-user-status" class="block text-xs font-medium text-slate-400 mb-1.5">Status</label>
                <div class="flex gap-2">
                  <select
                    id="admin-user-status"
                    bind:value={userStatusFilter}
                    on:change={refreshUsers}
                    class="flex-1 min-h-[42px] px-3.5 py-2.5 rounded-lg bg-[#060911] border border-white/10 text-sm text-white focus:outline-none focus:border-[#E1242E] cursor-pointer"
                  >
                    <option value="all">{$language === "en" ? "All" : "Semua"}</option>
                    <option value="active">{$language === "en" ? "Active" : "Aktif"}</option>
                    <option value="inactive">{$language === "en" ? "Inactive" : "Nonaktif"}</option>
                    <option value="unverified">{$language === "en" ? "Unverified" : "Belum Verifikasi"}</option>
                  </select>
                  <button
                    type="submit"
                    class="min-h-[42px] px-4 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10 text-sm font-semibold text-white cursor-pointer"
                  >
                    {$language === "en" ? "Find" : "Cari"}
                  </button>
                </div>
              </div>
            </form>

            {#if users.length === 0}
              <div class="py-8 text-center text-sm text-slate-400 border-t border-white/5">
                {$language === "en" ? "No matching accounts." : "Tidak ada akun cocok."}
              </div>
            {:else}
              <div class="overflow-x-auto border-t border-white/5 pt-2">
                <table class="w-full text-left text-[13px] leading-[18px] border-collapse min-w-[780px]">
                  <thead>
                    <tr class="text-xs font-semibold uppercase tracking-[0.04em] text-slate-400 border-b border-white/10">
                      <th class="py-3 pr-3.5">Account</th>
                      <th class="py-3 px-3.5">Role</th>
                      <th class="py-3 px-3.5">Status</th>
                      <th class="py-3 px-3.5">{$language === "en" ? "Activity" : "Aktivitas"}</th>
                      <th class="py-3 pl-3.5 text-right">{$language === "en" ? "Actions" : "Aksi"}</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-white/5">
                    {#each users as u (u.id)}
                      {@const isPrimarySuperAdmin = u.username.toLowerCase() === SUPER_ADMIN_USERNAME}
                      <tr class="hover:bg-white/[0.02]">
                        <td class="py-3.5 pr-3.5 align-top">
                          <div class="font-semibold text-white">{u.full_name}</div>
                          <div class="font-mono text-xs text-slate-300">
                            @{u.username}
                            {#if isPrimarySuperAdmin}
                              <span class="ml-1 px-1.5 py-0.5 rounded bg-[#E1242E]/20 text-red-300 text-xs">SUPER</span>
                            {/if}
                          </div>
                          <div class="text-xs text-slate-400">{u.email || "-"}</div>
                        </td>

                        <td class="py-3.5 px-3.5 align-top">
                          <select
                            aria-label={`Role for ${u.username}`}
                            value={u.role}
                            disabled={isPrimarySuperAdmin || userMutationBusyId === u.id}
                            on:change={(e) => handleRoleChange(u, e.currentTarget.value)}
                            class="min-h-[36px] px-3 py-1.5 rounded-lg bg-[#060911] border border-white/10 text-[13px] font-mono text-white disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
                          >
                            <option value="member">member</option>
                            <option value="pro">pro</option>
                            <option value="admin">admin</option>
                          </select>
                        </td>

                        <td class="py-3.5 px-3.5 align-top space-y-1.5">
                          <div class="flex flex-wrap items-center gap-1.5">
                            <span
                              class={`px-2 py-0.5 rounded text-xs font-mono font-semibold border ${
                                u.is_active
                                  ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
                                  : "bg-red-500/15 text-red-300 border-red-500/30"
                              }`}
                            >
                              {u.is_active ? "ACTIVE" : "SUSPENDED"}
                            </span>
                            <span
                              class={`px-2 py-0.5 rounded text-xs font-mono border ${
                                u.email_verified
                                  ? "bg-sky-500/10 text-sky-300 border-sky-500/30"
                                  : "bg-amber-500/15 text-amber-300 border-amber-500/30"
                              }`}
                            >
                              {u.email_verified ? "VERIFIED" : "UNVERIFIED"}
                            </span>
                          </div>
                          <div class="text-xs text-slate-400">
                            Login: {formatTs(u.last_login_at)}
                          </div>
                        </td>

                        <td class="py-3.5 px-3.5 align-top font-mono text-xs text-slate-300 space-y-0.5">
                          <div>
                            Req: <span class="text-white font-semibold">{u.request_count}</span> · AI: <span class="text-white font-semibold">{u.ai_chat_count}</span>
                          </div>
                          <div class="text-slate-400">
                            Seen: {formatTs(u.last_seen_at)} · IP: {u.last_ip || "-"}
                          </div>
                          {#if u.last_endpoint}
                            <div class="text-slate-400 truncate max-w-[230px]" title={u.last_endpoint}>
                              {u.last_endpoint}
                            </div>
                          {/if}
                        </td>

                        <td class="py-3.5 pl-3.5 align-top text-right">
                          <div class="inline-flex flex-wrap justify-end gap-1.5">
                            <button
                              type="button"
                              on:click={() => openUserTracker(u)}
                              class="min-h-[34px] px-3 py-1.5 rounded-lg bg-sky-500/15 hover:bg-sky-500/25 border border-sky-500/30 text-sky-200 font-semibold text-xs cursor-pointer"
                            >
                              Track
                            </button>
                            <button
                              type="button"
                              on:click={() => jumpToUserLogs(u.username)}
                              class="min-h-[34px] px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10 text-slate-200 text-xs cursor-pointer"
                            >
                              Logs
                            </button>
                            {#if !u.email_verified}
                              <button
                                type="button"
                                disabled={userMutationBusyId === u.id}
                                on:click={() => handleVerifyEmail(u)}
                                class="min-h-[34px] px-3 py-1.5 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/30 text-emerald-200 text-xs cursor-pointer disabled:opacity-50"
                              >
                                <span class="inline-flex items-center gap-1"><UserCheck size={12} aria-hidden="true" /> Verify</span>
                              </button>
                            {/if}
                            <button
                              type="button"
                              disabled={isPrimarySuperAdmin || userMutationBusyId === u.id}
                              on:click={() => handleToggleActive(u)}
                              class="min-h-[34px] px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10 text-slate-200 text-xs cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
                            >
                              {u.is_active ? ($language === "en" ? "Suspend" : "Nonaktif") : ($language === "en" ? "Activate" : "Aktifkan")}
                            </button>
                            <button
                              type="button"
                              disabled={isPrimarySuperAdmin}
                              on:click={() => (deleteTarget = u)}
                              aria-label={`Delete ${u.username}`}
                              class="min-h-[34px] px-2.5 py-1.5 rounded-lg bg-red-950/30 hover:bg-[#E1242E] border border-red-500/25 text-red-300 hover:text-white cursor-pointer disabled:opacity-30 disabled:cursor-not-allowed"
                            >
                              <Trash size={14} aria-hidden="true" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    {/each}
                  </tbody>
                </table>
              </div>
            {/if}
          </div>
        </section>

        <!-- Section 3: Log Trail -->
        <section id="logs" class="scroll-mt-24 space-y-5">
          <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
            <div>
              <h2 class="text-xl font-bold text-white flex items-center gap-2">
                <FileText size={18} class="text-amber-300" aria-hidden="true" />
                <span>Log Trail</span>
              </h2>
              <p class="text-sm text-slate-400 mt-1">
                {$language === "en"
                  ? "Security audit and AI logs."
                  : "Log audit dan pipeline AI."}
              </p>
            </div>
          </div>

          <div class="rounded-xl border border-white/10 bg-[#0A0E17] p-5 sm:p-6 space-y-5">
            <form on:submit|preventDefault={refreshLogs} class="grid grid-cols-1 sm:grid-cols-5 gap-3.5">
              <div>
                <label for="log-source" class="block text-xs font-medium text-slate-400 mb-1.5">Source</label>
                <select
                  id="log-source"
                  bind:value={logSource}
                  on:change={refreshLogs}
                  class="w-full min-h-[42px] px-3.5 py-2.5 rounded-lg bg-[#060911] border border-white/10 text-sm text-white cursor-pointer"
                >
                  <option value="all">All Logs</option>
                  <option value="audit">Security Audit</option>
                  <option value="system">System Pipeline</option>
                </select>
              </div>

              <div>
                <label for="log-level" class="block text-xs font-medium text-slate-400 mb-1.5">Level</label>
                <select
                  id="log-level"
                  bind:value={logLevel}
                  on:change={refreshLogs}
                  class="w-full min-h-[42px] px-3.5 py-2.5 rounded-lg bg-[#060911] border border-white/10 text-sm text-white cursor-pointer"
                >
                  <option value="all">All Levels</option>
                  <option value="INFO">INFO</option>
                  <option value="WARNING">WARNING</option>
                  <option value="ERROR">ERROR</option>
                </select>
              </div>

              <div>
                <label for="log-actor" class="block text-xs font-medium text-slate-400 mb-1.5">Actor</label>
                <input
                  id="log-actor"
                  type="text"
                  bind:value={logActor}
                  placeholder="@username"
                  class="w-full min-h-[42px] px-3.5 py-2.5 rounded-lg bg-[#060911] border border-white/10 text-sm text-white placeholder-slate-500"
                />
              </div>

              <div class="sm:col-span-2">
                <label for="log-search" class="block text-xs font-medium text-slate-400 mb-1.5">
                  {$language === "en" ? "Keyword / Endpoint / IP" : "Kata Kunci / Endpoint / IP"}
                </label>
                <div class="flex gap-2">
                  <input
                    id="log-search"
                    type="text"
                    bind:value={logSearch}
                    placeholder="login.failed, /ai/chat"
                    class="flex-1 min-h-[42px] px-3.5 py-2.5 rounded-lg bg-[#060911] border border-white/10 text-sm text-white placeholder-slate-500"
                  />
                  <button
                    type="submit"
                    disabled={isLoadingLogs}
                    class="min-h-[42px] px-4 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10 text-sm font-semibold text-white cursor-pointer disabled:opacity-50"
                  >
                    {isLoadingLogs ? "..." : ($language === "en" ? "Filter" : "Filter")}
                  </button>
                </div>
              </div>
            </form>

            {#if logs.length === 0}
              <div class="py-8 text-center text-sm text-slate-400 border-t border-white/5">
                {$language === "en" ? "No matching logs." : "Tidak ada log cocok."}
              </div>
            {:else}
              <div class="max-h-[440px] overflow-auto border border-white/5 rounded-lg bg-[#060911] divide-y divide-white/5 font-mono text-[13px] leading-[18px]">
                {#each logs as entry (entry.id)}
                  <div class="px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2 hover:bg-white/[0.02]">
                    <div class="min-w-0 space-y-1">
                      <div class="flex flex-wrap items-center gap-2">
                        <span class="text-slate-400 text-xs">{formatTs(entry.ts)}</span>
                        <span
                          class={`px-2 py-0.5 rounded text-xs font-bold ${
                            entry.level === "ERROR"
                              ? "bg-red-500/20 text-red-300"
                              : entry.level === "WARNING"
                                ? "bg-amber-500/20 text-amber-300"
                                : "bg-emerald-500/15 text-emerald-300"
                          }`}
                        >
                          {entry.level}
                        </span>
                        <span class="px-2 py-0.5 rounded bg-slate-800 text-slate-300 text-xs">{entry.source}</span>
                        <span class="text-white font-semibold">{entry.action}</span>
                        {#if entry.actor_username}
                          <span class="text-sky-300">@{entry.actor_username}</span>
                        {/if}
                        {#if entry.target_identifier && entry.target_identifier !== entry.actor_username}
                          <span class="text-slate-400">-> {entry.target_identifier}</span>
                        {/if}
                      </div>
                      <div class="text-slate-300 text-xs break-words">{entry.summary}</div>
                    </div>
                    {#if entry.ip_address}
                      <span class="shrink-0 text-slate-400 text-xs">IP {entry.ip_address}</span>
                    {/if}
                  </div>
                {/each}
              </div>
            {/if}
          </div>
        </section>

        <!-- Section 4: Models Used & Telemetry -->
        <section id="ai-models" class="scroll-mt-24 space-y-5">
          <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
            <div>
              <h2 class="text-xl font-bold text-white flex items-center gap-2">
                <Cpu size={18} class="text-emerald-400" aria-hidden="true" />
                <span>{$language === "en" ? "AI Models" : "Model AI"}</span>
              </h2>
              <p class="text-sm text-slate-400 mt-1">
                {$language === "en"
                  ? "Active domain models and calls."
                  : "Model aktif dan riwayat panggil."}
              </p>
            </div>
            <button
              type="button"
              disabled={isDiscoveringModels}
              on:click={handleDiscoverModels}
              class="min-h-[40px] px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 border border-white/10 text-sm font-semibold text-white cursor-pointer disabled:opacity-50 shrink-0"
            >
              {isDiscoveringModels
                ? ($language === "en" ? "Loading..." : "Memuat...")
                : ($language === "en" ? "Gateway Models" : "Model Gateway")}
            </button>
          </div>

          {#if aiSetup}
            <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <!-- Effective Domain -> Gateway -> Model -->
              <div class="rounded-xl border border-white/10 bg-[#0A0E17] p-5 sm:p-6 space-y-3">
                <h3 class="text-sm font-semibold text-white">
                  {$language === "en" ? "Domain Models" : "Model per Domain"}
                </h3>
                <div class="overflow-x-auto">
                  <table class="w-full text-left text-[13px] leading-[18px] border-collapse">
                    <thead>
                      <tr class="text-xs font-mono text-slate-400 border-b border-white/10">
                        <th class="py-2.5 pr-3">Domain</th>
                        <th class="py-2.5 px-3">Router</th>
                        <th class="py-2.5 pl-3">Model</th>
                      </tr>
                    </thead>
                    <tbody class="divide-y divide-white/5 font-mono text-xs">
                      {#each aiSetup.domain_resolution as d}
                        <tr>
                          <td class="py-3 pr-3 text-white font-semibold uppercase">{d.domain}</td>
                          <td class="py-3 px-3 text-sky-300">{d.resolved_router}</td>
                          <td class="py-3 pl-3 text-emerald-300 break-all">{d.active_model}</td>
                        </tr>
                      {/each}
                    </tbody>
                  </table>
                </div>
              </div>

              <!-- Observed Model Usage Telemetry -->
              <div class="rounded-xl border border-white/10 bg-[#0A0E17] p-5 sm:p-6 space-y-3">
                <h3 class="text-sm font-semibold text-white">
                  {$language === "en" ? "Model Usage" : "Pemakaian Model"}
                </h3>
                {#if aiSetup.model_usage_stats.length === 0}
                  <p class="text-sm text-slate-400 py-4">
                    {$language === "en"
                      ? "No AI calls yet."
                      : "Belum ada pemakaian AI."}
                  </p>
                {:else}
                  <div class="overflow-x-auto">
                    <table class="w-full text-left text-[13px] leading-[18px] border-collapse">
                      <thead>
                        <tr class="text-xs font-mono text-slate-400 border-b border-white/10">
                          <th class="py-2.5 pr-3">Model</th>
                          <th class="py-2.5 px-3">Calls</th>
                          <th class="py-2.5 px-3">OK / Err</th>
                          <th class="py-2.5 pl-3">Avg</th>
                        </tr>
                      </thead>
                      <tbody class="divide-y divide-white/5 font-mono text-xs">
                        {#each aiSetup.model_usage_stats as st}
                          <tr>
                            <td class="py-3 pr-3">
                              <span class="text-sky-300">{st.router}</span>
                              <div class="text-white break-all">{st.model}</div>
                            </td>
                            <td class="py-3 px-3 text-white font-semibold">{st.calls}</td>
                            <td class="py-3 px-3">
                              <span class="text-emerald-300">{st.success_calls}</span> / <span class="text-red-300">{st.failed_calls}</span>
                            </td>
                            <td class="py-3 pl-3 text-slate-300">{st.avg_latency_ms}ms</td>
                          </tr>
                        {/each}
                      </tbody>
                    </table>
                  </div>
                {/if}
              </div>
            </div>

            {#if aiSetup.recent_model_calls.length > 0}
              <div class="rounded-xl border border-white/10 bg-[#0A0E17] p-5 sm:p-6 space-y-3">
                <h3 class="text-sm font-semibold text-white">
                  {$language === "en" ? "Recent Calls" : "Panggilan Terbaru"}
                </h3>
                <div class="overflow-x-auto">
                  <table class="w-full text-left text-[13px] leading-[18px] border-collapse min-w-[680px]">
                    <thead>
                      <tr class="text-xs font-mono text-slate-400 border-b border-white/10">
                        <th class="py-2.5 pr-3">Time</th>
                        <th class="py-2.5 px-3">Domain</th>
                        <th class="py-2.5 px-3">Router</th>
                        <th class="py-2.5 px-3">Model</th>
                        <th class="py-2.5 px-3">User</th>
                        <th class="py-2.5 pl-3 text-right">Latency</th>
                      </tr>
                    </thead>
                    <tbody class="divide-y divide-white/5 font-mono text-xs">
                      {#each aiSetup.recent_model_calls as rc}
                        <tr>
                          <td class="py-3 pr-3 text-slate-400">{formatTs(rc.ts)}</td>
                          <td class="py-3 px-3 text-slate-200">{rc.domain}</td>
                          <td class="py-3 px-3 text-sky-300">{rc.router}</td>
                          <td class="py-3 px-3 text-emerald-300">{rc.actual_model}</td>
                          <td class="py-3 px-3 text-slate-300">{rc.username ? `@${rc.username}` : "system"}</td>
                          <td class="py-3 pl-3 text-right">
                            <span class={rc.success ? "text-slate-200" : "text-red-300"}>
                              {rc.success ? `${rc.latency_ms}ms` : "ERR"}
                            </span>
                          </td>
                        </tr>
                      {/each}
                    </tbody>
                  </table>
                </div>
              </div>
            {/if}

            {#if discoveredModels.length > 0}
              <div class="rounded-xl border border-white/10 bg-[#0A0E17] p-5 sm:p-6 space-y-3">
                <h3 class="text-sm font-semibold text-white">
                  {$language === "en" ? "Gateway Catalog" : "Model Gateway"}
                </h3>
                <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
                  {#each discoveredModels as gw}
                    <div class="rounded-lg border border-white/10 bg-[#060911] p-4 space-y-2.5">
                      <div class="flex items-center justify-between text-xs font-mono">
                        <span class="font-bold text-white uppercase">{gw.gateway}</span>
                        <span class={gw.status === "ok" ? "text-emerald-400" : "text-amber-300"}>
                          {gw.status === "ok" ? `${gw.models.length} models` : (gw.error || "error")}
                        </span>
                      </div>
                      <div class="flex flex-wrap gap-1.5 max-h-40 overflow-y-auto">
                        {#each gw.models as mid}
                          <button
                            type="button"
                            on:click={() => applyDiscoveredModel(gw.gateway, mid)}
                            class="px-2.5 py-1 rounded bg-slate-800 hover:bg-[#E1242E] border border-white/10 text-xs font-mono text-slate-200 hover:text-white cursor-pointer transition-colors text-left break-all"
                          >
                            {mid}
                          </button>
                        {/each}
                      </div>
                    </div>
                  {/each}
                </div>
              </div>
            {/if}
          {/if}
        </section>

        <!-- Section 5: AI Setup Form -->
        <section id="ai-setup" class="scroll-mt-24 space-y-5">
          <div>
            <h2 class="text-xl font-bold text-white flex items-center gap-2">
              <SlidersHorizontal size={18} class="text-sky-400" aria-hidden="true" />
              <span>{$language === "en" ? "AI Setup" : "Konfigurasi AI"}</span>
            </h2>
            <p class="text-sm text-slate-400 mt-1">
              {$language === "en"
                ? "Synced across API and worker."
                : "Sinkron ke API dan worker."}
            </p>
          </div>

          {#if aiFeedback}
            <div
              role="status"
              class={`rounded-xl border px-5 py-3.5 text-sm flex items-center gap-2 ${
                aiFeedback.type === "ok"
                  ? "border-emerald-500/30 bg-emerald-950/30 text-emerald-200"
                  : "border-red-500/30 bg-red-950/30 text-red-200"
              }`}
            >
              <span>{aiFeedback.text}</span>
            </div>
          {/if}

          <form on:submit|preventDefault={handleSaveAiSetup} class="rounded-xl border border-white/10 bg-[#0A0E17] p-5 sm:p-6 space-y-5">
            <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              <div>
                <label for="cfg-engine" class="block text-xs font-medium text-slate-300 mb-1.5">DEFAULT_ANALYSIS_ENGINE</label>
                <select id="cfg-engine" bind:value={aiForm.default_analysis_engine} class="w-full min-h-[42px] px-3.5 py-2.5 rounded-lg bg-[#060911] border border-white/10 text-sm font-mono text-white cursor-pointer">
                  {#each ENGINE_OPTIONS as opt}<option value={opt}>{opt}</option>{/each}
                </select>
              </div>

              <div>
                <label for="cfg-global" class="block text-xs font-medium text-slate-300 mb-1.5">AI_ROUTER_MODE · Global</label>
                <select id="cfg-global" bind:value={aiForm.ai_router_mode} class="w-full min-h-[42px] px-3.5 py-2.5 rounded-lg bg-[#060911] border border-white/10 text-sm font-mono text-white cursor-pointer">
                  {#each ROUTER_OPTIONS as opt}<option value={opt}>{opt}</option>{/each}
                </select>
              </div>

              <div>
                <label for="cfg-ihsg" class="block text-xs font-medium text-slate-300 mb-1.5">IHSG_AI_ROUTER_MODE</label>
                <select id="cfg-ihsg" bind:value={aiForm.ihsg_ai_router_mode} class="w-full min-h-[42px] px-3.5 py-2.5 rounded-lg bg-[#060911] border border-white/10 text-sm font-mono text-white cursor-pointer">
                  {#each ROUTER_OPTIONS as opt}<option value={opt}>{opt}</option>{/each}
                </select>
              </div>

              <div>
                <label for="cfg-xau" class="block text-xs font-medium text-slate-300 mb-1.5">XAU_AI_ROUTER_MODE · Gold</label>
                <select id="cfg-xau" bind:value={aiForm.xau_ai_router_mode} class="w-full min-h-[42px] px-3.5 py-2.5 rounded-lg bg-[#060911] border border-white/10 text-sm font-mono text-white cursor-pointer">
                  {#each ROUTER_OPTIONS as opt}<option value={opt}>{opt}</option>{/each}
                </select>
              </div>

              <div>
                <label for="cfg-stocks" class="block text-xs font-medium text-slate-300 mb-1.5">STOCKS_AI_ROUTER_MODE</label>
                <select id="cfg-stocks" bind:value={aiForm.stocks_ai_router_mode} class="w-full min-h-[42px] px-3.5 py-2.5 rounded-lg bg-[#060911] border border-white/10 text-sm font-mono text-white cursor-pointer">
                  {#each ROUTER_OPTIONS as opt}<option value={opt}>{opt}</option>{/each}
                </select>
              </div>

              <div>
                <label for="cfg-broadcast" class="block text-xs font-medium text-slate-300 mb-1.5">BROADCAST_AI_ROUTER_MODE</label>
                <select id="cfg-broadcast" bind:value={aiForm.broadcast_ai_router_mode} class="w-full min-h-[42px] px-3.5 py-2.5 rounded-lg bg-[#060911] border border-white/10 text-sm font-mono text-white cursor-pointer">
                  {#each ROUTER_OPTIONS as opt}<option value={opt}>{opt}</option>{/each}
                </select>
              </div>

              <div>
                <label for="cfg-hermes-mode" class="block text-xs font-medium text-slate-300 mb-1.5">HERMES_DEEP_ROUTER_MODE</label>
                <select id="cfg-hermes-mode" bind:value={aiForm.hermes_deep_router_mode} class="w-full min-h-[42px] px-3.5 py-2.5 rounded-lg bg-[#060911] border border-white/10 text-sm font-mono text-white cursor-pointer">
                  {#each ROUTER_OPTIONS as opt}<option value={opt}>{opt}</option>{/each}
                </select>
              </div>

              <div>
                <label for="cfg-bifrost-model" class="block text-xs font-medium text-slate-300 mb-1.5">Bifrost · LLM_MODEL_NAME</label>
                <input id="cfg-bifrost-model" type="text" bind:value={aiForm.llm_model_name} required class="w-full min-h-[42px] px-3.5 py-2.5 rounded-lg bg-[#060911] border border-white/10 text-sm font-mono text-white" />
              </div>

              <div>
                <label for="cfg-nine-model" class="block text-xs font-medium text-slate-300 mb-1.5">9Router · NINE_ROUTER_MODEL</label>
                <input id="cfg-nine-model" type="text" bind:value={aiForm.nine_router_model} required class="w-full min-h-[42px] px-3.5 py-2.5 rounded-lg bg-[#060911] border border-white/10 text-sm font-mono text-white" />
              </div>

              <div>
                <label for="cfg-hermes-model" class="block text-xs font-medium text-slate-300 mb-1.5">Hermes · HERMES_MODEL</label>
                <input id="cfg-hermes-model" type="text" bind:value={aiForm.hermes_model} required class="w-full min-h-[42px] px-3.5 py-2.5 rounded-lg bg-[#060911] border border-white/10 text-sm font-mono text-white" />
              </div>
            </div>

            <div class="pt-4 border-t border-white/5 flex flex-wrap items-center justify-between gap-3">
              <div class="text-xs text-slate-400">
                {#if aiForm.updated_at}
                  {$language === "en" ? "Saved" : "Disimpan"}: {formatTs(aiForm.updated_at)} · {aiForm.updated_by || "system"}
                {:else}
                  {$language === "en" ? "Default env config." : "Konfigurasi bawaan env."}
                {/if}
              </div>

              <button
                type="submit"
                disabled={isSavingAi}
                class="min-h-[44px] px-5 py-2.5 rounded-lg bg-[#E1242E] hover:bg-[#c81e27] disabled:opacity-50 text-sm font-semibold text-white cursor-pointer transition-colors"
              >
                {isSavingAi
                  ? ($language === "en" ? "Saving..." : "Menyimpan...")
                  : ($language === "en" ? "Save AI Setup" : "Simpan AI Setup")}
              </button>
            </div>
          </form>
        </section>

        <!-- Section 6: Gateway Diagnostics & Failover -->
        <section id="gateways" class="scroll-mt-24 space-y-5">
          <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
            <div>
              <h2 class="text-xl font-bold text-white flex items-center gap-2">
                <Database size={18} class="text-slate-300" aria-hidden="true" />
                <span>{$language === "en" ? "Gateways" : "Gateway"}</span>
              </h2>
              <p class="text-sm text-slate-400 mt-1">
                {$language === "en"
                  ? "Key status and circuit breakers."
                  : "Status key dan circuit breaker."}
              </p>
            </div>

            <button
              type="button"
              disabled={isResettingBreakers}
              on:click={handleResetBreakers}
              class="min-h-[40px] px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 border border-white/10 text-sm font-semibold text-white cursor-pointer disabled:opacity-50 shrink-0"
            >
              {isResettingBreakers
                ? "..."
                : ($language === "en" ? "Reset Breakers" : "Reset Breaker")}
            </button>
          </div>

          {#if aiSetup}
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
              {#each aiSetup.gateways as gw}
                {@const probe = probeResults[gw.gateway]}
                <div class="rounded-xl border border-white/10 bg-[#0A0E17] p-5 sm:p-6 space-y-3">
                  <div class="flex items-start justify-between gap-2">
                    <div>
                      <div class="text-base font-semibold text-white">{gw.label}</div>
                      <div class="text-xs font-mono text-slate-400 break-all">{gw.base_url || "URL not set"}</div>
                    </div>
                    <span
                      class={`px-2 py-0.5 rounded text-xs font-mono border shrink-0 ${
                        gw.circuit_state === "CLOSED"
                          ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
                          : "bg-red-500/15 text-red-300 border-red-500/30"
                      }`}
                    >
                      CB: {gw.circuit_state}
                    </span>
                  </div>

                  <div class="flex flex-wrap items-center gap-3 text-xs font-mono">
                    <span class="text-slate-300">Model: <span class="text-white">{gw.active_model}</span></span>
                    <span class="inline-flex items-center gap-1 text-slate-400">
                      <Key size={13} aria-hidden="true" />
                      {gw.key_status}
                    </span>
                  </div>

                  {#if gw.gateway === "bifrost" || gw.gateway === "9router" || gw.gateway === "hermes"}
                    <div class="pt-3 border-t border-white/5 flex items-center justify-between gap-2">
                      <button
                        type="button"
                        disabled={probingGateway === gw.gateway}
                        on:click={() => handleProbeGateway(gw.gateway === "bifrost" ? "bifrost" : gw.gateway === "9router" ? "9router" : "hermes")}
                        class="min-h-[36px] px-3.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10 text-xs font-semibold text-white cursor-pointer disabled:opacity-50"
                      >
                        {probingGateway === gw.gateway ? "Testing..." : ($language === "en" ? "Test Connection" : "Tes Koneksi")}
                      </button>

                      {#if probe}
                        <span class={`text-xs font-mono ${probe.reachable ? "text-emerald-300" : "text-red-300"}`}>
                          {probe.detail} · {probe.latency_ms}ms
                        </span>
                      {/if}
                    </div>
                  {/if}
                </div>
              {/each}
            </div>
          {/if}
        </section>

        <!-- Section 7: Cache & Qdrant Sector Recaps -->
        <section id="recaps" class="scroll-mt-24 space-y-5">
          <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
            <div>
              <h2 class="text-xl font-bold text-white flex items-center gap-2">
                <Database size={18} class="text-amber-300" aria-hidden="true" />
                <span>{$language === "en" ? "Sector Recaps" : "Rekap Sektor"}</span>
              </h2>
              <p class="text-sm text-slate-400 mt-1">
                {$language === "en"
                  ? "Weekly and monthly cache history synced to Qdrant."
                  : "Histori mingguan dan bulanan ke Qdrant."}
              </p>
            </div>

            <button
              type="button"
              disabled={isSyncingRecaps}
              on:click={handleSyncRecaps}
              class="min-h-[40px] px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 border border-white/10 text-sm font-semibold text-white cursor-pointer disabled:opacity-50 shrink-0"
            >
              {isSyncingRecaps
                ? ($language === "en" ? "Syncing..." : "Menyinkron...")
                : ($language === "en" ? "Sync Recaps" : "Sinkron Rekap")}
            </button>
          </div>

          <div class="rounded-xl border border-white/10 bg-[#0A0E17] p-5 sm:p-6 space-y-5">
            <div class="flex flex-wrap items-center justify-between gap-4">
              <div class="flex flex-wrap items-center gap-4 text-xs font-mono text-slate-300">
                <span>Cache Docs: <strong class="text-white">{sectorRecaps?.total_recap_docs ?? 0}</strong></span>
                <span>Qdrant Points: <strong class="text-emerald-300">{sectorRecaps?.qdrant_sector_recap_points ?? 0}</strong></span>
                <span>Week: <strong class="text-white">{sectorRecaps?.active_week_key || "-"}</strong></span>
              </div>

              <div class="flex flex-wrap items-center gap-2.5">
                <select
                  aria-label="Filter sector recap"
                  bind:value={recapSectorFilter}
                  on:change={refreshSectorRecaps}
                  class="min-h-[38px] px-3 py-1.5 rounded-lg bg-[#060911] border border-white/10 text-sm text-white cursor-pointer"
                >
                  <option value="all">{$language === "en" ? "All sectors" : "Semua sektor"}</option>
                  {#each (sectorRecaps?.sectors || ["idx", "us", "macro", "commodity", "crypto", "btc"]) as sec}
                    <option value={sec}>{sec.toUpperCase()}</option>
                  {/each}
                </select>

                <select
                  aria-label="Filter year recap"
                  bind:value={recapYearFilter}
                  on:change={refreshSectorRecaps}
                  class="min-h-[38px] px-3 py-1.5 rounded-lg bg-[#060911] border border-white/10 text-sm text-white cursor-pointer"
                >
                  <option value="all">{$language === "en" ? "All years" : "Semua tahun"}</option>
                  {#each (sectorRecaps?.years_covered || [2021, 2022, 2023, 2024, 2025, 2026, 2027]) as yr}
                    <option value={String(yr)}>{yr}</option>
                  {/each}
                </select>
              </div>
            </div>

            {#if !sectorRecaps || sectorRecaps.items.length === 0}
              <div class="py-6 text-center text-sm text-slate-400 border-t border-white/5">
                {$language === "en" ? "No synced recaps yet." : "Belum ada rekap tersimpan."}
              </div>
            {:else}
              <div class="overflow-x-auto border-t border-white/5 pt-2">
                <table class="w-full text-left text-[13px] leading-[18px] border-collapse min-w-[680px]">
                  <thead>
                    <tr class="text-xs font-mono uppercase text-slate-400 border-b border-white/10">
                      <th class="py-3 pr-3.5">Period</th>
                      <th class="py-3 px-3.5">Sector</th>
                      <th class="py-3 px-3.5">Return</th>
                      <th class="py-3 px-3.5">Bias</th>
                      <th class="py-3 pl-3.5">Summary</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-white/5">
                    {#each sectorRecaps.items as rc}
                      <tr class="hover:bg-white/[0.02]">
                        <td class="py-3 pr-3.5 font-mono text-xs text-slate-300 whitespace-nowrap">
                          {rc.window} · {rc.period_key}
                        </td>
                        <td class="py-3 px-3.5 font-mono text-xs font-semibold text-white uppercase">{rc.sector}</td>
                        <td class={`py-3 px-3.5 font-mono text-xs font-semibold ${rc.return_pct >= 0 ? "text-emerald-300" : "text-red-300"}`}>
                          {rc.return_pct >= 0 ? `+${rc.return_pct}%` : `${rc.return_pct}%`}
                        </td>
                        <td class="py-3 px-3.5 font-mono text-xs text-slate-200">{rc.decision_hint}</td>
                        <td class="py-3 pl-3.5 text-xs text-slate-300">{rc.ai_statement || rc.summary}</td>
                      </tr>
                    {/each}
                  </tbody>
                </table>
              </div>
            {/if}
          </div>
        </section>
      </main>
    </div>
  {/if}

  <Footer />
</div>

<!-- Per-User Activity Track Modal -->
{#if isLoadingTrack || trackedUserData}
  <div
    class="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4"
    role="dialog"
    aria-modal="true"
    aria-labelledby="track-modal-title"
  >
    <div class="max-w-2xl w-full max-h-[85vh] flex flex-col rounded-xl border border-white/15 bg-[#0A0E17] shadow-2xl overflow-hidden">
      <div class="px-6 py-4 border-b border-white/10 flex items-center justify-between gap-3">
        <div>
          <h3 id="track-modal-title" class="text-base font-bold text-white">
            {#if trackedUserData}
              {$language === "en" ? "Activity Track" : "Jejak Aktivitas"}: @{trackedUserData.user.username}
            {:else}
              {$language === "en" ? "Loading..." : "Memuat..."}
            {/if}
          </h3>
          {#if trackedUserData}
            <p class="text-xs text-slate-400">
              {trackedUserData.user.full_name} · {trackedUserData.user.email || "-"}
            </p>
          {/if}
        </div>
        <button
          type="button"
          on:click={() => (trackedUserData = null)}
          aria-label="Close activity tracker"
          class="min-h-[38px] min-w-[38px] inline-flex items-center justify-center rounded-lg bg-slate-900 hover:bg-slate-800 border border-white/10 text-slate-300 cursor-pointer"
        >
          <X size={16} aria-hidden="true" />
        </button>
      </div>

      {#if trackedUserData}
        <div class="p-6 overflow-y-auto space-y-4">
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div class="rounded-lg border border-white/10 bg-[#060911] p-3.5">
              <div class="text-slate-400 text-xs">Requests</div>
              <div class="text-base font-bold font-mono text-white">{trackedUserData.user.request_count}</div>
            </div>
            <div class="rounded-lg border border-white/10 bg-[#060911] p-3.5">
              <div class="text-slate-400 text-xs">AI Chats</div>
              <div class="text-base font-bold font-mono text-white">{trackedUserData.user.ai_chat_count}</div>
            </div>
            <div class="rounded-lg border border-white/10 bg-[#060911] p-3.5">
              <div class="text-slate-400 text-xs">Last IP</div>
              <div class="text-xs font-mono text-white truncate">{trackedUserData.user.last_ip || "-"}</div>
            </div>
            <div class="rounded-lg border border-white/10 bg-[#060911] p-3.5">
              <div class="text-slate-400 text-xs">Last Seen</div>
              <div class="text-xs font-mono text-white">{formatTs(trackedUserData.user.last_seen_at || trackedUserData.user.last_login_at)}</div>
            </div>
          </div>

          <div class="space-y-2">
            <h4 class="text-xs font-semibold uppercase tracking-[0.04em] text-slate-400">
              {$language === "en" ? "Timeline" : "Timeline"}
            </h4>
            {#if trackedUserData.timeline.length === 0}
              <p class="text-sm text-slate-400 py-4">
                {$language === "en" ? "No activity recorded." : "Belum ada aktivitas."}
              </p>
            {:else}
              <div class="border border-white/10 rounded-lg bg-[#060911] divide-y divide-white/5 font-mono text-xs">
                {#each trackedUserData.timeline as ev}
                  <div class="px-3.5 py-2.5 space-y-1">
                    <div class="flex flex-wrap items-center justify-between gap-2">
                      <span class="text-white font-semibold">{ev.action}</span>
                      <span class="text-slate-400">{formatTs(ev.ts)}</span>
                    </div>
                    <div class="flex flex-wrap items-center gap-2 text-slate-300">
                      <span class="px-1.5 py-0.5 rounded bg-slate-800 text-xs">{ev.source}</span>
                      {#if ev.model_used}
                        <span class="text-emerald-300">{ev.model_used}</span>
                      {/if}
                      {#if ev.ip_address}
                        <span class="text-slate-400">IP {ev.ip_address}</span>
                      {/if}
                      {#if ev.latency_ms !== null}
                        <span class="text-slate-400">{ev.latency_ms}ms</span>
                      {/if}
                      {#if ev.detail}
                        <span class="text-slate-400">{ev.detail}</span>
                      {/if}
                    </div>
                  </div>
                {/each}
              </div>
            {/if}
          </div>
        </div>
      {/if}
    </div>
  </div>
{/if}

<!-- Delete Account Confirmation Modal -->
{#if deleteTarget}
  <div
    class="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4"
    role="dialog"
    aria-modal="true"
    aria-labelledby="delete-modal-title"
  >
    <div class="max-w-md w-full rounded-xl border border-red-500/30 bg-[#0A0E17] p-6 space-y-4 shadow-2xl">
      <h3 id="delete-modal-title" class="text-base font-bold text-white">
        {$language === "en" ? "Delete Account" : "Hapus Akun"}
      </h3>
      <p class="text-sm text-slate-300 leading-relaxed">
        {$language === "en"
          ? `Permanently delete @${deleteTarget.username}?`
          : `Hapus permanen akun @${deleteTarget.username}?`}
      </p>
      <div class="flex justify-end gap-2 pt-2">
        <button
          type="button"
          on:click={() => (deleteTarget = null)}
          class="min-h-[40px] px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10 text-sm font-semibold text-white cursor-pointer"
        >
          {$language === "en" ? "Cancel" : "Batal"}
        </button>
        <button
          type="button"
          disabled={isDeletingUser}
          on:click={confirmDeleteUser}
          class="min-h-[40px] px-4 py-2 rounded-lg bg-[#E1242E] hover:bg-[#c81e27] disabled:opacity-50 text-sm font-semibold text-white cursor-pointer"
        >
          {isDeletingUser ? "..." : ($language === "en" ? "Delete" : "Hapus")}
        </button>
      </div>
    </div>
  </div>
{/if}

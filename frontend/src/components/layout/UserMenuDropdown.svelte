<script lang="ts">
  import { onMount, onDestroy } from "svelte";
  import { goto } from "$app/navigation";
  import { page } from "$app/stores";
  import { t } from "../../lib/i18n";
  import {
    authState,
    isProtectedRoute,
    performLogout,
  } from "../../controllers/authController";
  import {
    UserCircle,
    SignIn,
    UserPlus,
    SignOut,
    GearSix,
    TerminalWindow,
  } from "phosphor-svelte";

  export let variant: "landing" | "dashboard" = "dashboard";

  let menuOpen = false;
  let rootEl: HTMLDivElement | null = null;

  $: account = $authState.account;
  $: roleLower = (account?.role || "member").toLowerCase();
  $: isSuperAdmin =
    $authState.authenticated &&
    (account?.username || "").trim().toLowerCase() === "ternakautomation";
  $: roleBadgeClass =
    roleLower === "admin"
      ? "bg-[#E1242E]/15 text-[#E1242E] border-[#E1242E]/40"
      : roleLower === "pro"
        ? "bg-amber-500/15 text-amber-300 border-amber-500/35"
        : "bg-emerald-500/15 text-emerald-300 border-emerald-500/35";

  function handleDocClick(e: MouseEvent): void {
    if (menuOpen && rootEl && !rootEl.contains(e.target as Node)) {
      menuOpen = false;
    }
  }

  onMount(() => {
    if (typeof document !== "undefined") {
      document.addEventListener("click", handleDocClick);
    }
  });

  onDestroy(() => {
    if (typeof document !== "undefined") {
      document.removeEventListener("click", handleDocClick);
    }
  });

  async function handleLogout(): Promise<void> {
    menuOpen = false;
    await performLogout();
    if (isProtectedRoute($page.url.pathname)) {
      await goto("/login", { replaceState: true });
    }
  }
</script>

<div bind:this={rootEl} class="relative inline-flex items-center">
  <button
    type="button"
    on:click|stopPropagation={() => (menuOpen = !menuOpen)}
    aria-haspopup="menu"
    aria-expanded={menuOpen}
    aria-label={$t("auth.menu.accountInfo")}
    title={account ? account.full_name : $t("auth.menu.accountInfo")}
    class={`inline-flex items-center justify-center rounded-xl border transition-all cursor-pointer p-1.5 min-h-[34px] min-w-[34px] ${
      variant === "landing"
        ? "border-slate-700 bg-slate-800/80 text-white hover:border-[#E1242E]"
        : "border-white/10 bg-slate-900 hover:bg-slate-800 text-white shadow-sm"
    }`}
  >
    <UserCircle
      size={20}
      weight={$authState.authenticated ? "fill" : "regular"}
      class={$authState.authenticated ? "text-[#E1242E]" : "text-slate-300"}
    />
  </button>

  {#if menuOpen}
    <div
      role="menu"
      class="absolute right-0 top-full mt-2 w-72 rounded-xl bg-[#0A0E17] border border-white/10 shadow-2xl p-3.5 z-50 text-left space-y-3"
    >
      {#if $authState.authenticated && account}
        <!-- Account Identity & Role Badge -->
        <div class="pb-3 border-b border-white/10 space-y-1.5">
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0">
              <p class="text-xs font-bold text-white truncate">
                {account.full_name}
              </p>
              <p class="text-[11px] font-mono text-slate-400 truncate">
                @{account.username}
              </p>
            </div>
            <span
              class={`shrink-0 inline-flex items-center px-2 py-0.5 rounded border text-[10px] font-extrabold tracking-wider uppercase ${roleBadgeClass}`}
            >
              {account.role_badge || roleLower.toUpperCase()}
            </span>
          </div>

          <!-- <div class="text-[11px] text-slate-400 space-y-0.5 pt-1">
            <div class="flex items-center justify-between gap-2">
              <span class="text-slate-500">{$t("auth.menu.emailLabel")}:</span>
              <span class="truncate text-slate-300 font-mono">{account.email || $t("auth.menu.notSet")}</span>
            </div>
            <div class="flex items-center justify-between gap-2">
              <span class="text-slate-500">{$t("auth.menu.phoneLabel")}:</span>
              <span class="truncate text-slate-300 font-mono">{account.phone_number || $t("auth.menu.notSet")}</span>
            </div>
          </div> -->
        </div>

        <!-- Actions: uniform flat rows sharing container background -->
        <div class="space-y-1 pt-0.5">
          {#if isSuperAdmin}
            <a
              href="/admin"
              on:click={() => (menuOpen = false)}
              class="w-full min-h-[38px] px-3 py-2 rounded-lg bg-transparent hover:bg-white/5 text-xs font-semibold text-slate-200 hover:text-white flex items-center gap-2.5 transition-colors"
            >
              <TerminalWindow size={15} class="text-[#E1242E]" aria-hidden="true" />
              <span>{$t("auth.menu.superAdmin")}</span>
            </a>
          {/if}

          <a
            href="/account"
            on:click={() => (menuOpen = false)}
            class="w-full min-h-[38px] px-3 py-2 rounded-lg bg-transparent hover:bg-white/5 text-xs font-semibold text-slate-200 hover:text-white flex items-center gap-2.5 transition-colors"
          >
            <GearSix size={15} class="text-slate-400" />
            <span>{$t("auth.menu.editAccount")}</span>
          </a>

          <button
            type="button"
            on:click={handleLogout}
            class="w-full min-h-[38px] px-3 py-2 rounded-lg bg-transparent hover:bg-white/5 text-xs font-semibold text-slate-300 hover:text-red-400 flex items-center gap-2.5 transition-colors cursor-pointer"
          >
            <SignOut size={15} class="text-red-400" />
            <span>{$t("auth.menu.logout")}</span>
          </button>
        </div>
      {:else}
        <div class="space-y-1.5">
          <p class="text-[11px] text-slate-400 px-1 pb-1 font-medium">
            {$t("auth.menu.accountInfo")}
          </p>
          <a
            href="/login"
            on:click={() => (menuOpen = false)}
            class="w-full min-h-[40px] px-3 py-2 rounded-lg bg-[#E1242E] hover:bg-[#c81e27] text-xs font-semibold text-white flex items-center gap-2 transition-colors"
          >
            <SignIn size={15} />
            <span>{$t("auth.menu.login")}</span>
          </a>
          <a
            href="/register"
            on:click={() => (menuOpen = false)}
            class="w-full min-h-[40px] px-3 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 border border-white/10 text-xs font-semibold text-slate-200 flex items-center gap-2 transition-colors"
          >
            <UserPlus size={15} />
            <span>{$t("auth.menu.register")}</span>
          </a>
        </div>
      {/if}
    </div>
  {/if}
</div>

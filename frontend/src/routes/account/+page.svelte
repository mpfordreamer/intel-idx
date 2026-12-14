<script lang="ts">
  import { onMount, tick } from "svelte";
  import { t } from "../../lib/i18n";
  import DashboardNavbar from "../../components/layout/DashboardNavbar.svelte";
  import Footer from "../../components/layout/Footer.svelte";
  import {
    authState,
    applyAccountUpdate,
  } from "../../controllers/authController";
  import { updateProfileInfo } from "../../services/authService";
  import {
    UserCircle,
    CircleNotch,
    CheckCircle,
    WarningCircle,
  } from "phosphor-svelte";

  let fullName = "";
  let email = "";
  let phoneNumber = "";
  let hydratedAccountId: number | null = null;
  let fullNameInput: HTMLInputElement | null = null;

  let isEditingProfile = false;
  let savingProfile = false;
  let profileMsg: { type: "ok" | "err"; text: string } | null = null;

  $: account = $authState.account;
  $: if (account && account.id !== hydratedAccountId) {
    fullName = account.full_name || "";
    email = account.email || "";
    phoneNumber = account.phone_number || "";
    hydratedAccountId = account.id;
  }

  $: roleLower = (account?.role || "member").toLowerCase();
  $: roleBadgeClass =
    roleLower === "admin"
      ? "bg-[#E1242E]/15 text-[#E1242E] border-[#E1242E]/40"
      : roleLower === "pro"
        ? "bg-amber-500/15 text-amber-300 border-amber-500/35"
        : "bg-emerald-500/15 text-emerald-300 border-emerald-500/35";

  onMount(() => {
    if ($authState.account) {
      fullName = $authState.account.full_name || "";
      email = $authState.account.email || "";
      phoneNumber = $authState.account.phone_number || "";
      hydratedAccountId = $authState.account.id;
    }
  });

  async function enableEditMode(): Promise<void> {
    if (isEditingProfile) return;
    profileMsg = null;
    isEditingProfile = true;
    await tick();
    fullNameInput?.focus();
  }

  async function handleSaveProfile(): Promise<void> {
    if (!isEditingProfile || savingProfile) return;
    profileMsg = null;
    savingProfile = true;
    try {
      const res = await updateProfileInfo({
        full_name: fullName.trim(),
        email: email.trim() || null,
        phone_number: phoneNumber.trim() || null,
      });
      applyAccountUpdate(res.account);
      isEditingProfile = false;
      profileMsg = { type: "ok", text: $t("auth.account.profileSaved") };
    } catch (err: any) {
      profileMsg = {
        type: "err",
        text: err?.message || "Failed updating profile",
      };
    } finally {
      savingProfile = false;
    }
  }
</script>

<svelte:head>
  <title>{$t("auth.account.title")} | AlterAI Market ID</title>
</svelte:head>

<div class="min-h-screen bg-[#090D16] text-white flex flex-col font-inter">
  <DashboardNavbar />

  <main class="flex-1 flex items-center justify-center px-4 py-8 sm:py-12">
    <div class="w-full max-w-xl">
      <div class="text-center mb-6">
        <h1
          class="text-2xl font-semibold text-white mb-2 font-outfit tracking-tight"
        >
          {$t("auth.account.title")}
        </h1>
      </div>

      {#if account}
        <section
          class="p-4 sm:p-8 rounded-lg border border-white/10 bg-[#0A0E17] shadow-sm space-y-5"
        >
          <div
            class="flex items-center justify-between gap-3 pb-3 border-b border-white/5"
          >
            <div class="flex items-center gap-2">
              <UserCircle size={20} class="text-[#E1242E]" />
              <h2 class="text-sm font-bold text-white font-outfit">
                {$t("auth.account.profileSection")}
              </h2>
            </div>

            <span
              class={`inline-flex items-center px-2.5 py-0.5 rounded border text-[11px] font-extrabold tracking-wider uppercase ${roleBadgeClass}`}
            >
              {account.role_badge || roleLower.toUpperCase()}
            </span>
          </div>

          {#if profileMsg}
            <div
              role="status"
              class={`rounded-lg p-3 text-sm flex items-center gap-2 border ${
                profileMsg.type === "ok"
                  ? "bg-emerald-950/30 border-emerald-500/30 text-emerald-300"
                  : "bg-red-900/20 border-red-500/30 text-red-300"
              }`}
            >
              {#if profileMsg.type === "ok"}
                <CheckCircle size={17} class="shrink-0" />
              {:else}
                <WarningCircle size={17} class="shrink-0" />
              {/if}
              <span>{profileMsg.text}</span>
            </div>
          {/if}

          <form on:submit|preventDefault={handleSaveProfile} class="space-y-4">
            <div>
              <label
                for="acc-fullname"
                class="block text-xs font-semibold text-slate-300 mb-1.5"
              >
                {$t("auth.account.fullName")}
              </label>
              <input
                bind:this={fullNameInput}
                id="acc-fullname"
                type="text"
                bind:value={fullName}
                disabled={!isEditingProfile}
                required
                class={`w-full min-h-[44px] px-4 py-2.5 rounded-xl border text-sm transition-colors focus:outline-none ${
                  isEditingProfile
                    ? "bg-[#060911] border-white/10 text-white focus:border-[#E1242E]"
                    : "bg-[#060911]/60 border-white/5 text-slate-300 cursor-not-allowed"
                }`}
              />
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label
                  for="acc-username"
                  class="block text-xs font-semibold text-slate-400 mb-1.5"
                >
                  {$t("auth.account.username")}
                </label>
                <input
                  id="acc-username"
                  type="text"
                  value={account.username}
                  disabled
                  class="w-full min-h-[44px] px-4 py-2.5 rounded-xl bg-[#060911]/60 border border-white/5 text-sm text-slate-400 font-mono cursor-not-allowed"
                />
              </div>

              <div>
                <label
                  for="acc-phone"
                  class="block text-xs font-semibold text-slate-300 mb-1.5"
                >
                  {$t("auth.account.phone")}
                </label>
                <input
                  id="acc-phone"
                  type="tel"
                  bind:value={phoneNumber}
                  disabled={!isEditingProfile}
                  placeholder={$t("auth.register.phonePlaceholder")}
                  class={`w-full min-h-[44px] px-4 py-2.5 rounded-xl border text-sm placeholder-slate-500 transition-colors focus:outline-none ${
                    isEditingProfile
                      ? "bg-[#060911] border-white/10 text-white focus:border-[#E1242E]"
                      : "bg-[#060911]/60 border-white/5 text-slate-300 cursor-not-allowed"
                  }`}
                />
              </div>
            </div>

            <div>
              <label
                for="acc-email"
                class="block text-xs font-semibold text-slate-300 mb-1.5"
              >
                {$t("auth.account.email")}
              </label>
              <input
                id="acc-email"
                type="email"
                bind:value={email}
                disabled={!isEditingProfile}
                placeholder={$t("auth.register.emailPlaceholder")}
                class={`w-full min-h-[44px] px-4 py-2.5 rounded-xl border text-sm placeholder-slate-500 transition-colors focus:outline-none ${
                  isEditingProfile
                    ? "bg-[#060911] border-white/10 text-white focus:border-[#E1242E]"
                    : "bg-[#060911]/60 border-white/5 text-slate-300 cursor-not-allowed"
                }`}
              />
            </div>

            <div class="grid grid-cols-3 sm:flex sm:flex-nowrap sm:items-center sm:justify-end gap-1.5 sm:gap-2.5 pt-2">
              <a
                href="/account/password"
                class="min-w-0 min-h-[44px] px-1.5 sm:px-3.5 py-2 sm:py-2.5 rounded-xl bg-slate-900/80 hover:bg-slate-800 border border-white/15 hover:border-white/30 text-slate-200 hover:text-white text-[11px] leading-tight sm:text-xs md:text-sm font-semibold text-center transition-all inline-flex items-center justify-center sm:whitespace-nowrap"
              >
                <span>{$t("auth.account.savePassword")}</span>
              </a>

              <button
                type="button"
                on:click={enableEditMode}
                disabled={isEditingProfile}
                class="min-w-0 min-h-[44px] px-1.5 sm:px-3.5 py-2 sm:py-2.5 rounded-xl bg-slate-900/80 hover:bg-slate-800 border border-white/15 hover:border-white/30 disabled:opacity-45 disabled:cursor-not-allowed text-slate-200 hover:text-white text-[11px] leading-tight sm:text-xs md:text-sm font-semibold text-center transition-all inline-flex items-center justify-center cursor-pointer sm:whitespace-nowrap"
              >
                <span>{$t("auth.account.editProfile")}</span>
              </button>

              <button
                type="submit"
                disabled={!isEditingProfile || savingProfile}
                class="min-w-0 min-h-[44px] px-1.5 sm:px-3.5 py-2 sm:py-2.5 rounded-xl bg-[#E1242E] hover:bg-[#c81e27] disabled:opacity-45 disabled:cursor-not-allowed text-white text-[11px] leading-tight sm:text-xs md:text-sm font-semibold text-center transition-all inline-flex items-center justify-center gap-1.5 cursor-pointer sm:whitespace-nowrap"
              >
                {#if savingProfile}
                  <CircleNotch size={16} class="animate-spin shrink-0" />
                  <span>{$t("auth.account.savingProfile")}</span>
                {:else}
                  <span>{$t("auth.account.saveProfile")}</span>
                {/if}
              </button>
            </div>
          </form>
        </section>
      {/if}
    </div>
  </main>

  <Footer />
</div>

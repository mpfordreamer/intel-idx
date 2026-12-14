<script lang="ts">
  import { t } from "../../../lib/i18n";
  import DashboardNavbar from "../../../components/layout/DashboardNavbar.svelte";
  import Footer from "../../../components/layout/Footer.svelte";
  import { authState, applySession } from "../../../controllers/authController";
  import { changeAccountPassword } from "../../../services/authService";
  import {
    Key,
    Eye,
    EyeSlash,
    CircleNotch,
    CheckCircle,
    WarningCircle,
  } from "phosphor-svelte";

  let currentPassword = "";
  let newPassword = "";
  let confirmNewPassword = "";

  let showCurrentPwd = false;
  let showNewPwd = false;
  let savingPassword = false;
  let passwordMsg: { type: "ok" | "err"; text: string } | null = null;

  $: account = $authState.account;

  async function handleChangePassword(): Promise<void> {
    passwordMsg = null;
    if (newPassword !== confirmNewPassword) {
      passwordMsg = { type: "err", text: $t("auth.register.passwordMismatch") };
      return;
    }
    savingPassword = true;
    try {
      const res = await changeAccountPassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      applySession(res);
      currentPassword = "";
      newPassword = "";
      confirmNewPassword = "";
      passwordMsg = { type: "ok", text: $t("auth.account.passwordSaved") };
    } catch (err: any) {
      passwordMsg = { type: "err", text: err?.message || "Failed changing password" };
    } finally {
      savingPassword = false;
    }
  }
</script>

<svelte:head>
  <title>{$t("auth.account.passwordSection")} | AlterAI Market ID</title>
</svelte:head>

<div class="min-h-screen bg-[#090D16] text-white flex flex-col font-inter">
  <DashboardNavbar />

  <main class="flex-1 flex items-center justify-center px-4 py-8 sm:py-12">
    <div class="w-full max-w-lg">
      <div class="text-center mb-6">
        <h1 class="text-2xl font-semibold text-white mb-2 font-outfit tracking-tight">
          {$t("auth.account.passwordSection")}
        </h1>
        <p class="text-sm text-slate-400">
          {$t("auth.account.passwordPageSubtitle")}
        </p>
      </div>

      {#if account}
        <section class="p-6 sm:p-8 rounded-lg border border-white/10 bg-[#0A0E17] shadow-sm space-y-5">
          <div class="flex items-center gap-2 pb-3 border-b border-white/5">
            <Key size={18} class="text-amber-400" />
            <h2 class="text-sm font-bold text-white font-outfit">
              {$t("auth.account.passwordSection")}
            </h2>
          </div>

          {#if passwordMsg}
            <div
              role="status"
              class={`rounded-lg p-3 text-sm flex items-center gap-2 border ${
                passwordMsg.type === "ok"
                  ? "bg-emerald-950/30 border-emerald-500/30 text-emerald-300"
                  : "bg-red-900/20 border-red-500/30 text-red-300"
              }`}
            >
              {#if passwordMsg.type === "ok"}
                <CheckCircle size={17} class="shrink-0" />
              {:else}
                <WarningCircle size={17} class="shrink-0" />
              {/if}
              <span>{passwordMsg.text}</span>
            </div>
          {/if}

          <form on:submit|preventDefault={handleChangePassword} class="space-y-4">
            <div>
              <label for="acc-cur-pwd" class="block text-xs font-semibold text-slate-300 mb-1.5">
                {$t("auth.account.currentPassword")}
              </label>
              <div class="relative">
                {#if showCurrentPwd}
                  <input
                    id="acc-cur-pwd"
                    type="text"
                    bind:value={currentPassword}
                    required
                    class="w-full min-h-[44px] pl-4 pr-12 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white focus:outline-none focus:border-[#E1242E] transition-colors"
                  />
                {:else}
                  <input
                    id="acc-cur-pwd"
                    type="password"
                    bind:value={currentPassword}
                    required
                    class="w-full min-h-[44px] pl-4 pr-12 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white focus:outline-none focus:border-[#E1242E] transition-colors"
                  />
                {/if}
                <button
                  type="button"
                  on:click={() => (showCurrentPwd = !showCurrentPwd)}
                  class="absolute right-0 top-0 h-full min-w-[44px] flex items-center justify-center text-slate-400 hover:text-white cursor-pointer"
                  aria-label={$t("auth.login.showPassword")}
                >
                  {#if showCurrentPwd}
                    <EyeSlash size={18} />
                  {:else}
                    <Eye size={18} />
                  {/if}
                </button>
              </div>
            </div>

            <div>
              <label for="acc-new-pwd" class="block text-xs font-semibold text-slate-300 mb-1.5">
                {$t("auth.account.newPassword")}
              </label>
              <div class="relative">
                {#if showNewPwd}
                  <input
                    id="acc-new-pwd"
                    type="text"
                    bind:value={newPassword}
                    required
                    minlength={8}
                    class="w-full min-h-[44px] pl-4 pr-12 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white focus:outline-none focus:border-[#E1242E] transition-colors"
                  />
                {:else}
                  <input
                    id="acc-new-pwd"
                    type="password"
                    bind:value={newPassword}
                    required
                    minlength={8}
                    class="w-full min-h-[44px] pl-4 pr-12 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white focus:outline-none focus:border-[#E1242E] transition-colors"
                  />
                {/if}
                <button
                  type="button"
                  on:click={() => (showNewPwd = !showNewPwd)}
                  class="absolute right-0 top-0 h-full min-w-[44px] flex items-center justify-center text-slate-400 hover:text-white cursor-pointer"
                  aria-label={$t("auth.login.showPassword")}
                >
                  {#if showNewPwd}
                    <EyeSlash size={18} />
                  {:else}
                    <Eye size={18} />
                  {/if}
                </button>
              </div>
            </div>

            <div>
              <label for="acc-conf-pwd" class="block text-xs font-semibold text-slate-300 mb-1.5">
                {$t("auth.account.confirmNewPassword")}
              </label>
              <input
                id="acc-conf-pwd"
                type="password"
                bind:value={confirmNewPassword}
                required
                minlength={8}
                class="w-full min-h-[44px] px-4 py-2.5 rounded-xl bg-[#060911] border border-white/10 text-sm text-white focus:outline-none focus:border-[#E1242E] transition-colors"
              />
            </div>

            <div class="flex justify-end pt-2">
              <button
                type="submit"
                disabled={savingPassword}
                class="w-full min-h-[44px] px-5 py-2.5 rounded-xl bg-[#E1242E] hover:bg-[#c81e27] disabled:opacity-50 text-white text-sm font-semibold transition-all flex items-center justify-center gap-2 cursor-pointer"
              >
                {#if savingPassword}
                  <CircleNotch size={16} class="animate-spin" />
                  <span>{$t("auth.account.savingPassword")}</span>
                {:else}
                  <span>{$t("auth.account.savePassword")}</span>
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

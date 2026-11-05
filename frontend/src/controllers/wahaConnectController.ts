/**
 * wahaConnectController.ts — Controller Layer for WAHA WhatsApp Gateway Connection (MVC Controller).
 */

import { writable, get } from 'svelte/store';
import { wahaService } from '../services/wahaService';

export const wahaSessionId = writable<string>('default');
export const wahaQrUrl = writable<string | null>(null);
export const wahaState = writable<string>('INITIALIZING');
export const isWahaConnected = writable<boolean>(false);
export const wahaStatusMsg = writable<string>('Menghubungkan ke gateway WhatsApp...');
export const isWahaLoading = writable<boolean>(true);

let pollingTimer: ReturnType<typeof setInterval> | null = null;

export async function fetchWahaSessionQr(): Promise<void> {
  const sid = get(wahaSessionId);
  try {
    isWahaLoading.set(true);
    const res = await wahaService.getSessionQr(sid);
    wahaState.set(res.state || 'UNKNOWN');
    isWahaConnected.set(res.connected || res.state === 'WORKING');
    wahaQrUrl.set(res.qr_image_url || null);
    wahaStatusMsg.set(res.message || '');
  } catch (err) {
    wahaState.set('OFFLINE');
    wahaStatusMsg.set('Gateway WAHA lokal belum aktif atau socket sedang inisialisasi.');
  } finally {
    isWahaLoading.set(false);
  }
}

export function startWahaPolling(): () => void {
  fetchWahaSessionQr();

  if (pollingTimer) clearInterval(pollingTimer);
  pollingTimer = setInterval(() => {
    if (!get(isWahaConnected)) {
      fetchWahaSessionQr();
    }
  }, 5000);

  return () => {
    if (pollingTimer) {
      clearInterval(pollingTimer);
      pollingTimer = null;
    }
  };
}


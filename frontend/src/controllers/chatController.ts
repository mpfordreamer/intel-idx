/**
 * chatController.ts — Controller Layer for AI Chat Terminal & AUTO_HERMES (MVC Controller).
 */

import { writable, get } from 'svelte/store';
import { aiChatService } from '../services/aiChatService';

export interface ChatMessage {
  id: string;
  sender: 'user' | 'ai';
  text: string;
  thinking?: string;
  socialText?: string;
  personaName?: string;
  timestamp: string;
}

export const chatMessages = writable<ChatMessage[]>([
  {
    id: "init",
    sender: "ai",
    text: "Inisialisasi sistem berhasil. Memuat data intelijen pasar BEI & Wall Street...\n\n💡 Ketik pertanyaan Anda atau gunakan perintah cepat seperti 'Bagaimana moat BBCA?' atau 'Analisis rasio PEG NVDA'. Sistem AI Intelijen akan merutekan konteks Anda secara cerdas.",
    timestamp: "Baru saja",
  },
]);

export const inputChatText = writable<string>('');
export const selectedChatPersona = writable<string>('AUTO_HERMES');
export const selectedChatTicker = writable<string>('');
export const isChatLoading = writable<boolean>(false);

export async function submitChatMessage(): Promise<void> {
  const text = get(inputChatText).trim();
  if (!text || get(isChatLoading)) return;

  const now = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  const userMsg: ChatMessage = {
    id: `usr_${Date.now()}`,
    sender: 'user',
    text,
    timestamp: now,
  };

  chatMessages.update((prev) => [...prev, userMsg]);
  inputChatText.set('');
  isChatLoading.set(true);

  try {
    const res = await aiChatService.sendMessage({
      message: text,
      persona: get(selectedChatPersona),
      ticker: get(selectedChatTicker) || undefined,
    });

    const aiMsg: ChatMessage = {
      id: `ai_${Date.now()}`,
      sender: 'ai',
      text: res.reply || 'Data analisis tidak tersedia saat ini.',
      thinking: (res as any).thinking_process || undefined,
      socialText: res.social_text,
      personaName: res.persona_name || res.routed_persona,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    chatMessages.update((prev) => [...prev, aiMsg]);
  } catch (err: any) {
    const errorMsg: ChatMessage = {
      id: `err_${Date.now()}`,
      sender: 'ai',
      text: `⚠️ Maaf, terjadi kendala saat memproses permintaan: ${err?.message || 'Server backend sedang sibuk.'}`,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };
    chatMessages.update((prev) => [...prev, errorMsg]);
  } finally {
    isChatLoading.set(false);
  }
}


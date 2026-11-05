// aiChatService.ts — Service Layer for Multi-Persona AI Chat & AUTO_HERMES (MVC Service)

import { apiFetch } from "./apiClient";
import type { ChatMessagePayload, ChatResponseData } from "../models/canonical.types";

export const aiChatService = {
  async sendMessage(payload: ChatMessagePayload): Promise<ChatResponseData> {
    return apiFetch<ChatResponseData>("/api/v1/ai/chat", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async getPersonas(): Promise<any> {
    return apiFetch<any>("/api/v1/ai/personas");
  },
};


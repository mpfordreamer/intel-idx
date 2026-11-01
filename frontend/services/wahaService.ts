// wahaService.ts — Service Layer for WAHA WhatsApp Gateway & Multi-Session QR

import { apiFetch } from "./apiClient";
import { WAHASessionStatus, WAHAQrResponse } from "../types/canonical.types";

export const wahaService = {
  async getSessionStatus(sessionId = "default"): Promise<WAHASessionStatus> {
    return apiFetch<WAHASessionStatus>(`/api/v1/waha/${sessionId}/status`);
  },

  async getSessionQr(sessionId = "default"): Promise<WAHAQrResponse> {
    return apiFetch<WAHAQrResponse>(`/api/v1/waha/${sessionId}/qr`);
  },
};


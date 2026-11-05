// wahaService.ts — Service Layer for WAHA WhatsApp Gateway & Multi-Session QR (MVC Service)

import { apiFetch } from "./apiClient";
import type { WAHASessionStatus, WAHAQrResponse } from "../models/canonical.types";

export const wahaService = {
  async getSessionStatus(sessionId = "default"): Promise<WAHASessionStatus> {
    return apiFetch<WAHASessionStatus>(`/api/v1/waha/${sessionId}/status`);
  },

  async getSessionQr(sessionId = "default"): Promise<WAHAQrResponse> {
    return apiFetch<WAHAQrResponse>(`/api/v1/waha/${sessionId}/qr`);
  },
};


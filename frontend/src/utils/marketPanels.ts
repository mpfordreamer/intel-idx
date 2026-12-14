import type { ChartVolumePoint, TimeframeChartResponse } from '../models/stockGrid.types';

export function compareNullableNumbers(
  a: number | null | undefined,
  b: number | null | undefined,
  direction: 'asc' | 'desc',
): number {
  const aMissing = a == null || !Number.isFinite(a);
  const bMissing = b == null || !Number.isFinite(b);
  if (aMissing || bMissing) return aMissing === bMissing ? 0 : aMissing ? 1 : -1;
  return direction === 'asc' ? a! - b! : b! - a!;
}

export function rangePosition(price: number, low: number, high: number): number | null {
  if (![price, low, high].every(Number.isFinite) || high <= low) return null;
  return Math.max(0, Math.min(100, 100 * ((price - low) / (high - low))));
}

export interface VolumeBar {
  index: number;
  x: number;
  y: number;
  height: number;
  value: number;
}

export function getChartVolumeSeries(
  chart: Pick<TimeframeChartResponse, 'volume_points' | 'candles'> | null | undefined,
): ChartVolumePoint[] {
  const raw = chart?.volume_points === undefined ? chart?.candles : chart.volume_points;
  if (!Array.isArray(raw)) return [];
  return raw.flatMap((point) => {
    if (!point || typeof point !== 'object' || !Number.isFinite(point.time) || point.time <= 0) return [];
    const volume = typeof point.volume === 'number' && Number.isFinite(point.volume) && point.volume >= 0
      ? point.volume : null;
    return [{
      time: point.time,
      volume,
      ...(typeof point.end_time === 'number' && Number.isFinite(point.end_time) && point.end_time >= point.time
        ? { end_time: point.end_time } : {}),
      ...(typeof point.source_bar_count === 'number' && Number.isInteger(point.source_bar_count) && point.source_bar_count > 0
        ? { source_bar_count: point.source_bar_count } : {}),
    }];
  });
}

export function alignVolumeToPrice(
  series: ChartVolumePoint[],
  priceTimes: number[],
  priceXs: number[],
): { hoverIndices: number[]; xPositions: number[] } {
  const indices = new Map<number, number>();
  priceTimes.forEach((time, index) => {
    if (Number.isFinite(time) && time > 0 && !indices.has(time)) indices.set(time, index);
  });
  const hoverIndices = series.map((point) => indices.get(point.time) ?? -1);
  const xPositions = hoverIndices.map((index) => index >= 0 && Number.isFinite(priceXs[index])
    ? priceXs[index] : Number.NaN);
  return { hoverIndices, xPositions };
}

export function volumeGeometry(
  series: { volume?: number | null }[],
  xPositions: number[],
  top: number,
  height: number,
): VolumeBar[] {
  if (!Number.isFinite(top) || !Number.isFinite(height) || height < 0) return [];
  const known = series.flatMap((c, index) => {
    const value = c.volume;
    const x = xPositions[index];
    return value != null && Number.isFinite(value) && value >= 0 && Number.isFinite(x)
      ? [{ index, x, value }] : [];
  });
  const max = known.reduce((value, bar) => Math.max(value, bar.value), 0);
  return known.map((bar) => {
    const barHeight = max > 0 ? height * (bar.value / max) : 0;
    return { ...bar, height: barHeight, y: top + height - barHeight };
  });
}

export function shouldPersistMarketPanel(data: unknown): boolean {
  if (!data || typeof data !== 'object') return false;
  const obj = data as {
    availability?: unknown;
    rows?: Array<{ price?: number | null }>;
    gainers?: unknown[];
    losers?: unknown[];
  };
  if (!['available', 'partial', 'stale'].includes(String(obj.availability || ''))) {
    return false;
  }
  if (Array.isArray(obj.rows)) {
    return obj.rows.length > 0 && (
      obj.availability === 'available' || obj.rows.some((r) => typeof r?.price === 'number' && Number.isFinite(r.price))
    );
  }
  if (Array.isArray(obj.gainers) && Array.isArray(obj.losers)) {
    return obj.gainers.length > 0 || obj.losers.length > 0 || obj.availability === 'available';
  }
  return false;
}

export function formatMarketPercent(value: number | null | undefined, naText: string): string {
  if (value == null || !Number.isFinite(value)) return naText;
  return `${value > 0 ? '+' : ''}${value.toFixed(2)}%`;
}

export function formatMarketNumber(
  value: number | null | undefined,
  lang: string,
  precision: number,
  naText: string,
  adaptiveMinDigits = false,
): string {
  if (value == null || !Number.isFinite(value)) return naText;
  const minDigits = adaptiveMinDigits ? (precision > 2 ? precision : 0) : precision;
  return value.toLocaleString(lang === 'id' ? 'id-ID' : 'en-US', {
    minimumFractionDigits: minDigits,
    maximumFractionDigits: precision,
  });
}

export function formatMarketTime(
  value: number | null | undefined,
  lang: string,
  naText: string,
  timeZone?: string | null,
): string {
  if (value == null) return naText;
  const date = new Date(value * 1000);
  const locale = lang === 'id' ? 'id-ID' : 'en-US';
  if (timeZone) {
    try {
      return date.toLocaleString(locale, { timeZone, timeZoneName: 'short' });
    } catch {
      return date.toISOString();
    }
  }
  return date.toLocaleString(locale);
}

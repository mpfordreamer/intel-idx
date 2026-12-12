import type { CandleDataPoint } from '../models/stockGrid.types';

export type MAType = 'EMA' | 'SMA' | 'HMA' | 'WMA' | 'VWMA';

export interface MAReversalOutput {
  maType: MAType;
  maLength: number;
  distance: (number | null)[];
  extensionMa: (number | null)[];
  lowest: (number | null)[];
  highest: (number | null)[];
  barColors: string[];
  isHighestExt: boolean[];
  isLowestExt: boolean[];
  latestDistance: number | null;
  latestExtensionMa: number | null;
}

export interface SMCSRLine {
  x1: number;
  x2: number;
  level: number;
  isSupport: boolean;
  isFresh: boolean;
}

export interface SMCLiquidityBox {
  left: number;
  right: number;
  top: number;
  bottom: number;
  triggerLevel: number;
  isBsl: boolean;
  isFresh: boolean;
}

export interface SMCEngineOutput {
  srLines: SMCSRLine[];
  liquidityBoxes: SMCLiquidityBox[];
  lastBosBias: string;
  nearestFreshSupport: number | null;
  nearestFreshResistance: number | null;
}

function computeSMA(values: (number | null)[], length: number): (number | null)[] {
  const n = values.length;
  const out: (number | null)[] = new Array(n).fill(null);
  if (length <= 0 || n === 0) return out;
  for (let i = 0; i < n; i++) {
    const start = Math.max(0, i - length + 1);
    const slice: number[] = [];
    for (let j = start; j <= i; j++) {
      const v = values[j];
      if (v !== null && Number.isFinite(v)) slice.push(v);
    }
    if (slice.length === length) {
      out[i] = slice.reduce((a, b) => a + b, 0) / length;
    }
  }
  return out;
}

function computeWMA(values: number[], length: number): (number | null)[] {
  const n = values.length;
  const out: (number | null)[] = new Array(n).fill(null);
  if (length <= 0 || n < length) return out;
  const denom = (length * (length + 1)) / 2;
  for (let i = length - 1; i < n; i++) {
    let weighted = 0;
    for (let j = 0; j < length; j++) {
      weighted += values[i - length + 1 + j] * (j + 1);
    }
    out[i] = weighted / denom;
  }
  return out;
}

function computeEMA(values: number[], length: number): (number | null)[] {
  const n = values.length;
  const out: (number | null)[] = new Array(n).fill(null);
  if (length <= 0 || n === 0) return out;
  const alpha = 2 / (length + 1);
  if (n < length) {
    let prev = values[0];
    out[0] = prev;
    for (let i = 1; i < n; i++) {
      prev = values[i] * alpha + prev * (1 - alpha);
      out[i] = prev;
    }
    return out;
  }
  let sum = 0;
  for (let i = 0; i < length; i++) sum += values[i];
  let prev = sum / length;
  out[length - 1] = prev;
  for (let i = length; i < n; i++) {
    prev = values[i] * alpha + prev * (1 - alpha);
    out[i] = prev;
  }
  return out;
}

function computeHMA(values: number[], length: number): (number | null)[] {
  const n = values.length;
  if (length <= 1 || n < length) return computeEMA(values, length);
  const half = Math.max(1, Math.floor(length / 2));
  const sqrtLen = Math.max(1, Math.round(Math.sqrt(length)));
  const wmaHalf = computeWMA(values, half);
  const wmaFull = computeWMA(values, length);
  const diff: number[] = [];
  const validIdx: number[] = [];
  for (let i = 0; i < n; i++) {
    if (wmaHalf[i] !== null && wmaFull[i] !== null) {
      diff.push(2 * (wmaHalf[i] as number) - (wmaFull[i] as number));
      validIdx.push(i);
    }
  }
  const hmaRaw = computeWMA(diff, sqrtLen);
  const out: (number | null)[] = new Array(n).fill(null);
  for (let i = 0; i < validIdx.length; i++) {
    out[validIdx[i]] = hmaRaw[i];
  }
  return out;
}

function computeVWMA(closes: number[], volumes: (number | null)[], length: number): (number | null)[] {
  const n = closes.length;
  const out: (number | null)[] = new Array(n).fill(null);
  if (length <= 0 || n < length) return out;
  for (let i = length - 1; i < n; i++) {
    let pv = 0;
    let volSum = 0;
    let complete = true;
    for (let j = i - length + 1; j <= i; j++) {
      const v = volumes[j];
      if (v === null || !Number.isFinite(v) || v < 0) {
        complete = false;
        break;
      }
      pv += closes[j] * v;
      volSum += v;
    }
    if (complete && volSum > 0 && Number.isFinite(pv / volSum)) out[i] = pv / volSum;
  }
  return out;
}

function lerpColor(t: number): string {
  const clamped = Math.max(0, Math.min(1, t));
  // AlgoBuddy In Range Green (16, 185, 129) -> Extended Red (239, 68, 68)
  const r = Math.round(16 + (239 - 16) * clamped);
  const g = Math.round(185 + (68 - 185) * clamped);
  const b = Math.round(129 + (68 - 129) * clamped);
  return `rgb(${r}, ${g}, ${b})`;
}

export function calculateRSI(closes: number[], period: number = 14): (number | null)[] {
  const n = closes.length;
  const out: (number | null)[] = new Array(n).fill(null);
  if (n < 3) return out;
  const effPeriod = Math.min(period, Math.max(2, n - 1));

  let gainSum = 0;
  let lossSum = 0;
  for (let i = 1; i <= effPeriod; i++) {
    const diff = closes[i] - closes[i - 1];
    if (diff >= 0) gainSum += diff;
    else lossSum += -diff;
  }

  let avgGain = gainSum / effPeriod;
  let avgLoss = lossSum / effPeriod;
  out[effPeriod] = avgLoss === 0 ? 100 : Number((100 - 100 / (1 + avgGain / avgLoss)).toFixed(2));

  for (let i = effPeriod + 1; i < n; i++) {
    const diff = closes[i] - closes[i - 1];
    const gain = diff > 0 ? diff : 0;
    const loss = diff < 0 ? -diff : 0;
    avgGain = (avgGain * (effPeriod - 1) + gain) / effPeriod;
    avgLoss = (avgLoss * (effPeriod - 1) + loss) / effPeriod;
    out[i] = avgLoss === 0 ? 100 : Number((100 - 100 / (1 + avgGain / avgLoss)).toFixed(2));
  }
  return out;
}

export function calculateRSISignalMA(
  rsiSeries: (number | null)[],
  length: number = 14
): (number | null)[] {
  const validCount = rsiSeries.filter((v) => v !== null && Number.isFinite(v)).length;
  if (validCount < 3) return new Array(rsiSeries.length).fill(null);
  const effLen = Math.min(length, Math.max(3, Math.floor(validCount * 0.6)));
  return computeSMA(rsiSeries, effLen).map((v) =>
    v !== null && Number.isFinite(v) ? Number(v.toFixed(2)) : null
  );
}

export function calculateMovingAverageReversals(
  candles: CandleDataPoint[],
  maType: MAType = 'EMA',
  maLength: number = 21,
  extMaLength: number = 10,
  lookback: number = 252
): MAReversalOutput {
  const n = candles.length;
  const closes = candles.map((c) => Number(c.close || 0));
  const volumes = candles.map((c) =>
    typeof c.volume === 'number' && Number.isFinite(c.volume) && c.volume >= 0
      ? c.volume
      : null
  );

  if (n === 0) {
    return {
      maType,
      maLength,
      distance: [],
      extensionMa: [],
      lowest: [],
      highest: [],
      barColors: [],
      isHighestExt: [],
      isLowestExt: [],
      latestDistance: null,
      latestExtensionMa: null,
    };
  }

  let maVals: (number | null)[];
  if (maType === 'SMA') maVals = computeSMA(closes, Math.min(maLength, n));
  else if (maType === 'HMA') maVals = computeHMA(closes, Math.min(maLength, Math.max(2, n)));
  else if (maType === 'WMA') maVals = computeWMA(closes, Math.min(maLength, n));
  else if (maType === 'VWMA') maVals = computeVWMA(closes, volumes, Math.min(maLength, n));
  else maVals = computeEMA(closes, maLength);

  const distance: (number | null)[] = closes.map((c, idx) => {
    const m = maVals[idx];
    if (m === null || m <= 0 || c <= 0) return null;
    return Number((((c / m) - 1) * 100).toFixed(2));
  });

  const extensionMa = computeSMA(distance, Math.min(extMaLength, Math.max(2, n)));
  const lowest: (number | null)[] = new Array(n).fill(null);
  const highest: (number | null)[] = new Array(n).fill(null);
  const barColors: string[] = new Array(n).fill('#10B981');
  const isHighestExt: boolean[] = new Array(n).fill(false);
  const isLowestExt: boolean[] = new Array(n).fill(false);

  for (let i = 0; i < n; i++) {
    const start = Math.max(0, i - lookback + 1);
    const win: number[] = [];
    for (let j = start; j <= i; j++) {
      if (distance[j] !== null) win.push(distance[j] as number);
    }
    if (win.length > 0) {
      const lo = Math.min(...win);
      const hi = Math.max(...win);
      lowest[i] = lo;
      highest[i] = hi;
      const d = distance[i];
      if (d !== null) {
        if (d > 0) {
          barColors[i] = hi > 0 ? lerpColor(d / hi) : '#10B981';
          isHighestExt[i] = hi > 0 && d >= hi * 0.999;
        } else {
          barColors[i] = lo < 0 ? lerpColor(d / lo) : '#10B981';
          isLowestExt[i] = lo < 0 && d <= lo * 0.999;
        }
      }
    }
  }

  let latestDistance: number | null = null;
  for (let i = n - 1; i >= 0; i--) {
    if (distance[i] !== null) {
      latestDistance = distance[i];
      break;
    }
  }
  let latestExtensionMa: number | null = null;
  for (let i = n - 1; i >= 0; i--) {
    if (extensionMa[i] !== null) {
      latestExtensionMa = extensionMa[i];
      break;
    }
  }

  return {
    maType,
    maLength,
    distance,
    extensionMa,
    lowest,
    highest,
    barColors,
    isHighestExt,
    isLowestExt,
    latestDistance,
    latestExtensionMa,
  };
}

export function calculateSMCSupportResistance(
  candles: CandleDataPoint[],
  leftBars: number = 10,
  rightBars: number = 10,
  atrPeriod: number = 14,
  atrMult: number = 0.15
): SMCEngineOutput {
  const n = candles.length;
  if (n < 8) {
    return {
      srLines: [],
      liquidityBoxes: [],
      lastBosBias: 'NEUTRAL_RANGE',
      nearestFreshSupport: null,
      nearestFreshResistance: null,
    };
  }

  const effLeft = n >= 45 ? leftBars : Math.max(2, Math.min(leftBars, Math.floor(n / 6)));
  const effRight = n >= 45 ? rightBars : Math.max(2, Math.min(rightBars, Math.floor(n / 6)));

  const highs = candles.map((c) => Number(c.high ?? c.close));
  const lows = candles.map((c) => Number(c.low ?? c.close));
  const closes = candles.map((c) => Number(c.close));

  // ATR(14)
  const trs: number[] = candles.map((c, i) => {
    const prevC = i > 0 ? closes[i - 1] : Number(c.open ?? closes[i]);
    return Math.max(highs[i] - lows[i], Math.abs(highs[i] - prevC), Math.abs(lows[i] - prevC));
  });
  const atr: number[] = new Array(n).fill(0);
  const seedN = Math.min(atrPeriod, n);
  let prevAtr = trs.slice(0, seedN).reduce((a, b) => a + b, 0) / seedN;
  for (let i = 0; i < seedN; i++) atr[i] = prevAtr;
  for (let i = seedN; i < n; i++) {
    prevAtr = (prevAtr * (atrPeriod - 1) + trs[i]) / atrPeriod;
    atr[i] = prevAtr;
  }

  let lastPhVal: number | null = null;
  let lastPhIdx: number | null = null;
  let phBroken = true;

  let lastPlVal: number | null = null;
  let lastPlIdx: number | null = null;
  let plBroken = true;
  let lastBosBias = 'NEUTRAL_RANGE';

  const srLines: SMCSRLine[] = [];
  const liquidityBoxes: SMCLiquidityBox[] = [];

  for (let barIdx = 0; barIdx < n; barIdx++) {
    const buffer = atr[barIdx] * atrMult;

    if (barIdx >= effLeft + effRight) {
      const pivIdx = barIdx - effRight;
      const winStart = pivIdx - effLeft;
      const winEnd = pivIdx + effRight;
      const candH = highs[pivIdx];
      const candL = lows[pivIdx];

      let isPh = true;
      let isPl = true;
      for (let k = winStart; k <= winEnd; k++) {
        if (k === pivIdx) continue;
        if (highs[k] >= candH) isPh = false;
        if (lows[k] <= candL) isPl = false;
      }

      if (isPh) {
        lastPhVal = candH;
        lastPhIdx = pivIdx;
        phBroken = false;
        liquidityBoxes.push({
          left: pivIdx,
          right: barIdx,
          top: candH + buffer,
          bottom: candH - buffer,
          triggerLevel: candH,
          isBsl: true,
          isFresh: true,
        });
      }

      if (isPl) {
        lastPlVal = candL;
        lastPlIdx = pivIdx;
        plBroken = false;
        liquidityBoxes.push({
          left: pivIdx,
          right: barIdx,
          top: candL + buffer,
          bottom: candL - buffer,
          triggerLevel: candL,
          isBsl: false,
          isFresh: true,
        });
      }
    }

    if (!phBroken && lastPhVal !== null && closes[barIdx] > lastPhVal) {
      phBroken = true;
      lastBosBias = 'BULLISH_BOS_HOLDING';
      if (lastPlVal !== null && lastPlIdx !== null) {
        srLines.push({ x1: lastPlIdx, x2: barIdx, level: lastPlVal, isSupport: true, isFresh: true });
      }
    }

    if (!plBroken && lastPlVal !== null && closes[barIdx] < lastPlVal) {
      plBroken = true;
      lastBosBias = 'BEARISH_BOS_ACTIVE';
      if (lastPhVal !== null && lastPhIdx !== null) {
        srLines.push({ x1: lastPhIdx, x2: barIdx, level: lastPhVal, isSupport: false, isFresh: true });
      }
    }

    for (const ln of srLines) {
      if (!ln.isFresh) continue;
      ln.x2 = barIdx;
      if (ln.isSupport && lows[barIdx] <= ln.level) ln.isFresh = false;
      else if (!ln.isSupport && highs[barIdx] >= ln.level) ln.isFresh = false;
    }

    for (const bx of liquidityBoxes) {
      if (!bx.isFresh) continue;
      bx.right = barIdx;
      if (bx.isBsl && highs[barIdx] >= bx.triggerLevel) bx.isFresh = false;
      else if (!bx.isBsl && lows[barIdx] <= bx.triggerLevel) bx.isFresh = false;
    }

    if (srLines.length > 60) srLines.shift();
    if (liquidityBoxes.length > 40) liquidityBoxes.shift();
  }

  const lastClose = closes[n - 1] || 0;
  const freshSups = srLines
    .filter((l) => l.isFresh && l.isSupport && l.level <= lastClose * 1.05)
    .map((l) => l.level)
    .sort((a, b) => b - a);
  const freshRes = srLines
    .filter((l) => l.isFresh && !l.isSupport && l.level >= lastClose * 0.95)
    .map((l) => l.level)
    .sort((a, b) => a - b);

  return {
    srLines,
    liquidityBoxes,
    lastBosBias,
    nearestFreshSupport: freshSups[0] ?? null,
    nearestFreshResistance: freshRes[0] ?? null,
  };
}

export interface SMABollingerOutput {
  basis: (number | null)[];
  upper: (number | null)[];
  lower: (number | null)[];
  smaLine: (number | null)[];
}

function computeExpandingSMA(values: number[], length: number): (number | null)[] {
  const n = values.length;
  const out: (number | null)[] = new Array(n).fill(null);
  if (length <= 0 || n === 0) return out;
  for (let i = 0; i < n; i++) {
    const start = Math.max(0, i - length + 1);
    let sum = 0;
    let count = 0;
    for (let j = start; j <= i; j++) {
      const v = values[j];
      if (Number.isFinite(v)) {
        sum += v;
        count++;
      }
    }
    if (count > 0) out[i] = sum / count;
  }
  return out;
}

export function calculateSMABollingerBands(
  closes: number[],
  bbLength: number = 20,
  bbMult: number = 2.0,
  smaLength: number = 50
): SMABollingerOutput {
  const n = closes.length;
  const basis = computeExpandingSMA(closes, bbLength);
  const smaLine = computeExpandingSMA(closes, smaLength);
  const upper: (number | null)[] = new Array(n).fill(null);
  const lower: (number | null)[] = new Array(n).fill(null);

  for (let i = 0; i < n; i++) {
    const mean = basis[i];
    if (mean === null) continue;
    const start = Math.max(0, i - bbLength + 1);
    let sqSum = 0;
    let count = 0;
    for (let j = start; j <= i; j++) {
      const v = closes[j];
      if (!Number.isFinite(v)) continue;
      const diff = v - mean;
      sqSum += diff * diff;
      count++;
    }
    if (count === 0) continue;
    // Pine Script ta.stdev uses population standard deviation (divide by N).
    const dev = bbMult * Math.sqrt(sqSum / count);
    upper[i] = mean + dev;
    lower[i] = mean - dev;
  }

  return { basis, upper, lower, smaLine };
}

export function buildOverlayLinePath(
  series: (number | null)[],
  xAt: (idx: number) => number,
  yAt: (val: number) => number
): string {
  const cmds: string[] = [];
  let penUp = true;
  for (let i = 0; i < series.length; i++) {
    const v = series[i];
    if (v === null || !Number.isFinite(v)) {
      penUp = true;
      continue;
    }
    cmds.push(`${penUp ? 'M' : 'L'} ${xAt(i).toFixed(2)} ${yAt(v).toFixed(2)}`);
    penUp = false;
  }
  return cmds.join(' ');
}

export function buildOverlayBandFillPath(
  upper: (number | null)[],
  lower: (number | null)[],
  xAt: (idx: number) => number,
  yAt: (val: number) => number
): string {
  const topPts: string[] = [];
  const botPts: string[] = [];
  const len = Math.min(upper.length, lower.length);

  for (let i = 0; i < len; i++) {
    const u = upper[i];
    const l = lower[i];
    if (u === null || l === null || !Number.isFinite(u) || !Number.isFinite(l)) continue;
    const x = xAt(i).toFixed(2);
    topPts.push(`${topPts.length === 0 ? 'M' : 'L'} ${x} ${yAt(u).toFixed(2)}`);
    botPts.push(`L ${x} ${yAt(l).toFixed(2)}`);
  }

  if (topPts.length < 2) return '';
  botPts.reverse();
  return `${topPts.join(' ')} ${botPts.join(' ')} Z`;
}

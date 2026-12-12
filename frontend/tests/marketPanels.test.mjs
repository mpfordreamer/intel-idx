import test from 'node:test';
import assert from 'node:assert/strict';
import { compareNullableNumbers, rangePosition, volumeGeometry, getChartVolumeSeries, alignVolumeToPrice } from '../src/utils/marketPanels.ts';
import { calculateMovingAverageReversals } from '../src/utils/technicalIndicators.ts';

const candle = (volume, close = 10) => ({time: 100, open: close, high: close, low: close, close, volume});

test('numeric sorts retain genuine zero and put missing/nonfinite values last both ways', () => {
  const values = [null, 3, 0, -2, undefined, NaN, Infinity];
  for (const direction of ['asc', 'desc']) {
    const sorted = values.filter(v => v !== undefined).sort((a, b) => compareNullableNumbers(a, b, direction));
    assert.deepEqual(sorted.slice(0, 3), direction === 'asc' ? [-2, 0, 3] : [3, 0, -2]);
    assert.equal(compareNullableNumbers(undefined, 0, direction), 1);
    assert.equal(compareNullableNumbers(null, NaN, direction), 0);
  }
});

test('equal numeric values have stable symbol tie breaking', () => {
  const rows = [{symbol:'B', value:1}, {symbol:'A', value:1}, {symbol:'C', value:null}];
  const sorted = rows.slice().sort((a,b) => compareNullableNumbers(a.value,b.value,'desc') || a.symbol.localeCompare(b.symbol, 'en'));
  assert.deepEqual(sorted.map(r => r.symbol), ['A','B','C']);
  assert.deepEqual(rows.map(r => r.symbol), ['B','A','C']);
});

test('52W marker clamps boundaries and rejects missing/flat/reversed ranges', () => {
  assert.equal(rangePosition(15, 10, 20), 50);
  assert.equal(rangePosition(5, 10, 20), 0);
  assert.equal(rangePosition(25, 10, 20), 100);
  assert.equal(rangePosition(10, 10, 10), null);
  assert.equal(rangePosition(10, 20, 10), null);
  assert.equal(rangePosition(NaN, 10, 20), null);
});

test('volume uses parent X positions and a separate zero-based Y scale', () => {
  const bars = volumeGeometry([candle(5),candle(null),candle(10)], [20,50,90], 10, 80);
  assert.deepEqual(bars.map(b => [b.index,b.x,b.y,b.height,b.value]), [[0,20,50,40,5],[2,90,10,80,10]]);
});

test('genuine zero is not missing; missing/negative/nonfinite volumes never become bars', () => {
  assert.deepEqual(volumeGeometry([candle(0),candle(0)], [10,30], 5, 60).map(b => [b.height,b.y,b.value]), [[0,65,0],[0,65,0]]);
  assert.deepEqual(volumeGeometry([candle(null),candle(undefined),candle(-1),candle(NaN)], [10,20,30,40], 0, 60), []);
  assert.deepEqual(volumeGeometry([candle(5)], [NaN], 0, 60), []);
  assert.deepEqual(volumeGeometry([candle(5)], [10], 0, -1), []);
});

test('volume-only observations render without constructing OHLC candles', () => {
  const series = getChartVolumeSeries({ volume_points: [{ time: 100, volume: 5, end_time: 200, source_bar_count: 2 }] });
  assert.deepEqual(series, [{ time: 100, volume: 5, end_time: 200, source_bar_count: 2 }]);
  assert.equal('open' in series[0], false);
  assert.deepEqual(volumeGeometry(series, [20], 10, 80), [{ index: 0, x: 20, y: 10, height: 80, value: 5 }]);
});

test('explicit volume series wins over candles and survives JSON persistence', () => {
  const chart = { volume_points: [{ time: 200, volume: 0 }], candles: [candle(999)] };
  assert.deepEqual(getChartVolumeSeries(chart), [{ time: 200, volume: 0 }]);
  assert.deepEqual(getChartVolumeSeries(JSON.parse(JSON.stringify(chart))), [{ time: 200, volume: 0 }]);
  assert.deepEqual(chart.candles, [candle(999)]);
});

test('only an absent volume_points field permits genuine candle fallback', () => {
  assert.deepEqual(getChartVolumeSeries({ candles: [candle(0)] }), [{ time: 100, volume: 0 }]);
  assert.deepEqual(getChartVolumeSeries({ volume_points: undefined, candles: [candle(null)] }), [{ time: 100, volume: null }]);
  for (const volume_points of [[], null, {}, 'invalid']) {
    assert.deepEqual(getChartVolumeSeries({ volume_points, candles: [candle(999)] }), []);
  }
  assert.deepEqual(getChartVolumeSeries(null), []);
  assert.deepEqual(getChartVolumeSeries(undefined), []);
});

test('volume normalization retains zero and rejects invalid times without coercion', () => {
  const raw = [
    { time: 100, volume: 0 }, { time: 200 }, { time: 300, volume: -1 },
    { time: 400, volume: NaN }, { time: 500, volume: Infinity },
    { time: 600, volume: '12' }, { time: 700, volume: true },
    null, {}, { time: 0, volume: 5 }, { time: -1, volume: 5 },
    { time: NaN, volume: 5 }, { time: Infinity, volume: 5 }, { time: '800', volume: 5 },
  ];
  assert.deepEqual(getChartVolumeSeries({ volume_points: raw }), [
    { time: 100, volume: 0 }, { time: 200, volume: null }, { time: 300, volume: null },
    { time: 400, volume: null }, { time: 500, volume: null },
    { time: 600, volume: null }, { time: 700, volume: null },
  ]);
});

test('volume range metadata is preserved only when valid, without fabricated counts', () => {
  const series = getChartVolumeSeries({ volume_points: [
    { time: 100, volume: 3, end_time: 150, source_bar_count: 2 },
    { time: 200, volume: 4, end_time: 100, source_bar_count: 0 },
    { time: 300, volume: 5, end_time: Infinity, source_bar_count: 1.5 },
  ] });
  assert.deepEqual(series, [
    { time: 100, volume: 3, end_time: 150, source_bar_count: 2 },
    { time: 200, volume: 4 }, { time: 300, volume: 5 },
  ]);
});

test('timestamp alignment follows actual price indices, not volume array order', () => {
  const series = [{ time: 300, volume: 10 }, { time: 100, volume: 0 }];
  const aligned = alignVolumeToPrice(series, [100, 200, 300], [20, 50, 90]);
  assert.deepEqual(aligned, { hoverIndices: [2, 0], xPositions: [90, 20] });
  assert.deepEqual(volumeGeometry(series, aligned.xPositions, 10, 80).map(b => [b.index, b.x, b.height]), [[0, 90, 80], [1, 20, 0]]);
});

test('unmatched volume times and invalid price positions are not interpolated', () => {
  const series = [{ time: 100, volume: 5 }, { time: 150, volume: 9 }, { time: 200, volume: 10 }];
  const aligned = alignVolumeToPrice(series, [100, 200], [20, NaN]);
  assert.deepEqual(aligned.hoverIndices, [0, -1, 1]);
  assert.equal(aligned.xPositions[0], 20);
  assert.ok(Number.isNaN(aligned.xPositions[1]));
  assert.ok(Number.isNaN(aligned.xPositions[2]));
  assert.equal(volumeGeometry(series, aligned.xPositions, 10, 80).length, 1);
  assert.deepEqual(alignVolumeToPrice([], [], []), { hoverIndices: [], xPositions: [] });
});

test('duplicate price times retain first-match hover behavior', () => {
  assert.deepEqual(alignVolumeToPrice([{ time: 100, volume: 1 }], [100, 100], [20, 50]), {
    hoverIndices: [0], xPositions: [20],
  });
});

test('single/two volume-only zeros retain zero height and partial missing values stay missing', () => {
  const series = getChartVolumeSeries({ volume_points: [{ time: 100, volume: 0 }, { time: 200, volume: null }] });
  const aligned = alignVolumeToPrice(series, [100, 200], [10, 30]);
  assert.deepEqual(volumeGeometry(series, aligned.xPositions, 5, 60), [{ index: 0, x: 10, y: 65, height: 0, value: 0 }]);
  assert.equal(series[1].volume, null);
  assert.deepEqual(volumeGeometry(getChartVolumeSeries({ volume_points: [{ time: 100, volume: 0 }, { time: 200, volume: 0 }] }), [10, 30], 5, 60).map(b => b.height), [0, 0]);
});

test('finite extreme values do not overflow plotting ratios', () => {
  assert.ok(Math.abs(rangePosition(2e307, 1, 1e308) - 20) < 1e-10);
  const result = volumeGeometry([candle(1e308)], [10], 0, 80);
  assert.equal(result[0].height, 80);
  const indicator = calculateMovingAverageReversals([candle(1e308),candle(1e308),candle(1e308)], 'VWMA', 2, 2);
  assert.ok(indicator.distance.every(v => v === null));
});

test('VWMA preserves zero weight instead of replacing it with one', () => {
  const result = calculateMovingAverageReversals([candle(1,10),candle(0,100),candle(1,30)], 'VWMA', 2, 2);
  assert.equal(result.distance[1], 900);
  assert.equal(result.distance[2], 0);
});

test('VWMA windows with missing or zero total volume stay unavailable', () => {
  const missing = calculateMovingAverageReversals([candle(1,10),candle(null,100),candle(1,30)], 'VWMA', 2, 2);
  assert.equal(missing.distance[1], null);
  assert.equal(missing.distance[2], null);
  const zero = calculateMovingAverageReversals([candle(0),candle(0),candle(0)], 'VWMA', 2, 2);
  assert.ok(zero.distance.every(v => v === null));
});

test('non-volume indicators still work without volume', () => {
  const result = calculateMovingAverageReversals([candle(null,10),candle(null,20),candle(null,30)], 'EMA', 2, 2);
  assert.ok(result.distance.some(v => v !== null));
});

import assert from 'node:assert/strict';
import { confidentStockMatch, quantityForStockSelection } from '../frontend/src/inventory.ts';

const candidate = (itemId: string, unit: 'kg' | 'packet') => ({
  itemId, nameTe: itemId, nameEn: '', unit, pricePaise: 100, taxRate: 0, score: 0.9,
});
const line = (score: number, candidates: ReturnType<typeof candidate>[]) => ({
  spoken: 'sugar', itemId: candidates[0]?.itemId || null, nameTe: 'sugar', nameEn: '',
  unit: 'kg' as const, spokenUnit: 'kg' as const, pricePaise: 100, taxRate: 0,
  qty: 2, score, qtyConfidence: 1, candidates,
});

assert.equal(confidentStockMatch(line(0.9, [candidate('sugar', 'kg')]))?.itemId, 'sugar');
assert.equal(confidentStockMatch(line(0.5, [candidate('sugar', 'kg')])), null);
assert.equal(confidentStockMatch(line(0.9, [candidate('sugar', 'kg'), candidate('sugar-small', 'packet')])), null);
console.log('ok    weak and multi-candidate stock matches never auto-select');

const original = line(0.9, [candidate('sugar', 'kg')]);
assert.equal(quantityForStockSelection(original, 'sugar-small', 'packet', '2'), '');
assert.equal(quantityForStockSelection(original, 'sugar-other', 'kg', '2'), '2');
assert.equal(quantityForStockSelection(original, 'sugar', 'kg', '2'), '2');
console.log('ok    changing recount candidates clears quantities converted for another unit');
console.log('All inventory selection checks passed');

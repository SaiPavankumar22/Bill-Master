import type { Item, Understanding, Unit } from '../shared/types';

const REORDER_UNIT_LABELS: Record<Unit, { te: string; en: string }> = {
  kg: { te: 'కిలో', en: 'kg' }, g: { te: 'గ్రాము', en: 'g' },
  litre: { te: 'లీటర్', en: 'litre' }, ml: { te: 'మి.లీ', en: 'ml' },
  pc: { te: 'పీస్', en: 'pc' }, packet: { te: 'ప్యాకెట్', en: 'packet' },
  dozen: { te: 'డజను', en: 'dozen' }, bag: { te: 'బస్తా', en: 'bag' },
};

type StockLine = NonNullable<Understanding['resolution']>['items'][number];

/** Only an unambiguous, well-matched item may answer or preselect a recount. */
export function confidentStockMatch(line: StockLine | undefined): StockLine | null {
  return line?.itemId && line.score >= 0.7 && line.candidates.length === 1 ? line : null;
}

/** Never reuse a quantity converted for a different item unit. */
export function quantityForStockSelection(
  line: StockLine | undefined,
  itemId: string,
  unit: Unit,
  current: string,
): string {
  return line && line.itemId !== itemId && line.unit !== unit ? '' : current;
}

/** Blank means no threshold; undefined marks invalid numeric input. */
export function optionalStockLevel(value: string): number | null | undefined {
  if (!value.trim()) return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) && parsed >= 0 && parsed <= 1_000_000 ? parsed : undefined;
}

type ReorderItem = Pick<
  Item,
  'unit' | 'currentStockQty' | 'reorderLevel' | 'targetStock' | 'lowStock' | 'suggestedOrderQty'
>;

/** Shared read-only guidance for Catalog and Trends; never triggers a purchase. */
export function reorderGuidance(item: ReorderItem, en: boolean): string {
  const unit = REORDER_UNIT_LABELS[item.unit][en ? 'en' : 'te'];
  const quantity = (value: number) => value.toLocaleString(en ? 'en-IN' : 'te-IN', {
    maximumFractionDigits: 3,
  });
  const parts: string[] = [];
  if (item.reorderLevel != null) {
    parts.push(`${en ? 'Reorder level' : 'రీఆర్డర్ స్థాయి'} ${quantity(item.reorderLevel)} ${unit}`);
  }
  if (item.targetStock != null) {
    parts.push(`${en ? 'Target' : 'లక్ష్యం'} ${quantity(item.targetStock)} ${unit}`);
  }
  const needsStock = item.lowStock || (item.currentStockQty != null && item.currentStockQty <= 0);
  if (needsStock && item.suggestedOrderQty != null) {
    parts.push(`${en ? 'Suggested order' : 'కొనాల్సినవి'} ${quantity(item.suggestedOrderQty)} ${unit}`);
  }
  return parts.join(' · ');
}

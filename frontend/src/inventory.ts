import type { Understanding, Unit } from '../shared/types';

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

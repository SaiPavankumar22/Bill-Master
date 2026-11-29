/** Money is always integer paise. Catalog prices are tax-inclusive (MRP). */

export function toPaise(rupees: number): number {
  return Math.round(rupees * 100);
}

export function rupees(paise: number): number {
  return paise / 100;
}

export function formatMoney(paise: number, opts: { symbol?: boolean; decimals?: 'auto' | 'always' | 'never' } = {}): string {
  const symbol = opts.symbol !== false;
  const decimals = opts.decimals ?? 'auto';
  const value = Math.abs(paise) / 100;
  const hasFraction = Math.round(Math.abs(paise)) % 100 !== 0;
  const digits = decimals === 'always' ? 2 : decimals === 'never' ? 0 : hasFraction ? 2 : 0;
  const body = value.toLocaleString('en-IN', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
  return `${paise < 0 ? '−' : ''}${symbol ? '₹' : ''}${body}`;
}

export function formatQty(qty: number): string {
  if (Number.isInteger(qty)) return String(qty);
  const fixed = qty.toFixed(3).replace(/0+$/, '').replace(/\.$/, '');
  return fixed;
}

export function lineGrossPaise(pricePaise: number, qty: number): number {
  return Math.round(pricePaise * qty);
}

/** Tax component of a tax-inclusive amount, rounded per line. */
export function includedTaxPaise(grossPaise: number, rate: number): number {
  if (!rate) return 0;
  return Math.round((grossPaise * rate) / (100 + rate));
}

export interface TotalsInput {
  pricePaise: number;
  qty: number;
  taxRate: number;
}

export interface Totals {
  taxablePaise: number;
  taxPaise: number;
  totalPaise: number;
  taxByRate: { rate: number; taxablePaise: number; taxPaise: number }[];
}

export function computeTotals(lines: TotalsInput[]): Totals {
  const byRate = new Map<number, { taxablePaise: number; taxPaise: number }>();
  let taxable = 0;
  let tax = 0;
  let total = 0;
  for (const line of lines) {
    const gross = lineGrossPaise(line.pricePaise, line.qty);
    const lineTax = includedTaxPaise(gross, line.taxRate);
    const lineTaxable = gross - lineTax;
    total += gross;
    tax += lineTax;
    taxable += lineTaxable;
    const bucket = byRate.get(line.taxRate) ?? { taxablePaise: 0, taxPaise: 0 };
    bucket.taxablePaise += lineTaxable;
    bucket.taxPaise += lineTax;
    byRate.set(line.taxRate, bucket);
  }
  return {
    taxablePaise: taxable,
    taxPaise: tax,
    totalPaise: total,
    taxByRate: [...byRate.entries()]
      .map(([rate, v]) => ({ rate, ...v }))
      .sort((a, b) => a.rate - b.rate),
  };
}

/** Financial year label for an invoice number, e.g. 2026-11-29 -> "26-27". */
export function financialYearLabel(dateISO: string): string {
  const d = new Date(dateISO);
  const year = d.getFullYear();
  const month = d.getMonth() + 1;
  const startYear = month >= 4 ? year : year - 1;
  const two = (n: number) => String(n % 100).padStart(2, '0');
  return `${two(startYear)}-${two(startYear + 1)}`;
}

import type { AgingBucket, LedgerAging } from '../shared/types';

const BUCKETS: { key: AgingBucket; te: string; en: string }[] = [
  { key: 'd0to15', te: '0–15 రోజులు', en: '0–15 days' },
  { key: 'd16to30', te: '16–30 రోజులు', en: '16–30 days' },
  { key: 'd31to60', te: '31–60 రోజులు', en: '31–60 days' },
  { key: 'd60plus', te: '60+ రోజులు', en: '60+ days' },
];

const money = (paise: number, en: boolean) => new Intl.NumberFormat(en ? 'en-IN' : 'te-IN', {
  style: 'currency', currency: 'INR', maximumFractionDigits: 0,
}).format((paise || 0) / 100);

/** A compact read-only summary of how old the pending balances are. */
export default function LedgerAgingSummary({ aging, en }: { aging: LedgerAging; en: boolean }) {
  const t = (te: string, english: string) => (en ? english : te);
  const counts = Object.fromEntries(BUCKETS.map(bucket => [bucket.key, 0])) as Record<AgingBucket, number>;
  for (const row of aging.customers) {
    for (const bucket of BUCKETS) if (row.buckets[bucket.key] > 0) counts[bucket.key] += 1;
  }

  return (
    <section className="card ledger-aging" aria-label={t('బాకీ వయస్సు', 'Udhar aging')}>
      <div className="ledger-aging-head">
        <h2>{t('బాకీ వయస్సు', 'Udhar aging')}</h2>
        <strong>{money(aging.totals.balancePaise, en)}</strong>
      </div>
      <div className="aging-buckets">
        {BUCKETS.map(bucket => (
          <div key={bucket.key} className={`aging-bucket ${bucket.key}`}>
            <small>{en ? bucket.en : bucket.te}</small>
            <b>{money(aging.totals.buckets[bucket.key], en)}</b>
            <small>
              {counts[bucket.key]} {counts[bucket.key] === 1 ? t('కస్టమర్', 'customer') : t('కస్టమర్లు', 'customers')}
            </small>
          </div>
        ))}
      </div>
    </section>
  );
}

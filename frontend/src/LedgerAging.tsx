import { useMemo, useState } from 'react';
import type {
  AgingBucket,
  Customer,
  CustomerAging,
  CustomerLedger,
  LedgerAging,
  Shop,
} from '../shared/types';
import { billDate } from './billDate';
import { balanceImageFile } from './invoiceImage';
import { balanceShareText, shareBalanceFile } from './invoiceShare';

const BUCKETS: { key: AgingBucket; te: string; en: string; short: string }[] = [
  { key: 'd0to15', te: '0–15 రోజులు', en: '0–15 days', short: '0–15' },
  { key: 'd16to30', te: '16–30 రోజులు', en: '16–30 days', short: '16–30' },
  { key: 'd31to60', te: '31–60 రోజులు', en: '31–60 days', short: '31–60' },
  { key: 'd60plus', te: '60+ రోజులు', en: '60+ days', short: '60+' },
];

const money = (paise: number, en: boolean) => new Intl.NumberFormat(en ? 'en-IN' : 'te-IN', {
  style: 'currency', currency: 'INR', maximumFractionDigits: 2,
}).format((paise || 0) / 100);

/** The statement text plus one line naming how long the balance has waited. */
function reminderText(shop: Shop | undefined, row: CustomerAging, entries: CustomerLedger['entries'], en: boolean): string {
  const line = en
    ? `This balance has been pending for ${row.oldestDays} days. Kindly pay when you can.`
    : `ఈ బాకీ ${row.oldestDays} రోజుల నుంచి ఉంది. దయచేసి తగినప్పుడు చెల్లించండి.`;
  return `${balanceShareText(shop, row.customerName, row.balancePaise, entries, en)}\n${line}`;
}

export default function LedgerAging({ aging, customers, shop, en, onOpen }: {
  aging: LedgerAging;
  customers: Customer[];
  shop: Shop | undefined;
  en: boolean;
  onOpen: (customer: Customer) => void;
}) {
  const t = (te: string, english: string) => (en ? english : te);
  const [filter, setFilter] = useState<AgingBucket | null>(null);
  const [busyId, setBusyId] = useState('');
  const [status, setStatus] = useState('');
  const [sentToday, setSentToday] = useState<Record<string, boolean>>({});

  const customersById = useMemo(() => new Map(customers.map(customer => [customer.id, customer])), [customers]);
  const counts = useMemo(() => {
    const totals = Object.fromEntries(BUCKETS.map(bucket => [bucket.key, 0])) as Record<AgingBucket, number>;
    for (const row of aging.customers) {
      for (const bucket of BUCKETS) if (row.buckets[bucket.key] > 0) totals[bucket.key] += 1;
    }
    return totals;
  }, [aging.customers]);

  const rows = filter ? aging.customers.filter(row => row.buckets[filter] > 0) : aging.customers;

  const remind = async (row: CustomerAging) => {
    const customer = customersById.get(row.customerId);
    if (!customer || busyId) return;
    setBusyId(row.customerId);
    setStatus('');
    try {
      const response = await fetch(`/api/customers/${row.customerId}/ledger`, { credentials: 'same-origin' });
      if (!response.ok) throw new Error(t('బాకీ వివరాలు తెలియలేదు', 'Could not load the statement'));
      const ledger = await response.json() as CustomerLedger;
      const file = await balanceImageFile(
        shop || { name: 'Bill Master' },
        row.customerName,
        ledger.balancePaise,
        ledger.entries,
        en,
      );
      const result = await shareBalanceFile(file, customer, reminderText(shop, row, ledger.entries, en), en);
      if (result === 'cancelled') return;
      setSentToday(previous => ({ ...previous, [row.customerId]: true }));
      setStatus(result === 'shared'
        ? t('స్టేట్‌మెంట్ పంపబడింది', 'Statement sent')
        : t('ఇమేజ్ డౌన్‌లోడ్ అయింది — WhatsApp లో జోడించండి', 'Image downloaded — attach it in WhatsApp'));
      try {
        const saved = await fetch(`/api/customers/${row.customerId}/reminders`, { method: 'POST', credentials: 'same-origin' });
        if (!saved.ok && saved.status !== 409) throw new Error(String(saved.status));
      } catch {
        setStatus(t('స్టేట్‌మెంట్ పంపబడింది — గుర్తు నమోదు కాలేదు', 'Statement sent — the reminder was not saved'));
      }
    } catch (error: any) {
      setStatus(error?.message || t('గుర్తు చేయలేకపోయాం', 'Could not prepare the reminder'));
    } finally {
      setBusyId('');
    }
  };

  return (
    <section className="card aging-card" aria-labelledby="aging-title">
      <div className="section-head">
        <div>
          <p className="eyebrow">{t('వసూళ్లు', 'Collections')}</p>
          <h2 id="aging-title">{t('బాకీ వయస్సు', 'Udhar aging')}</h2>
        </div>
        <strong className="large-money">{money(aging.totals.balancePaise, en)}</strong>
      </div>

      <div className="aging-buckets" role="group" aria-label={t('బాకీ బకెట్లు', 'Balance buckets')}>
        {BUCKETS.map(bucket => (
          <button
            key={bucket.key}
            type="button"
            className={`aging-bucket ${bucket.key} ${filter === bucket.key ? 'active' : ''}`}
            aria-pressed={filter === bucket.key}
            onClick={() => setFilter(filter === bucket.key ? null : bucket.key)}
          >
            <small>{en ? bucket.en : bucket.te}</small>
            <b>{money(aging.totals.buckets[bucket.key], en)}</b>
            <small>{counts[bucket.key]} {counts[bucket.key] === 1 ? t('కస్టమర్', 'customer') : t('కస్టమర్‌లు', 'customers')}</small>
          </button>
        ))}
      </div>

      {rows.length === 0 ? (
        <p className="muted aging-empty">
          {aging.customers.length === 0
            ? t('బాకీ ఉన్న కస్టమర్లు లేరు 🎉', 'No pending balances 🎉')
            : t('ఈ బకెట్‌లో బాకీ లేదు.', 'No balances in this bucket.')}
        </p>
      ) : (
        <ul className="aging-list">
          {rows.map(row => {
            const remindedToday = Boolean(sentToday[row.customerId]) || row.remindedToday;
            return (
              <li key={row.customerId} className="aging-row">
                <button
                  type="button"
                  className="aging-main"
                  onClick={() => {
                    const customer = customersById.get(row.customerId);
                    if (customer) onOpen(customer);
                  }}
                >
                  <span className="avatar">{row.customerName.slice(0, 1)}</span>
                  <span className="aging-who">
                    <b>{row.customerName}</b>
                    {row.customerClass && (
                      <span className="customer-tag">
                        {row.customerClass === 'new'
                          ? t('కొత్త కస్టమర్', 'New customer')
                          : t('వاقضగా వస్తsteller', 'Returning customer')}
                      </span>
                    )}
                    <small>
                      {row.oldestDays === 0
                        ? t('ఈరోజు బాకీ', 'Due today')
                        : `${row.oldestDays} ${t('రోజుల నుంచి బాకీ', 'days overdue')}`}
                      {' · '}
                      {BUCKETS.find(bucket => bucket.key === row.bucketKey)?.short}
                    </small>
                    <small>
                      {row.daysSinceLastPayment == null
                        ? t('ఇంకా చెల్లింపు లేదు', 'No payment yet')
                        : row.daysSinceLastPayment === 0
                          ? t('చెల్లింపు ఈరోజే', 'Paid today')
                          : `${t('చివరి చెల్లింపు', 'Last payment')} ${row.daysSinceLastPayment} ${t('రోజుల క్రితం', 'days ago')}`}
                    </small>
                    {(row.lastReminderISO || remindedToday) && (
                      <small className={`aging-reminded ${remindedToday ? 'is-today' : ''}`}>
                        {remindedToday
                          ? t('ఈరోజే గుర్తు చేశారు', 'Reminded today')
                          : row.lastReminderISO && `${t('చివరి గుర్తు', 'Last reminder')} ${billDate(row.lastReminderISO)}`}
                      </small>
                    )}
                  </span>
                  <strong className="aging-due">{money(row.balancePaise, en)}</strong>
                </button>
                <button
                  type="button"
                  className="aging-remind"
                  disabled={Boolean(busyId) || remindedToday}
                  onClick={() => { void remind(row); }}
                  aria-label={remindedToday
                    ? `${t('ఈరోజే గుర్తు చేశారు', 'Already reminded today')} — ${row.customerName}`
                    : `${t('WhatsApp లో గుర్తు చేయండి', 'Remind on WhatsApp')} — ${row.customerName}`}
                  title={remindedToday
                    ? t('ఈరోజే గుర్తు చేశారు', 'Already reminded today')
                    : t('స్టేట్‌మెంట్‌తో గుర్తు చేయండి', 'Send a reminder with the statement')}
                >
                  <span aria-hidden="true">{busyId === row.customerId ? '…' : remindedToday ? '✓' : '🔔'}</span>
                  <span className="aging-remind-text">
                    {remindedToday ? t('పంపారు', 'Sent today') : t('గుర్తు', 'Remind')}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}

      {status && <p className="aging-status" role="status">{status}</p>}
    </section>
  );
}

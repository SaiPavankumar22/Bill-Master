import { useState } from 'react';
import type { Customer, CustomerAging, CustomerLedger, Shop } from '../shared/types';
import { balanceImageFile } from './invoiceImage';
import { balanceShareText, shareBalanceFile } from './invoiceShare';

/** The statement text plus one line naming how long the balance has waited. */
function reminderText(shop: Shop | undefined, row: CustomerAging | undefined, balancePaise: number, entries: CustomerLedger['entries'], en: boolean): string {
  const text = balanceShareText(shop, row?.customerName || '', balancePaise, entries, en);
  if (!row) return text;
  const line = en
    ? `This balance has been pending for ${row.oldestDays} days. Kindly pay when you can.`
    : `ఈ బాకీ ${row.oldestDays} రోజుల నుంచి ఉంది. దయచేసి తగినప్పుడు చెల్లించండి.`;
  return `${text}\n${line}`;
}

/** Sends the customer's balance statement on WhatsApp and records the reminder. */
export default function LedgerRemind({ customer, row, shop, en, onStatus }: {
  customer: Customer;
  row?: CustomerAging;
  shop: Shop | undefined;
  en: boolean;
  onStatus: (message: string) => void;
}) {
  const t = (te: string, english: string) => (en ? english : te);
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const remindedToday = sent || Boolean(row?.remindedToday);

  const remind = async () => {
    if (busy || remindedToday) return;
    setBusy(true);
    try {
      const response = await fetch(`/api/customers/${customer.id}/ledger`, { credentials: 'same-origin' });
      if (!response.ok) throw new Error(t('బాకీ వివరాలు తెలియలేదు', 'Could not load the statement'));
      const ledger = await response.json() as CustomerLedger;
      const file = await balanceImageFile(
        shop || { name: 'Bill Master' },
        customer.name,
        ledger.balancePaise,
        ledger.entries,
        en,
      );
      const result = await shareBalanceFile(file, customer, reminderText(shop, row, ledger.balancePaise, ledger.entries, en), en);
      if (result === 'cancelled') return;
      setSent(true);
      onStatus(result === 'shared'
        ? t('స్టేట్‌మెంట్ పంపబడింది', 'Statement sent')
        : t('ఇమేజ్ డౌన్‌లోడ్ అయింది — WhatsApp లో జోడించండి', 'Image downloaded — attach it in WhatsApp'));
      try {
        const saved = await fetch(`/api/customers/${customer.id}/reminders`, { method: 'POST', credentials: 'same-origin' });
        if (!saved.ok && saved.status !== 409) throw new Error(String(saved.status));
      } catch {
        onStatus(t('స్టేట్‌మెంట్ పంపబడింది — గుర్తు నమోదు కాలేదు', 'Statement sent — the reminder was not saved'));
      }
    } catch (error: any) {
      onStatus(error?.message || t('గుర్తు చేయలేకపోయాం', 'Could not prepare the reminder'));
    } finally {
      setBusy(false);
    }
  };

  const label = remindedToday
    ? t('ఈరోజే గుర్తు చేశారు', 'Already reminded today')
    : t('WhatsApp లో గుర్తు చేయండి', 'Remind on WhatsApp');

  return (
    <button
      type="button"
      className={`remind-btn ${remindedToday ? 'is-sent' : ''}`}
      disabled={busy || remindedToday}
      onClick={() => { void remind(); }}
      aria-label={`${label} — ${customer.name}`}
      title={label}
    >
      <span aria-hidden="true">{busy ? '…' : remindedToday ? '✓' : '🔔'}</span>
    </button>
  );
}

import type { Customer, Invoice, Shop } from '../shared/types';
import { shareFile } from './shareFile';

const money = (paise: number) => new Intl.NumberFormat('te-IN', {
  style: 'currency', currency: 'INR', maximumFractionDigits: 2,
}).format((paise || 0) / 100);

const dateLabel = (iso: string) => new Date(iso).toLocaleDateString('te-IN', { timeZone: 'Asia/Kolkata' });

/** The message body shared by the text, image and PDF actions. */
export function invoiceShareText(
  invoice: Invoice,
  shop: Shop | undefined,
  customer?: Customer | null,
  balances: Record<string, number> = {},
): string {
  const after = invoice.balanceAfterPaise ?? (customer ? balances[customer.id] || 0 : 0);
  const before = invoice.balanceBeforePaise
    ?? (invoice.paymentMode === 'udhar' ? after - invoice.totalPaise : after);
  return [
    `${shop?.name || 'బిల్ మాస్టర్'}${shop?.gstin ? `\nGSTIN ${shop.gstin}` : ''}`,
    `తేదీ ${dateLabel(invoice.dateISO)}`,
    `బిల్లు ${invoice.number}`,
    ...invoice.lines.map(line => `${line.nameTe} ${line.qty} × ${money(line.unitPricePaise)} = ${money(line.grossPaise)}`),
    `పన్ను ${money(invoice.taxPaise)}`,
    `మొత్తం ${money(invoice.totalPaise)}`,
    ...(invoice.paymentMode === 'udhar'
      ? [`పాత బాకీ ${money(before)}`, `కొత్త బాకీ ${money(after)}`]
      : []),
  ].join('\n');
}

/** wa.me link for this customer, with the India prefix for a 10-digit local number. */
export function whatsappUrl(customer: Customer | null | undefined, text: string): string {
  const digits = (customer?.phone || '').replace(/\D/g, '');
  const local = digits.length === 11 && digits.startsWith('0') ? digits.slice(1) : digits;
  const target = local.length === 10 ? `91${local}` : local;
  return `https://wa.me/${target}?text=${encodeURIComponent(text)}`;
}

/** Share the file, or download it and open WhatsApp so it can be attached. */
export async function shareInvoiceFile(
  file: File,
  invoice: Invoice,
  customer: Customer | null,
  text: string,
): Promise<'shared' | 'downloaded' | 'cancelled'> {
  const result = await shareFile(file, `Bill ${invoice.number}`, text);
  if (result === 'downloaded') {
    window.open(
      whatsappUrl(customer, `${text}\n\n${file.name} డౌన్‌లోడ్ అయింది. దాన్ని WhatsApp లో జోడించండి.`),
      '_blank',
    );
  }
  return result;
}
import type { Customer, Item, Invoice, LedgerEntry, Shop } from '../shared/types';
import { billDate } from './billDate';
import { shareFile } from './shareFile';

const currency = (paise: number, en: boolean) => new Intl.NumberFormat(en ? 'en-IN' : 'te-IN', {
  style: 'currency', currency: 'INR', maximumFractionDigits: 2,
}).format((paise || 0) / 100);

/** Shop name, address and phone, as every shared message prints them. */
const shopLines = (shop: Shop | undefined, en: boolean) => [
  shop?.name || (en ? 'Bill Master' : 'బిల్ మాస్టర్'),
  shop?.address || '',
  shop?.phone ? (en ? `Phone ${shop.phone}` : `ఫోన్ ${shop.phone}`) : '',
  shop?.gstin ? `GSTIN ${shop.gstin}` : '',
].filter(Boolean);

/** The message body shared by the text, image and PDF actions. */
export function invoiceShareText(
  invoice: Invoice,
  shop: Shop | undefined,
  customer?: Customer | null,
  balances: Record<string, number> = {},
  en = false,
  items: Item[] = [],
): string {
  const money = (paise: number) => currency(paise, en);
  const after = invoice.balanceAfterPaise ?? (customer ? balances[customer.id] || 0 : 0);
  const before = invoice.balanceBeforePaise
    ?? (invoice.paymentMode === 'udhar' ? after - invoice.totalPaise : after);
  return [
    ...shopLines(shop, en),
    en ? `Date ${billDate(invoice.dateISO)}` : `తేదీ ${billDate(invoice.dateISO)}`,
    en ? `Bill ${invoice.number}` : `బిల్లు ${invoice.number}`,
    ...invoice.lines.map(line => `${
      en
        ? items.find(row => row.id === line.itemId)?.nameEn || line.nameEn || line.nameTe
        : line.nameTe
    } ${line.qty} × ${money(line.unitPricePaise)} = ${money(line.grossPaise)}`),
    ...(invoice.showGst === false ? [] : [en ? `GST ${money(invoice.taxPaise)}` : `పన్ను ${money(invoice.taxPaise)}`]),
    en ? `Total ${money(invoice.totalPaise)}` : `మొత్తం ${money(invoice.totalPaise)}`,
    ...(invoice.paymentMode === 'udhar'
      ? (en
        ? [`Old balance ${money(before)}`, `New balance ${money(after)}`]
        : [`పాత బాకీ ${money(before)}`, `కొత్త బాకీ ${money(after)}`])
      : []),
  ].join('\n');
}

/** A customer's remaining balance, with their last few payments. */
export function balanceShareText(
  shop: Shop | undefined,
  customerName: string,
  balancePaise: number,
  entries: LedgerEntry[] = [],
  en = false,
): string {
  const money = (paise: number) => currency(paise, en);
  const paid = entries.filter(entry => entry.kind === 'payment').slice(0, 5);
  const status = en
    ? balancePaise > 0
      ? `Balance to pay ${money(balancePaise)}`
      : balancePaise < 0
        ? `${money(-balancePaise)} extra is in your account`
        : 'No balance due. Thank you.'
    : balancePaise > 0
      ? `మీరు ఇవ్వాల్సిన బాకీ ${money(balancePaise)}`
      : balancePaise < 0
        ? `మీ ఖాతాలో ${money(-balancePaise)} అదనంగా ఉంది`
        : 'మీ ఖాతాలో బాకీ లేదు. ధన్యవాదాలు.';
  return [
    ...shopLines(shop, en),
    en ? `Hello ${customerName},` : `నమస్కారం ${customerName} గారు,`,
    status,
    ...paid.map(entry => (en
      ? `${money(entry.creditPaise)} paid on ${billDate(entry.dateISO)}`
      : `${billDate(entry.dateISO)} న ${money(entry.creditPaise)} చెల్లించారు`)),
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
async function shareWithWhatsApp(
  file: File,
  title: string,
  customer: Customer | null,
  text: string,
  en: boolean,
): Promise<'shared' | 'downloaded' | 'cancelled'> {
  const result = await shareFile(file, title, text);
  if (result === 'downloaded') {
    const hint = en
      ? `${file.name} was downloaded. Attach it in WhatsApp.`
      : `${file.name} డౌన్‌లోడ్ అయింది. దాన్ని WhatsApp లో జోడించండి.`;
    window.open(whatsappUrl(customer, `${text}\n\n${hint}`), '_blank');
  }
  return result;
}

export const shareInvoiceFile = (
  file: File,
  invoice: Invoice,
  customer: Customer | null,
  text: string,
  en = false,
) => shareWithWhatsApp(file, `Bill ${invoice.number}`, customer, text, en);

/** A balance statement image or PDF shared the same way. */
export const shareBalanceFile = (
  file: File,
  customer: Customer | null,
  text: string,
  en = false,
) => shareWithWhatsApp(file, 'Balance statement', customer, text, en);

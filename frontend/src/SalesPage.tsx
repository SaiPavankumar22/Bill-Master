import { useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import type { Customer, Item, Invoice, Payment, Shop } from '../shared/types';
import { billDate } from './billDate';
import { invoiceImageFile } from './invoiceImage';
import { invoiceShareText, shareInvoiceFile, whatsappUrl } from './invoiceShare';
import { downloadDailySalesPdf, invoicePdfFile } from './reportDocuments';

const money = (paise: number) => new Intl.NumberFormat('te-IN', {
  style: 'currency', currency: 'INR', maximumFractionDigits: 2,
}).format((paise || 0) / 100);

const businessDay = (iso: string) => iso.slice(0, 10);

const dayLabel = (date: string, en: boolean) => new Date(`${date}T12:00:00`).toLocaleDateString(
  en ? 'en-IN' : 'te-IN',
  { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' },
);

const timeLabel = (iso: string, en: boolean) => new Date(iso).toLocaleTimeString(
  en ? 'en-IN' : 'te-IN',
  { hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Kolkata' },
);

const todayInIndia = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' });

const unitLabel = (unit: string) => ({
  kg: 'kg', g: 'g', litre: 'L', ml: 'ml', pc: 'pc', packet: 'packet', dozen: 'dozen', bag: 'bag',
}[unit] || unit);

const modeLabel = (mode: Payment['mode'], en: boolean) => mode === 'upi'
  ? 'UPI'
  : mode === 'other'
    ? (en ? 'Other' : 'ఇతర')
    : (en ? 'Cash' : 'నగదు');

type Props = {
  en: boolean;
  shop: Shop | null;
  items: Item[];
  customers: Customer[];
  balances: Record<string, number>;
  loadInvoices: () => Promise<Invoice[]>;
  loadPayments: () => Promise<Payment[]>;
};

export default function SalesPage({ en, shop, items, customers, balances, loadInvoices, loadPayments }: Props) {
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [payments, setPayments] = useState<Payment[]>([]);
  const [view, setView] = useState<'sales' | 'collections'>('sales');
  const [openId, setOpenId] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [date, setDate] = useState('');
  const [search, setSearch] = useState('');
  const [downloadingDate, setDownloadingDate] = useState('');
  const [pdfGst, setPdfGst] = useState(true);
  const [sharing, setSharing] = useState('');
  const [shareError, setShareError] = useState('');

  const t = (te: string, english: string) => en ? english : te;
  const today = todayInIndia();

  useEffect(() => {
    let active = true;
    setLoading(true);
    Promise.all([loadInvoices(), loadPayments()])
      .then(([rows, collected]) => {
        if (!active) return;
        setInvoices(rows);
        setPayments(collected);
        setError('');
      })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : t('అమ్మకాలు లోడ్ కాలేదు', 'Could not load sales'));
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
    // The page loads once per visit; the parent API closures intentionally stay out of this effect.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const query = search.trim().toLocaleLowerCase();
  const filtered = useMemo(() => invoices.filter(invoice => {
    if (date && businessDay(invoice.dateISO) !== date) return false;
    if (!query) return true;
    return `${invoice.number} ${invoice.customerName} ${invoice.lines.map(line => line.nameTe).join(' ')}`
      .toLocaleLowerCase().includes(query);
  }), [date, invoices, query]);

  const filteredPayments = useMemo(() => payments.filter(payment => {
    if (date && businessDay(payment.dateISO) !== date) return false;
    if (!query) return true;
    return `${payment.customerName} ${payment.mode} ${payment.note || ''}`.toLocaleLowerCase().includes(query);
  }), [date, payments, query]);

  const groups = useMemo(() => {
    const byDay = new Map<string, Invoice[]>();
    for (const invoice of filtered) {
      const day = businessDay(invoice.dateISO);
      byDay.set(day, [...(byDay.get(day) || []), invoice]);
    }
    return [...byDay.entries()]
      .sort(([left], [right]) => right.localeCompare(left))
      .map(([day, rows]) => ({
        date: day,
        invoices: [...rows].sort((left, right) => right.dateISO.localeCompare(left.dateISO)),
      }));
  }, [filtered]);

  const paymentGroups = useMemo(() => {
    const byDay = new Map<string, Payment[]>();
    for (const payment of filteredPayments) {
      const day = businessDay(payment.dateISO);
      byDay.set(day, [...(byDay.get(day) || []), payment]);
    }
    return [...byDay.entries()]
      .sort(([left], [right]) => right.localeCompare(left))
      .map(([day, rows]) => ({
        date: day,
        payments: [...rows].sort((left, right) => right.dateISO.localeCompare(left.dateISO)),
      }));
  }, [filteredPayments]);

  const activeFiltered = filtered.filter(invoice => invoice.status !== 'void');
  const salesTotal = activeFiltered.reduce((sum, invoice) => sum + invoice.totalPaise, 0);
  const cashTotal = activeFiltered
    .filter(invoice => invoice.paymentMode === 'cash')
    .reduce((sum, invoice) => sum + invoice.totalPaise, 0);
  const collectedTotal = filteredPayments.reduce((sum, payment) => sum + payment.amountPaise, 0);
  const cashCollected = filteredPayments
    .filter(payment => payment.mode === 'cash')
    .reduce((sum, payment) => sum + payment.amountPaise, 0);

  const download = async (day: string) => {
    if (!shop) return;
    const dayInvoices = invoices.filter(invoice => businessDay(invoice.dateISO) === day);
    if (!dayInvoices.length) {
      setError(t('ఈ రోజుకు అమ్మకాలు లేవు.', 'There are no sales for this day.'));
      return;
    }
    setDownloadingDate(day);
    setError('');
    try {
      await downloadDailySalesPdf(day, dayInvoices, shop, en, pdfGst);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : t('PDF తయారు చేయలేకపోయాం', 'Could not create the PDF'));
    } finally {
      setDownloadingDate('');
    }
  };

  const pdfButton = (day: string, compact = false) => (
    <button
      className={compact ? 'text-btn sales-pdf-small' : 'secondary sales-pdf'}
      onClick={() => { void download(day); }}
      disabled={Boolean(downloadingDate)}
    >
      {downloadingDate === day ? t('PDF తయారవుతోంది…', 'Preparing PDF…') : compact ? t('PDF', 'PDF') : t('ఈ రోజు PDF', "Today's PDF")}
    </button>
  );

  const shopLine = [shop?.address, shop?.phone, shop?.gstin ? `GSTIN ${shop.gstin}` : ''].filter(Boolean).join(' · ');

  const customerFor = (invoice: Invoice) => customers.find(customer => customer.id === invoice.customerId) || null;
  const billText = (invoice: Invoice) => invoiceShareText(invoice, shop || undefined, customerFor(invoice), balances, en, items);

  const shareBillText = (invoice: Invoice) => {
    if (!window.confirm(t('ఈ బిల్లు WhatsApp లో పంపాలా?', 'Send this bill on WhatsApp?'))) return;
    window.open(whatsappUrl(customerFor(invoice), billText(invoice)), '_blank');
  };

  const shareBillFile = async (invoice: Invoice, kind: 'image' | 'pdf') => {
    const question = kind === 'image'
      ? t('ఈ బిల్లు ఇమేజ్ రూపంలో WhatsApp లో పంపాలా?', 'Send this bill as an image on WhatsApp?')
      : t('ఈ బిల్లు PDF రూపంలో WhatsApp లో పంపాలా?', 'Send this bill as a PDF on WhatsApp?');
    if (!window.confirm(question)) return;
    setSharing(`${invoice.id}-${kind}`);
    setShareError('');
    try {
      const billShop = shop || { name: 'Bill Master' };
      const file = kind === 'image'
        ? await invoiceImageFile(invoice, billShop, en, items)
        : await invoicePdfFile(invoice, billShop, en, items);
      await shareInvoiceFile(file, invoice, customerFor(invoice), billText(invoice), en);
    } catch (reason) {
      setShareError(reason instanceof Error
        ? reason.message
        : t('బిల్లు ఫైల్ తయారు చేయలేకపోయాం', 'Could not create the bill file'));
    } finally {
      setSharing('');
    }
  };

  const detail = (invoice: Invoice) => {
    const before = invoice.balanceBeforePaise ?? 0;
    const after = invoice.balanceAfterPaise ?? (invoice.paymentMode === 'udhar' ? before + invoice.totalPaise : before);
    return (
      <div className="sales-detail">
        <div className="sales-detail-head">
          <div>
            <b>{shop?.name || t('దుకాణం', 'Shop')}</b>
            {shopLine && <small>{shopLine}</small>}
          </div>
          <div className="sales-detail-meta">
            <b>{invoice.number}</b>
            <small>{billDate(invoice.dateISO)} · {timeLabel(invoice.dateISO, en)}</small>
          </div>
        </div>
        <div className="sales-detail-scroll">
        <table className="sales-detail-lines">
          <thead>
            <tr>
              <th>{t('వస్తువు', 'Item')}</th>
              <th className="num">{t('పరిమాణం', 'Qty')}</th>
              <th className="num">{t('ధర', 'Rate')}</th>
              <th className="num">{t('పన్ను', 'GST')}</th>
              <th className="num">{t('మొత్తం', 'Amount')}</th>
            </tr>
          </thead>
          <tbody>
            {invoice.lines.map((line, index) => (
              <tr key={`${line.itemId}-${index}`}>
                <td>{line.nameTe}</td>
                <td className="num">{Number(line.qty.toFixed(3))} {unitLabel(line.unit)}</td>
                <td className="num">{money(line.unitPricePaise)}</td>
                <td className="num">{line.taxRate}% · {money(line.taxPaise)}</td>
                <td className="num strong">{money(line.grossPaise)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
        <div className="sales-detail-totals">
          <div><span>{t('పన్ను విలువ', 'Taxable value')}</span><span>{money(invoice.taxablePaise)}</span></div>
          <div><span>{t('పన్ను', 'Tax')}</span><span>{money(invoice.taxPaise)}</span></div>
          <div className="grand"><span>{t('బిల్లు మొత్తం', 'Invoice total')}</span><span>{money(invoice.totalPaise)}</span></div>
          {invoice.paymentMode === 'udhar' && (
            <>
              <div><span>{t('పాత బాకీ', 'Old balance')}</span><span>{money(before)}</span></div>
              <div><span>{t('కొత్త బాకీ', 'New balance')}</span><span>{money(after)}</span></div>
            </>
          )}
        </div>
        {invoice.status === 'void' && <p className="sales-note">{t('ఈ బిల్లు రద్దు చేయబడింది.', 'This bill was voided.')}</p>}
        <div className="sales-detail-share">
          <b>{t('ఈ బిల్లును కస్టమర్‌కు పంపండి', 'Send this bill to the customer')}</b>
          <div className="share-actions">
            <button className="wa" onClick={() => shareBillText(invoice)}>{t('వచనం పంపండి', 'Send text')}</button>
            <button className="wa wa-image" disabled={Boolean(sharing)} onClick={() => { void shareBillFile(invoice, 'image'); }}>
              {sharing === `${invoice.id}-image` ? t('ఫైల్ తయారవుతోంది…', 'Preparing file…') : t('ఇమేజ్ పంపండి', 'Send image')}
            </button>
            <button className="wa wa-pdf" disabled={Boolean(sharing)} onClick={() => { void shareBillFile(invoice, 'pdf'); }}>
              {sharing === `${invoice.id}-pdf` ? t('ఫైల్ తయారవుతోంది…', 'Preparing file…') : t('PDF పంపండి', 'Send PDF')}
            </button>
          </div>
          {customerFor(invoice) && !customerFor(invoice)?.phone && (
            <small>{t('ఫోన్ నంబర్ లేదు — WhatsApp లో సంప్రదింపు ఎంచుకోండి.', 'No phone number saved — pick a contact in WhatsApp.')}</small>
          )}
          {shareError && <p className="sales-error" role="alert">{shareError}</p>}
        </div>
      </div>
    );
  };

  return (
    <>
      <div className="page-title sales-title">
        <p className="eyebrow">{t('అమ్మకాల చరిత్ర', 'Sales history')}</p>
        <h1>{t('అమ్మకాలు', 'Sales')}</h1>
        <p>{t('రోజువారీ అమ్మకాలు, వసూళ్లు మరియు బిల్లు వివరాలు', 'Every day’s sales, collections and bill details')}</p>
      </div>

      <section className="card sales-card">
        <div className="sales-tabs" role="tablist">
          <button role="tab" aria-selected={view === 'sales'} className={view === 'sales' ? 'active' : ''} onClick={() => setView('sales')}>
            {t('అమ్మకాలు', 'Sales')}
          </button>
          <button role="tab" aria-selected={view === 'collections'} className={view === 'collections' ? 'active' : ''} onClick={() => setView('collections')}>
            {t('వసూళ్లు', 'Collections')}
          </button>
        </div>

        <div className="sales-toolbar">
          <label>
            {t('తేదీ', 'Date')}
            <input
              type="date"
              value={date}
              onChange={event => setDate(event.currentTarget.value)}
              aria-label={t('తేదీ ద్వారా వడపోత', 'Filter by date')}
            />
          </label>
          <label>
            {t('వెతకండి', 'Search')}
            <input
              type="search"
              value={search}
              onChange={event => setSearch(event.currentTarget.value)}
              placeholder={view === 'sales' ? t('బిల్లు, కస్టమర్, వస్తువు', 'Bill, customer, item') : t('కస్టమర్, గమనిక', 'Customer, note')}
            />
          </label>
          <div className="sales-toolbar-actions">
            <button className="text-btn" onClick={() => setDate('')} disabled={!date}>
              {t('అన్ని రోజులు', 'All days')}
            </button>
            <button className="text-btn" onClick={() => setDate(today)} disabled={date === today}>
              {t('ఈ రోజు', 'Today')}
            </button>
            {view === 'sales' && (
              <>
                <label className="gst-toggle">
                  <input
                    type="checkbox"
                    checked={pdfGst}
                    onChange={event => setPdfGst(event.currentTarget.checked)}
                  />
                  <span>{t('GST చూపించు', 'Show GST')}</span>
                </label>
                {pdfButton(date || today)}
              </>
            )}
          </div>
        </div>

        {error && <p className="sales-error" role="alert">{error}</p>}

        {view === 'sales' ? (
          <>
            <div className="report-grid sales-summary">
              <div className="report-stat"><small>{t('అమ్మకాలు', 'Sales')}</small><b>{money(salesTotal)}</b><small>{activeFiltered.length} {t('బిల్లులు', 'bills')}</small></div>
              <div className="report-stat"><small>{t('నగదు', 'Cash')}</small><b>{money(cashTotal)}</b></div>
              <div className="report-stat"><small>{t('బాకీ', 'Udhar')}</small><b>{money(salesTotal - cashTotal)}</b></div>
            </div>

            {loading && <p className="sales-state" role="status">{t('అమ్మకాలు లోడ్ అవుతున్నాయి…', 'Loading sales…')}</p>}
            {!loading && !groups.length && (
              <div className="sales-empty">
                <b>{t('ఈ వడపోతకు అమ్మకాలు లేవు', 'No sales match this filter')}</b>
                <span>{t('తేదీ లేదా వెతుకులాట మార్చి చూడండి.', 'Try another date or search.')}</span>
              </div>
            )}

            {!loading && groups.map(group => {
              const active = group.invoices.filter(invoice => invoice.status !== 'void');
              const groupSales = active.reduce((sum, invoice) => sum + invoice.totalPaise, 0);
              return (
                <article className="sales-day" key={group.date}>
                  <div className="sales-day-head">
                    <div>
                      <h2>{dayLabel(group.date, en)}</h2>
                      <p>{active.length} {t('బిల్లులు', 'bills')} · {money(groupSales)}</p>
                    </div>
                    {pdfButton(group.date, true)}
                  </div>
                  <div className="sales-table-wrap">
                    <table className="sales-table">
                      <thead>
                        <tr>
                          <th>{t('సమయం', 'Time')}</th>
                          <th>{t('బిల్లు', 'Bill')}</th>
                          <th>{t('కస్టమర్ / వస్తువులు', 'Customer / items')}</th>
                          <th>{t('మోడ్', 'Mode')}</th>
                          <th className="num">{t('మొత్తం', 'Total')}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {group.invoices.map(invoice => (
                          <InvoiceRow
                            key={invoice.id}
                            invoice={invoice}
                            en={en}
                            open={openId === invoice.id}
                            onToggle={() => setOpenId(openId === invoice.id ? '' : invoice.id)}
                            detail={detail(invoice)}
                          />
                        ))}
                      </tbody>
                    </table>
                  </div>
                </article>
              );
            })}
          </>
        ) : (
          <>
            <div className="report-grid sales-summary">
              <div className="report-stat"><small>{t('వసూళ్లు', 'Collected')}</small><b>{money(collectedTotal)}</b><small>{filteredPayments.length} {t('చెల్లింపులు', 'payments')}</small></div>
              <div className="report-stat"><small>{t('నగదు', 'Cash')}</small><b>{money(cashCollected)}</b></div>
              <div className="report-stat"><small>{t('UPI / ఇతర', 'UPI / other')}</small><b>{money(collectedTotal - cashCollected)}</b></div>
            </div>

            {loading && <p className="sales-state" role="status">{t('వసూళ్లు లోడ్ అవుతున్నాయి…', 'Loading collections…')}</p>}
            {!loading && !paymentGroups.length && (
              <div className="sales-empty">
                <b>{t('ఈ వడపోతకు వసూళ్లు లేవు', 'No collections match this filter')}</b>
                <span>{t('బాకీ పేజీలో కస్టమర్ చెల్లింపు నమోదు చేయండి.', 'Record a customer payment from the Ledger page.')}</span>
              </div>
            )}

            {!loading && paymentGroups.map(group => {
              const groupTotal = group.payments.reduce((sum, payment) => sum + payment.amountPaise, 0);
              return (
                <article className="sales-day" key={group.date}>
                  <div className="sales-day-head">
                    <div>
                      <h2>{dayLabel(group.date, en)}</h2>
                      <p>{group.payments.length} {t('చెల్లింపులు', 'payments')} · {money(groupTotal)}</p>
                    </div>
                  </div>
                  <div className="sales-table-wrap">
                    <table className="sales-table">
                      <thead>
                        <tr>
                          <th>{t('సమయం', 'Time')}</th>
                          <th>{t('కస్టమర్', 'Customer')}</th>
                          <th>{t('మోడ్', 'Mode')}</th>
                          <th>{t('గమనిక', 'Note')}</th>
                          <th className="num">{t('వచ్చిన మొత్తం', 'Received')}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {group.payments.map(payment => (
                          <tr key={payment.id}>
                            <td>{timeLabel(payment.dateISO, en)}</td>
                            <td><b>{payment.customerName}</b></td>
                            <td><span className="tag">{modeLabel(payment.mode, en)}</span></td>
                            <td>{payment.note || '—'}</td>
                            <td className="num sales-total">{money(payment.amountPaise)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </article>
              );
            })}
          </>
        )}
      </section>
    </>
  );
}

function InvoiceRow({ invoice, en, open, onToggle, detail }: {
  invoice: Invoice;
  en: boolean;
  open: boolean;
  onToggle: () => void;
  detail: ReactNode;
}) {
  const t = (te: string, english: string) => en ? english : te;
  return (
    <>
      <tr className={invoice.status === 'void' ? 'void-row' : ''}>
        <td>{timeLabel(invoice.dateISO, en)}</td>
        <td className="sales-bill">
          <button className="text-btn sales-open" onClick={onToggle} aria-expanded={open}>
            {invoice.number} <span aria-hidden="true">{open ? '▾' : '▸'}</span>
          </button>
          {invoice.status === 'void' && <small>{t('రద్దు', 'Voided')}</small>}
        </td>
        <td>
          <b>{invoice.customerName}</b>
          <small>{invoice.lines.map(line => line.nameTe).join(' · ')}</small>
        </td>
        <td><span className={`tag ${invoice.paymentMode === 'udhar' ? 'debt' : ''}`}>{invoice.paymentMode === 'udhar' ? t('బాకీ', 'Udhar') : t('నగదు', 'Cash')}</span></td>
        <td className="num sales-total">{money(invoice.totalPaise)}</td>
      </tr>
      {open && <tr className="sales-detail-row"><td colSpan={5}>{detail}</td></tr>}
    </>
  );
}

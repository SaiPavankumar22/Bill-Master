import { useEffect, useMemo, useState } from 'react';
import type { Invoice, Shop } from '../shared/types';
import { downloadDailySalesPdf } from './reportDocuments';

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

type Props = {
  en: boolean;
  shop: Shop | null;
  loadInvoices: () => Promise<Invoice[]>;
};

export default function SalesPage({ en, shop, loadInvoices }: Props) {
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [date, setDate] = useState('');
  const [search, setSearch] = useState('');
  const [downloadingDate, setDownloadingDate] = useState('');

  const t = (te: string, english: string) => en ? english : te;
  const today = todayInIndia();

  useEffect(() => {
    let active = true;
    setLoading(true);
    loadInvoices()
      .then(rows => { if (active) { setInvoices(rows); setError(''); } })
      .catch((reason: unknown) => { if (active) setError(reason instanceof Error ? reason.message : t('అమ్మకాలు లోడ్ కాలేదు', 'Could not load sales')); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
    // The page loads once per visit; the parent API closure intentionally stays out of this effect.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const filtered = useMemo(() => {
    const query = search.trim().toLocaleLowerCase();
    return invoices.filter(invoice => {
      if (date && businessDay(invoice.dateISO) !== date) return false;
      if (!query) return true;
      return `${invoice.number} ${invoice.customerName} ${invoice.lines.map(line => line.nameTe).join(' ')}`
        .toLocaleLowerCase().includes(query);
    });
  }, [date, invoices, search]);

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

  const activeFiltered = filtered.filter(invoice => invoice.status !== 'void');
  const salesTotal = activeFiltered.reduce((sum, invoice) => sum + invoice.totalPaise, 0);
  const cashTotal = activeFiltered
    .filter(invoice => invoice.paymentMode === 'cash')
    .reduce((sum, invoice) => sum + invoice.totalPaise, 0);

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
      await downloadDailySalesPdf(day, dayInvoices, shop, en);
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

  return (
    <>
      <div className="page-title sales-title">
        <p className="eyebrow">{t('అమ్మకాల చరిత్ర', 'Sales history')}</p>
        <h1>{t('అమ్మకాలు', 'Sales')}</h1>
        <p>{t('రోజువారీ అమ్మకాల జాబితా మరియు PDF', 'Every day’s sales in one place, ready to download')}</p>
      </div>

      <section className="card sales-card">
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
              placeholder={t('బిల్లు, కస్టమర్, వస్తువు', 'Bill, customer, item')}
            />
          </label>
          <div className="sales-toolbar-actions">
            <button className="text-btn" onClick={() => setDate('')} disabled={!date}>
              {t('అన్ని రోజులు', 'All days')}
            </button>
            <button className="text-btn" onClick={() => setDate(today)} disabled={date === today}>
              {t('ఈ రోజు', 'Today')}
            </button>
            {pdfButton(date || today)}
          </div>
        </div>

        {error && <p className="sales-error" role="alert">{error}</p>}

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
                      <tr key={invoice.id} className={invoice.status === 'void' ? 'void-row' : ''}>
                        <td>{timeLabel(invoice.dateISO, en)}</td>
                        <td className="sales-bill">
                          <b>{invoice.number}</b>
                          {invoice.status === 'void' && <small>{t('రద్దు', 'Voided')}</small>}
                        </td>
                        <td>
                          <b>{invoice.customerName}</b>
                          <small>{invoice.lines.map(line => line.nameTe).join(' · ')}</small>
                        </td>
                        <td><span className={`tag ${invoice.paymentMode === 'udhar' ? 'debt' : ''}`}>{invoice.paymentMode === 'udhar' ? t('బాకీ', 'Udhar') : t('నగదు', 'Cash')}</span></td>
                        <td className="num sales-total">{money(invoice.totalPaise)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </article>
          );
        })}
      </section>
    </>
  );
}

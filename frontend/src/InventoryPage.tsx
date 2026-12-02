import { useEffect, useMemo, useState } from 'react';
import { UNIT_LABELS, type InventoryOverview, type Item, type StockReceipt, type Unit } from '../shared/types';

const money = (paise: number) => new Intl.NumberFormat('te-IN', {
  style: 'currency', currency: 'INR', maximumFractionDigits: 2,
}).format((paise || 0) / 100);

const quantity = (value: number | null | undefined) => new Intl.NumberFormat('te-IN', {
  maximumFractionDigits: 3,
}).format(value ?? 0);

const unitLabel = (unit: Unit, en: boolean) => UNIT_LABELS[unit]?.[en ? 'en' : 'te'] || unit;

const dayLabel = (iso: string, en: boolean) => new Date(iso).toLocaleString(en ? 'en-IN' : 'te-IN', {
  day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Kolkata',
});

type Props = {
  en: boolean;
  items: Item[];
  load: () => Promise<InventoryOverview>;
  receive: (body: {
    itemId: string;
    qty: number;
    amountPaise: number;
    supplier?: string;
    note?: string;
  }) => Promise<{ receipt: StockReceipt; currentStockQty: number }>;
};

export default function InventoryPage({ en, items, load, receive }: Props) {
  const t = (te: string, english: string) => en ? english : te;
  const [data, setData] = useState<InventoryOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [itemId, setItemId] = useState('');
  const [qty, setQty] = useState('');
  const [amount, setAmount] = useState('');
  const [supplier, setSupplier] = useState('');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');

  useEffect(() => {
    let active = true;
    setLoading(true);
    load()
      .then(rows => { if (active) { setData(rows); setError(''); } })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : t('ఇన్వెంటరీ లోడ్ కాలేదు', 'Could not load inventory'));
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
    // The page loads once per visit; the parent loader intentionally stays out of this effect.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const selectedItem = items.find(item => item.id === itemId) || null;

  const filtered = useMemo(() => {
    const query = search.trim().toLocaleLowerCase();
    const rows = data?.items || [];
    if (!query) return rows;
    return rows.filter(row => `${row.nameTe} ${row.nameEn} ${row.aliases.join(' ')}`
      .toLocaleLowerCase().includes(query));
  }, [data, search]);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (busy) return;
    const parsedQty = Number(qty);
    if (!itemId) { setError(t('వస్తువు ఎంచుకోండి', 'Choose an item')); return; }
    if (!Number.isFinite(parsedQty) || parsedQty <= 0) {
      setError(t('ఎంత సరుకు వచ్చిందో చెప్పండి', 'Enter the delivered quantity'));
      return;
    }
    const parsedAmount = amount.trim() ? Number(amount) : 0;
    if (amount.trim() && (!Number.isFinite(parsedAmount) || parsedAmount < 0)) {
      setError(t('కొన్న ధర సరిగా లేదు', 'Enter a valid purchase cost'));
      return;
    }
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const result = await receive({
        itemId,
        qty: parsedQty,
        amountPaise: Math.round(parsedAmount * 100),
        supplier: supplier.trim() || undefined,
        note: note.trim() || undefined,
      });
      setNotice(t(
        `${result.receipt.nameTe} ${quantity(result.receipt.qty)} ${unitLabel(result.receipt.unit, en)} చేరింది. ఇప్పుడు స్టాక్ ${quantity(result.currentStockQty)}.`,
        `${quantity(result.receipt.qty)} ${unitLabel(result.receipt.unit, en)} of ${result.receipt.nameTe} received. Stock is now ${quantity(result.currentStockQty)}.`,
      ));
      setQty('');
      setAmount('');
      setSupplier('');
      setNote('');
      setData(await load());
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : t('సరుకు చేర్చలేకపోయాం', 'Could not record the delivery'));
    } finally {
      setBusy(false);
    }
  };

  const totals = data?.totals;

  return (
    <>
      <div className="page-title">
        <p className="eyebrow">{t('సరుకు నిర్వహణ', 'Stock management')}</p>
        <h1>{t('ఇన్వెంటరీ', 'Inventory')}</h1>
        <p>{t('ఎంత సరుకు కొన్నారు, ఎంత అమ్మారు, ఇప్పుడు ఎంత మిగిలింది — ఒకే చోట.', 'What you bought, what sold, and what is left on the shelf.')}</p>
      </div>

      <section className="card inventory-receive">
        <div className="section-head">
          <h2>{t('సరుకు చేర్చండి', 'Receive stock')}</h2>
          <span>{t('కొత్త డెలివరీ వచ్చినప్పుడు', 'When a delivery arrives')}</span>
        </div>
        <form className="form-grid item-form" onSubmit={submit}>
          <label className="inventory-field">
            <span>{t('వస్తువు', 'Item')}</span>
            <select value={itemId} onChange={event => setItemId(event.currentTarget.value)}>
              <option value="">{t('వస్తువు ఎంచుకోండి', 'Choose an item')}</option>
              {items.map(item => (
                <option key={item.id} value={item.id}>{item.nameTe} · {money(item.pricePaise)}</option>
              ))}
            </select>
          </label>
          <label className="inventory-field">
            <span>{t('పరిమాణం', 'Quantity')}{selectedItem ? ` (${unitLabel(selectedItem.unit, en)})` : ''}</span>
            <input type="number" min="0.001" step="0.001" inputMode="decimal" value={qty} onChange={event => setQty(event.currentTarget.value)} placeholder="0" />
          </label>
          <label className="inventory-field">
            <span>{t('కొన్న ధర ₹ (ఐచ్ఛికం)', 'Purchase cost ₹ (optional)')}</span>
            <input type="number" min="0" step="0.01" inputMode="decimal" value={amount} onChange={event => setAmount(event.currentTarget.value)} placeholder="0" />
          </label>
          <label className="inventory-field">
            <span>{t('సరఫరాదారు (ఐచ్ఛికం)', 'Supplier (optional)')}</span>
            <input value={supplier} onChange={event => setSupplier(event.currentTarget.value)} placeholder={t('పేరు', 'Name')} />
          </label>
          <label className="inventory-field inventory-field-wide">
            <span>{t('గమనిక (ఐచ్ఛికం)', 'Note (optional)')}</span>
            <input value={note} onChange={event => setNote(event.currentTarget.value)} placeholder={t('బిల్లు నంబర్, వివరాలు', 'Bill number, details')} />
          </label>
          <button className="primary" type="submit" disabled={busy || !itemId}>
            {busy ? t('చేరుస్తోంది…', 'Receiving…') : t('సరుకు చేర్చు', 'Receive stock')}
          </button>
        </form>
        {notice && <p className="inventory-notice" role="status">{notice}</p>}
        {error && <p className="sales-error" role="alert">{error}</p>}
      </section>

      {loading && <p className="sales-state" role="status">{t('ఇన్వెంటరీ లోడ్ అవుతోంది…', 'Loading inventory…')}</p>}

      {totals && (
        <section className="card">
          <div className="report-grid">
            <div className="report-stat"><small>{t('స్టాక్ విలువ', 'Stock value')}</small><b>{money(totals.stockValuePaise)}</b><small>{t('ప్రస్తుత అమ్మకం ధరలతో', 'At current sale prices')}</small></div>
            <div className="report-stat"><small>{t('కొన్న సరుకు', 'Bought in')}</small><b>{money(totals.purchasedAmountPaise)}</b><small>{totals.receiptCount} {t('డెలివరీలు', 'deliveries')}</small></div>
            <div className={`report-stat ${totals.outOfStockCount ? 'stock-out' : ''}`}><small>{t('స్టాక్ అయిపోయినవి', 'Out of stock')}</small><b>{totals.outOfStockCount}</b></div>
            <div className={`report-stat ${totals.lowStockCount ? 'stock-out' : ''}`}><small>{t('తక్కువ స్టాక్', 'Low stock')}</small><b>{totals.lowStockCount}</b></div>
            <div className="report-stat"><small>{t('రద్దు రేటు', 'Void rate')}</small><b>{totals.voidRate ?? 0}%</b><small>{totals.voidInvoices ?? 0} {t('రద్దు', 'void')} / {totals.totalInvoices ?? 0} {t('బిల్లులు', 'bills')}</small></div>
          </div>
        </section>
      )}

      <section className="card">
        <div className="section-head">
          <h2>{t('వస్తువుల స్టాక్', 'Stock by item')} · {(data?.items || []).length}</h2>
          <span>{totals?.trackedItemCount || 0} {t('ట్రాక్ చేస్తున్నవి', 'tracked')}</span>
        </div>
        <div className="inventory-search">
          <input
            type="search"
            value={search}
            onChange={event => setSearch(event.currentTarget.value)}
            placeholder={t('వస్తువు వెతకండి', 'Search an item')}
            aria-label={t('వస్తువు వెతకండి', 'Search an item')}
          />
        </div>
        {!loading && !filtered.length && (
          <p className="muted">{t('ఈ వెతుకులాటకు వస్తువులు లేవు.', 'No items match this search.')}</p>
        )}
        {filtered.length > 0 && (
          <div className="inventory-table-wrap">
            <table className="inventory-table">
              <thead>
                <tr>
                  <th>{t('వస్తువు', 'Item')}</th>
                  <th className="num">{t('కొన్నవి', 'Bought')}</th>
                  <th className="num">{t('అమ్మినవి', 'Sold')}</th>
                  <th className="num">{t('మిగిలింది', 'Left')}</th>
                  <th className="num">{t('విలువ', 'Value')}</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map(row => (
                  <tr key={row.id} className={row.lowStock || (row.stockTracked && (row.currentStockQty ?? 0) <= 0) ? 'inventory-low' : ''}>
                    <td>
                      <b>{row.nameTe}</b>
                      <small>{row.nameEn ? `${row.nameEn} · ` : ''}{money(row.pricePaise)}/{unitLabel(row.unit, en)}{row.stockTracked ? '' : ` · ${t('ట్రాకింగ్ లేదు', 'not tracked')}`}</small>
                    </td>
                    <td className="num">{row.stockTracked ? quantity(row.purchasedQty) : '—'}</td>
                    <td className="num">{quantity(row.soldQty)}</td>
                    <td className="num">
                      <strong>{row.stockTracked ? quantity(row.currentStockQty) : '—'}</strong>
                      {row.lowStock && <small className="inventory-badge">{t('తక్కువ', 'Low')}</small>}
                    </td>
                    <td className="num">{row.stockTracked ? money(row.stockValuePaise) : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="card">
        <div className="section-head">
          <h2>{t('చేరిన సరుకు', 'Stock deliveries')}</h2>
          <span>{(data?.receipts || []).length}</span>
        </div>
        {(data?.receipts || []).map(receipt => (
          <div className="inventory-receipt" key={receipt.id}>
            <div>
              <b>{receipt.nameTe}</b>
              <small>{dayLabel(receipt.dateISO, en)}{receipt.supplier ? ` · ${receipt.supplier}` : ''}{receipt.note ? ` · ${receipt.note}` : ''}</small>
            </div>
            <span className="inventory-receipt-qty">+{quantity(receipt.qty)} {unitLabel(receipt.unit, en)}</span>
            <strong>{receipt.amountPaise ? money(receipt.amountPaise) : '—'}</strong>
          </div>
        ))}
        {!loading && !(data?.receipts || []).length && (
          <p className="muted">{t('ఇంకా సరుకు చేర్చలేదు. పైన ఫారమ్‌తో డెలివరీ నమోదు చేయండి.', 'No deliveries recorded yet. Use the form above to add one.')}</p>
        )}
      </section>
    </>
  );
}
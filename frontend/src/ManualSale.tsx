import { useEffect, useMemo, useRef, useState } from 'react';
import { UNIT_LABELS, type Customer, type Invoice, type Item, type PaymentMode, type Unit } from '../shared/types';

const money = (paise: number) => new Intl.NumberFormat('te-IN', {
  style: 'currency', currency: 'INR', maximumFractionDigits: 2,
}).format((paise || 0) / 100);

const lineGross = (pricePaise: number, qty: number) => Math.round(pricePaise * (Math.round(qty * 1000) / 1000));

const unitLabel = (unit: Unit, en: boolean) => UNIT_LABELS[unit]?.[en ? 'en' : 'te'] || unit;

type ManualLine = { itemId: string; qty: number };

type Props = {
  en: boolean;
  items: Item[];
  customers: Customer[];
  balances: Record<string, number>;
  onClose: () => void;
  createCustomer: (name: string, phone: string) => Promise<Customer>;
  complete: (payload: {
    customerId: string | null;
    paymentMode: PaymentMode;
    lines: ManualLine[];
    showGst?: boolean;
  }) => Promise<Invoice>;
  onSaved: (invoice: Invoice, customer: Customer | null) => void;
};

export default function ManualSale({
  en, items, customers, balances, onClose, createCustomer, complete, onSaved,
}: Props) {
  const t = (te: string, english: string) => en ? english : te;
  const [customerId, setCustomerId] = useState('');
  const [newCustomer, setNewCustomer] = useState(false);
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [mode, setMode] = useState<PaymentMode>('cash');
  const [lines, setLines] = useState<ManualLine[]>([]);
  const [search, setSearch] = useState('');
  const [step, setStep] = useState<'edit' | 'review'>('edit');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [showGst, setShowGst] = useState(true);
  const rootRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    rootRef.current?.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }, []);

  const chosenCustomer = customers.find(customer => customer.id === customerId) || null;
  const knownBalance = chosenCustomer ? balances[chosenCustomer.id] || 0 : 0;

  const results = useMemo(() => {
    const query = search.trim().toLocaleLowerCase();
    if (!query) return items.slice(0, 8);
    return items.filter(item => `${item.nameTe} ${item.nameEn} ${item.aliases.join(' ')}`
      .toLocaleLowerCase().includes(query)).slice(0, 8);
  }, [items, search]);

  const detailed = lines.map(line => {
    const item = items.find(row => row.id === line.itemId);
    return { line, item };
  });

  const total = detailed.reduce((sum, row) => (
    row.item ? sum + lineGross(row.item.pricePaise, row.line.qty) : sum
  ), 0);

  const addItem = (item: Item) => {
    setError('');
    setLines(current => {
      const existing = current.find(row => row.itemId === item.id);
      if (existing) {
        return current.map(row => row.itemId === item.id
          ? { ...row, qty: Number((row.qty + 1).toFixed(3)) }
          : row);
      }
      return [...current, { itemId: item.id, qty: 1 }];
    });
  };

  const setQty = (itemId: string, qty: number) => {
    setLines(current => current.map(row => row.itemId === itemId
      ? { ...row, qty: Number.isFinite(qty) ? Number(qty.toFixed(3)) : row.qty }
      : row));
  };

  const removeLine = (itemId: string) => {
    setLines(current => current.filter(row => row.itemId !== itemId));
  };

  const review = () => {
    setError('');
    if (!lines.length) { setError(t('కనీసం ఒక వస్తువు చేర్చండి', 'Add at least one item')); return; }
    if (lines.some(line => !(line.qty > 0))) {
      setError(t('ప్రతి వస్తువుకు పరిమాణం సున్నా కంటే ఎక్కువ ఉండాలి', 'Every item needs a quantity above zero'));
      return;
    }
    if (newCustomer && !name.trim()) { setError(t('కొత్త కస్టమర్ పేరు రాయండి', 'Enter the new customer’s name')); return; }
    if (mode === 'udhar' && !newCustomer && !chosenCustomer) {
      setError(t('బాకీ బిల్లుకు కస్టమర్ ఎంచుకోండి', 'Choose a customer for an udhar bill'));
      return;
    }
    setStep('review');
  };

  const confirm = async () => {
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      let target: Customer | null = newCustomer ? null : chosenCustomer;
      if (newCustomer) target = await createCustomer(name.trim(), phone.trim());
      if (mode === 'udhar' && !target) {
        setError(t('బాకీ బిల్లుకు కస్టమర్ కావాలి', 'An udhar bill needs a customer'));
        return;
      }
      const invoice = await complete({
        customerId: target?.id ?? null,
        paymentMode: mode,
        showGst,
        lines: lines.map(line => ({ itemId: line.itemId, qty: line.qty })),
      });
      onSaved(invoice, target);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : t('బిల్లు సేవ్ కాలేదు', 'Could not save the bill'));
      setStep('edit');
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="card manual-sale" ref={rootRef} aria-label={t('మాన్యువల్ బిల్లు', 'Manual bill')}>
      <div className="section-head">
        <div>
          <p className="eyebrow">{t('మాట్లాడకుండా బిల్లు', 'Bill without speaking')}</p>
          <h2>{step === 'edit' ? t('మాన్యువల్ బిల్లు', 'Manual bill') : t('బిల్లు సరిచూడండి', 'Review the bill')}</h2>
        </div>
        <button type="button" className="text-btn" onClick={onClose}>{t('మూసివేయి', 'Close')}</button>
      </div>

      {step === 'edit' && (
        <>
          <div className="manual-block">
            <div className="manual-block-head">
              <b>{t('కస్టమర్', 'Customer')}</b>
              <button
                type="button"
                className="text-btn"
                onClick={() => { setNewCustomer(current => !current); setError(''); }}
              >
                {newCustomer ? t('జాబితా నుంచి ఎంచుకోండి', 'Pick from the list') : t('+ కొత్త కస్టమర్', '+ New customer')}
              </button>
            </div>
            {newCustomer ? (
              <div className="form-grid manual-customer">
                <input
                  value={name}
                  onChange={event => setName(event.currentTarget.value)}
                  placeholder={t('కస్టమర్ పేరు', 'Customer name')}
                  aria-label={t('కస్టమర్ పేరు', 'Customer name')}
                />
                <input
                  value={phone}
                  onChange={event => setPhone(event.currentTarget.value)}
                  placeholder={t('ఫోన్ (ఐచ్ఛికం)', 'Phone (optional)')}
                  inputMode="tel"
                  aria-label={t('ఫోన్ నంబర్', 'Phone number')}
                />
              </div>
            ) : (
              <label className="manual-field">
                <span>{t('జాబితా నుంచి ఎంచుకోండి', 'Choose from the list')}</span>
                <select value={customerId} onChange={event => setCustomerId(event.currentTarget.value)}>
                  <option value="">{t('వాక్-ఇన్ కస్టమర్', 'Walk-in customer')}</option>
                  {customers.map(customer => (
                    <option key={customer.id} value={customer.id}>
                      {customer.name}{balances[customer.id] ? ` · ${money(balances[customer.id])}` : ''}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {chosenCustomer && mode === 'udhar' && (
              <p className="balance-note">
                {t('ప్రస్తుత బాకీ', 'Current balance')} {money(knownBalance)} → {money(knownBalance + total)}
              </p>
            )}
          </div>

          <div className="manual-block">
            <div className="manual-block-head"><b>{t('చెల్లింపు విధానం', 'Payment mode')}</b></div>
            <div className="mode-row">
              <button type="button" className={mode === 'cash' ? 'active' : ''} onClick={() => setMode('cash')}>💵 {t('నగదు', 'Cash')}</button>
              <button type="button" className={mode === 'udhar' ? 'active' : ''} onClick={() => setMode('udhar')}>📒 {t('బాకీ', 'Udhar')}</button>
            </div>
          </div>

          <div className="manual-block">
            <div className="manual-block-head"><b>{t('వస్తువులు', 'Items')}</b></div>
            <input
              type="search"
              value={search}
              onChange={event => setSearch(event.currentTarget.value)}
              placeholder={t('వస్తువు వెతకండి', 'Search an item')}
              aria-label={t('వస్తువు వెతకండి', 'Search an item')}
              className="manual-search"
            />
            <div className="manual-item-list">
              {results.map(item => (
                <button type="button" key={item.id} className="manual-item" onClick={() => addItem(item)}>
                  <span><b>{item.nameTe}</b><small>{money(item.pricePaise)} / {unitLabel(item.unit, en)}</small></span>
                  <span aria-hidden="true">+</span>
                </button>
              ))}
              {!results.length && <p className="muted">{t('వస్తువు కనబడలేదు. వస్తువుల పేజీలో చేర్చండి.', 'No item found. Add it on the Items page.')}</p>}
            </div>
          </div>

          {detailed.length > 0 && (
            <div className="manual-lines">
              {detailed.map(({ line, item }) => item && (
                <div className="manual-line" key={line.itemId}>
                  <div>
                    <b>{item.nameTe}</b>
                    <small>{money(item.pricePaise)} / {unitLabel(item.unit, en)}</small>
                  </div>
                  <div className="qty">
                    <button type="button" onClick={() => setQty(line.itemId, line.qty - 0.5)} aria-label={t('తగ్గించు', 'Decrease')}>−</button>
                    <input
                      aria-label={`${item.nameTe} ${t('పరిమాణం', 'quantity')}`}
                      type="number"
                      min="0.001"
                      step="0.5"
                      value={line.qty}
                      onChange={event => setQty(line.itemId, Number(event.currentTarget.value))}
                    />
                    <button type="button" onClick={() => setQty(line.itemId, line.qty + 0.5)} aria-label={t('పెంచు', 'Increase')}>+</button>
                  </div>
                  <b className="manual-line-total">{money(lineGross(item.pricePaise, line.qty))}</b>
                  <button type="button" className="text-btn manual-remove" onClick={() => removeLine(line.itemId)} aria-label={t('తీసివేయి', 'Remove')}>×</button>
                </div>
              ))}
            </div>
          )}

          {error && <p className="sales-error" role="alert">{error}</p>}

          <div className="totals"><span>{t('మొత్తం', 'Total')}</span><strong>{money(total)}</strong></div>
          <button type="button" className="primary full" onClick={review} disabled={!lines.length}>
            {t('బిల్లు సరిచూడండి →', 'Review bill →')}
          </button>
          <small className="privacy">{mode === 'udhar' || newCustomer ? t('బాకీ బిల్లుకు కస్టమర్ అవసరం.', 'An udhar bill needs a customer.') : t('మీ నిర్ధారణ తర్వాతే బిల్లు సేవ్ అవుతుంది.', 'The bill is saved only after you confirm.')}</small>
        </>
      )}

      {step === 'review' && (
        <>
          <div className="manual-review">
            <div className="manual-review-row">
              <span>{t('కస్టమర్', 'Customer')}</span>
              <b>{newCustomer ? (name.trim() || t('కొత్త కస్టమర్', 'New customer')) : chosenCustomer?.name || t('వాక్-ఇన్', 'Walk-in')}</b>
            </div>
            <div className="manual-review-row">
              <span>{t('చెల్లింపు', 'Payment')}</span>
              <b>{mode === 'udhar' ? t('బాకీ', 'Udhar') : t('నగదు', 'Cash')}</b>
            </div>
            {detailed.map(({ line, item }) => item && (
              <div className="manual-review-row" key={line.itemId}>
                <span>{item.nameTe} · {line.qty} {unitLabel(item.unit, en)}</span>
                <b>{money(lineGross(item.pricePaise, line.qty))}</b>
              </div>
            ))}
          </div>
          {mode === 'udhar' && (
            <div className="balance-summary">
              <span>{t('పాత బాకీ', 'Old balance')}</span><b>{money(knownBalance)}</b>
              <span>{t('కొత్త బాకీ', 'New balance')}</span><b>{money(knownBalance + total)}</b>
            </div>
          )}
          {error && <p className="sales-error" role="alert">{error}</p>}
          <label className="gst-toggle">
            <input
              type="checkbox"
              checked={showGst}
              onChange={event => setShowGst(event.currentTarget.checked)}
            />
            <span>{t('ఈ బిల్లులో GST చూపించు', 'Show GST on this bill')}</span>
          </label>
          <div className="totals"><span>{t('మొత్తం', 'Total')}</span><strong>{money(total)}</strong></div>
          <div className="manual-review-actions">
            <button type="button" className="text-btn" onClick={() => setStep('edit')} disabled={busy}>
              ← {t('మార్చు', 'Edit')}
            </button>
            <button type="button" className="primary" onClick={() => { void confirm(); }} disabled={busy}>
              {busy ? t('సేవ్ అవుతోంది…', 'Saving…') : t('✔ నిర్ధారించి సేవ్ చేయండి', '✔ Confirm and save')}
            </button>
          </div>
        </>
      )}
    </section>
  );
}
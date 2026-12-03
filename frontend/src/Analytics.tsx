import { useEffect, useRef, useState } from 'react';
import { UNIT_LABELS, type SalesAnalytics } from '../shared/types';

/** Charts draw at the width they are given, so their labels stay readable on phones. */
function useChartWidth(fallback: number) {
  const ref = useRef<HTMLDivElement | null>(null);
  const [width, setWidth] = useState(fallback);
  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    const measure = () => {
      const next = Math.round(element.getBoundingClientRect().width);
      if (next > 0) setWidth(Math.max(280, next));
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  return [ref, width] as const;
}

const MONTHS = [
  { te: 'జనవరి', en: 'January' },
  { te: 'ఫిబ్రవరి', en: 'February' },
  { te: 'మార్చి', en: 'March' },
  { te: 'ఏప్రిల్', en: 'April' },
  { te: 'మే', en: 'May' },
  { te: 'జూన్', en: 'June' },
  { te: 'జూలై', en: 'July' },
  { te: 'ఆగస్టు', en: 'August' },
  { te: 'సెప్టెంబర్', en: 'September' },
  { te: 'అక్టోబర్', en: 'October' },
  { te: 'నవంబర్', en: 'November' },
  { te: 'డిసెంబర్', en: 'December' },
];

const WEEKDAY_NAMES = [
  'సోమవారం',
  'మంగళవారం',
  'బుధవారం',
  'గురువారం',
  'శుక్రవారం',
  'శనివారం',
  'ఆదివారం',
];
const WEEKDAY_SHORT = ['సోమ', 'మంగళ', 'బుధ', 'గురు', 'శుక్ర', 'శని', 'ఆది'];
const WEEKDAY_NAMES_EN = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const WEEKDAY_SHORT_EN = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

const money = (p: number) =>
  new Intl.NumberFormat('te-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
  }).format((p || 0) / 100);

const quantity = (n: number) =>
  new Intl.NumberFormat('te-IN', { maximumFractionDigits: 3 }).format(n || 0);

const compactMoney = (paise: number) => {
  const value = (paise || 0) / 100;
  if (value >= 100000) return `₹${(value / 100000).toFixed(value >= 1000000 ? 0 : 1)}L`;
  if (value >= 1000) return `₹${(value / 1000).toFixed(value >= 10000 ? 0 : 1)}k`;
  return `₹${Math.round(value)}`;
};

/** A smooth cubic path through the points, so the trend line does not zig-zag. */
const smoothPath = (points: { x: number; y: number }[]) => {
  if (!points.length) return '';
  if (points.length === 1) return `M ${points[0].x} ${points[0].y}`;
  let path = `M ${points[0].x} ${points[0].y}`;
  for (let index = 1; index < points.length; index += 1) {
    const previous = points[index - 1];
    const current = points[index];
    const midX = (previous.x + current.x) / 2;
    path += ` C ${midX} ${previous.y}, ${midX} ${current.y}, ${current.x} ${current.y}`;
  }
  return path;
};

function Trend({ data, en }: { data: SalesAnalytics['daily']; en: boolean }) {
  const [chartRef, width] = useChartWidth(960);
  const height = 300;
  const left = 62;
  const right = 18;
  const top = 26;
  const bottom = 42;
  const base = height - bottom;
  const max = Math.max(1, ...data.map((row) => row.salesPaise));
  const points = data.map((row, index) => ({
    ...row,
    x: left + (index * (width - left - right)) / Math.max(1, data.length - 1),
    y: top + (1 - row.salesPaise / max) * (base - top),
  }));
  const path = smoothPath(points);
  const area = points.length
    ? `${path} L ${points.at(-1)!.x} ${base} L ${points[0].x} ${base} Z`
    : '';
  const peak = points.reduce(
    (best, point) => (point.salesPaise > best.salesPaise ? point : best),
    points[0],
  );
  const labelEvery = Math.max(1, Math.ceil(points.length / Math.max(3, Math.floor(width / 120))));
  const labelIndexes = new Set<number>();
  for (let index = 0; index < points.length; index += labelEvery) labelIndexes.add(index);
  const lastIndex = points.length - 1;
  if (lastIndex > 0) {
    const previousShown = Math.max(...labelIndexes);
    if (lastIndex - previousShown >= Math.max(2, Math.floor(labelEvery / 2))) {
      labelIndexes.add(lastIndex);
    }
  }
  const gridFractions = [0, 0.25, 0.5, 0.75, 1];

  return (
    <div className="chart-card chart-card-wide">
      <div className="chart-head">
        <div>
          <h2>{en ? 'Daily trend' : 'రోజువారీ ధోరణి'}</h2>
          <p>{en ? 'Sales for each day of the month' : 'నెలలో ప్రతి రోజు అమ్మకాలు'}</p>
        </div>
        {peak && peak.salesPaise > 0 && (
          <span className="chart-badge">
            {en ? 'Peak' : 'అత్యధికం'} {compactMoney(peak.salesPaise)}
          </span>
        )}
      </div>
      <div className="chart-canvas" ref={chartRef}>
        <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={en ? 'Daily sales trend' : 'రోజువారీ అమ్మకాల ధోరణి'}>
          <defs>
            <linearGradient id="trend-fill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#7c6ff0" stopOpacity="0.35" />
              <stop offset="100%" stopColor="#7c6ff0" stopOpacity="0" />
            </linearGradient>
            <linearGradient id="trend-stroke" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stopColor="#8a7dfb" />
              <stop offset="100%" stopColor="#4c3fd1" />
            </linearGradient>
          </defs>
          {gridFractions.map((fraction) => {
            const y = top + fraction * (base - top);
            return (
              <g key={fraction}>
                <line x1={left} x2={width - right} y1={y} y2={y} className="chart-grid" />
                <text x={left - 10} y={y + 4} textAnchor="end" className="chart-tick">
                  {compactMoney(max * (1 - fraction))}
                </text>
              </g>
            );
          })}
          {area && <path d={area} fill="url(#trend-fill)" />}
          {path && <path d={path} className="chart-line-new" stroke="url(#trend-stroke)" />}
          {peak && peak.salesPaise > 0 && (
            <g>
              <circle cx={peak.x} cy={peak.y} r="7" className="chart-peak-ring" />
              <circle cx={peak.x} cy={peak.y} r="4" className="chart-peak-dot" />
              <title>{`${peak.date} · ${money(peak.salesPaise)} · ${peak.invoiceCount} ${en ? 'bills' : 'బిల్లులు'}`}</title>
            </g>
          )}
          {points.map((point, index) =>
            labelIndexes.has(index) ? (
              <text key={point.date} x={point.x} y={height - 14} textAnchor="middle" className="chart-tick">
                {new Date(`${point.date}T00:00:00`).toLocaleDateString(en ? 'en-IN' : 'te-IN', {
                  day: 'numeric',
                  month: 'short',
                })}
              </text>
            ) : null,
          )}
        </svg>
      </div>
    </div>
  );
}

function DayOfWeekChart({ data, en }: { data: SalesAnalytics; en: boolean }) {
  const [chartRef, width] = useChartWidth(440);
  const height = 268;
  const left = 10;
  const right = 10;
  const top = 30;
  const bottom = 44;
  const base = height - bottom;
  const rows = data.dayOfWeek;
  const max = Math.max(1, ...rows.map((row) => row.salesPaise));
  const slot = (width - left - right) / Math.max(1, rows.length);
  const barWidth = Math.min(46, slot * 0.6);
  const best = rows.reduce(
    (topRow, row) => (row.salesPaise > topRow.salesPaise ? row : topRow),
    rows[0],
  );

  return (
    <div className="chart-card">
      <div className="chart-head">
        <div>
          <h2>{en ? 'Day-of-week sales' : 'వారంలోని రోజుల అమ్మకాలు'}</h2>
          <p>{en ? 'Which weekdays bring the most sales' : 'ఏ రోజుల్లో ఎక్కువ అమ్మకాలు'}</p>
        </div>
        {best && best.salesPaise > 0 && (
          <span className="chart-badge">
            {en ? WEEKDAY_SHORT_EN[best.day] : WEEKDAY_SHORT[best.day]} · {compactMoney(best.salesPaise)}
          </span>
        )}
      </div>
      <div className="chart-canvas" ref={chartRef}>
        <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={en ? 'Sales by weekday' : 'వారంలోని రోజుల వారీగా అమ్మకాలు'}>
          <defs>
            <linearGradient id="dow-fill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#8a7dfb" />
              <stop offset="100%" stopColor="#5146c6" />
            </linearGradient>
            <linearGradient id="dow-best" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#f4c95d" />
              <stop offset="100%" stopColor="#e09b2d" />
            </linearGradient>
          </defs>
          {[0, 0.5, 1].map((fraction) => {
            const y = top + fraction * (base - top);
            return <line key={fraction} x1={left} x2={width - right} y1={y} y2={y} className="chart-grid" />;
          })}
          {rows.map((row, index) => {
            const x = left + index * slot + (slot - barWidth) / 2;
            const barHeight = Math.max(row.salesPaise ? 6 : 2, (row.salesPaise / max) * (base - top));
            const isBest = best && row.day === best.day && row.salesPaise > 0;
            return (
              <g key={row.day}>
                <rect
                  x={x}
                  y={base - barHeight}
                  width={barWidth}
                  height={barHeight}
                  rx={Math.min(9, barWidth / 2)}
                  fill={isBest ? 'url(#dow-best)' : 'url(#dow-fill)'}
                  className={row.salesPaise ? 'dow-bar' : 'dow-bar is-empty'}
                >
                  <title>{`${en ? WEEKDAY_NAMES_EN[row.day] : WEEKDAY_NAMES[row.day]} · ${money(row.salesPaise)} · ${row.invoiceCount} ${en ? 'bills' : 'బిల్లులు'}`}</title>
                </rect>
                {isBest && (
                  <text x={x + barWidth / 2} y={base - barHeight - 9} textAnchor="middle" className="dow-value">
                    {compactMoney(row.salesPaise)}
                  </text>
                )}
                <text x={x + barWidth / 2} y={height - 18} textAnchor="middle" className="chart-tick">
                  {en ? WEEKDAY_SHORT_EN[row.day] : WEEKDAY_SHORT[row.day]}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
}

function HourlyChart({ data, en }: { data: SalesAnalytics; en: boolean }) {
  const [chartRef, width] = useChartWidth(560);
  const height = 268;
  const pad = 8;
  const gap = 6;
  const columns = 8;
  const rows = 3;
  const cellWidth = (width - pad * 2 - gap * (columns - 1)) / columns;
  const cellHeight = 56;
  const rowGap = 18;
  const max = Math.max(1, ...data.hourly.map((row) => row.salesPaise));
  const total = data.hourly.reduce((sum, row) => sum + row.salesPaise, 0);
  const peak = data.hourly.reduce(
    (topRow, row) => (row.salesPaise > topRow.salesPaise ? row : topRow),
    data.hourly[0],
  );
  const hourLabel = (hour: number) => {
    if (hour === 0) return '12a';
    if (hour < 12) return `${hour}a`;
    if (hour === 12) return '12p';
    return `${hour - 12}p`;
  };

  return (
    <div className="chart-card">
      <div className="chart-head">
        <div>
          <h2>{en ? 'Hourly heatmap' : 'గంటల వారీ అమ్మకాలు'}</h2>
          <p>{en ? 'Darker blocks mean more sales that hour' : 'ముదురు రంగు అంటే ఆ గంటలో ఎక్కువ అమ్మకం'}</p>
        </div>
        {peak && peak.salesPaise > 0 && (
          <span className="chart-badge">
            {en ? 'Busiest' : 'బిజీ'} {hourLabel(peak.hour)}
          </span>
        )}
      </div>
      <div className="chart-canvas" ref={chartRef}>
        <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={en ? 'Sales heatmap by hour' : 'గంటల వారీగా అమ్మకాల హీట్‌మ్యాప్'}>
          {Array.from({ length: rows * columns }, (_, index) => {
            const row = Math.floor(index / columns);
            const column = index - row * columns;
            const hour = row * columns + column;
            const entry = data.hourly.find((item) => item.hour === hour);
            const sales = entry?.salesPaise || 0;
            const intensity = total ? sales / max : 0;
            const x = pad + column * (cellWidth + gap);
            const y = pad + row * (cellHeight + rowGap);
            return (
              <g key={hour}>
                <rect
                  x={x}
                  y={y}
                  width={cellWidth}
                  height={cellHeight}
                  rx="7"
                  fill="#5146c6"
                  fillOpacity={0.07 + intensity * 0.9}
                  stroke={intensity > 0.55 ? 'transparent' : 'var(--line)'}
                  strokeWidth="1"
                  className="heat-cell"
                >
                  <title>{`${hour}:00–${hour + 1}:00 · ${money(sales)} · ${entry?.invoiceCount || 0} ${en ? 'bills' : 'బిల్లులు'}`}</title>
                </rect>
                <text
                  x={x + cellWidth / 2}
                  y={y + cellHeight + 13}
                  textAnchor="middle"
                  className={intensity > 0.45 ? 'chart-tick heat-tick is-strong' : 'chart-tick heat-tick'}
                >
                  {hourLabel(hour)}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
      <div className="heat-legend">
        <span>{en ? 'Low' : 'తక్కువ'}</span>
        <i />
        <span>{en ? 'High' : 'ఎక్కువ'}</span>
        <b>{en ? 'Max' : 'గరిష్ఠ'} {compactMoney(max)}</b>
      </div>
    </div>
  );
}

function RankPanel({
  title,
  subtitle,
  rows,
  en,
  kind,
}: {
  title: string;
  subtitle: string;
  rows: { key: string; name: string; meta: string; valuePaise: number }[];
  en: boolean;
  kind: 'item' | 'customer';
}) {
  const max = Math.max(1, ...rows.map((row) => row.valuePaise));
  return (
    <div className={`chart-card rank-panel rank-${kind}`}>
      <div className="chart-head">
        <div>
          <h2>{title}</h2>
          <p>{subtitle}</p>
        </div>
      </div>
      {rows.length ? (
        <ul className="rank-list">
          {rows.map((row, index) => (
            <li key={row.key}>
              <span className={`rank-index ${index === 0 ? 'is-first' : ''}`}>{index + 1}</span>
              <div className="rank-body">
                <div className="rank-line">
                  <b>{row.name}</b>
                  <strong>{money(row.valuePaise)}</strong>
                </div>
                <div className="rank-line">
                  <small>{row.meta}</small>
                  <div className="rank-bar">
                    <i style={{ width: `${Math.max(4, (row.valuePaise / max) * 100)}%` }} />
                  </div>
                </div>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="rank-empty">{en ? 'No sales recorded this month yet.' : 'ఈ నెల ఇంకా అమ్మకాలు లేవు.'}</p>
      )}
    </div>
  );
}

export default function Analytics({
  data,
  en,
  month,
  onMonth,
  onOpenInventory,
}: {
  data: SalesAnalytics | null;
  en: boolean;
  month: string;
  onMonth: (month: string) => void;
  onOpenInventory: () => void;
}) {
  const t = (te: string, english: string) => (en ? english : te);

  const averageBill = data?.invoiceCount
    ? Math.round(data.salesPaise / data.invoiceCount)
    : 0;
  const growth =
    data && data.previousSalesPaise > 0
      ? ((data.salesPaise - data.previousSalesPaise) / data.previousSalesPaise) * 100
      : null;
  const cashShare = data?.salesPaise ? (data.cashPaise / data.salesPaise) * 100 : 0;
  const udharShare = data?.salesPaise ? (data.udharPaise / data.salesPaise) * 100 : 0;
  const taxShare = data?.salesPaise ? ((data.taxPaise || 0) / data.salesPaise) * 100 : 0;
  const productRows = (data?.products || []).slice(0, 6).map((row) => ({
    key: row.itemId,
    name: row.nameTe,
    meta: `${quantity(row.quantity)} ${UNIT_LABELS[row.unit]?.[en ? 'en' : 'te'] || row.unit}`,
    valuePaise: row.salesPaise,
  }));
  const customerRows = (data?.customers || []).filter((row) => row.customerId).slice(0, 5).map((row) => ({
    key: row.customerId || row.customerName,
    name: row.customerName,
    meta: `${row.invoiceCount} ${t('బిల్లులు', 'bills')}`,
    valuePaise: row.salesPaise,
  }));

  return (
    <>
      <div className="page-title">
        <p className="eyebrow">{t('దుకాణం అంతర్దృష్టులు', 'Store insights')}</p>
        <h1>{t('అమ్మకాల విశ్లేషణ', 'Sales insights')}</h1>
        <p>
          {t(
            'గత నెలతో పోలిక, బిల్లు విలువ, వస్తువులు మరియు కస్టమర్ల అమ్మకాలు',
            'Month comparison, bill value, product and customer sales',
          )}
        </p>
      </div>

      <section className="card analytics-page">
        <div className="analytics-toolbar">
          <div className="report-month analytics-month">
            <label>
              <span>{t('నెల', 'Month')}</span>
              <select
                aria-label={t('నెల', 'Month')}
                value={month.slice(5, 7)}
                onChange={(e) => onMonth(`${month.slice(0, 4)}-${e.target.value}`)}
              >
                {MONTHS.map((item, index) => (
                  <option key={item.te} value={String(index + 1).padStart(2, '0')}>
                    {en ? item.en : item.te}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>{t('సంవత్సరం', 'Year')}</span>
              <select
                aria-label={t('సంవత్సరం', 'Year')}
                value={month.slice(0, 4)}
                onChange={(e) => onMonth(`${e.target.value}-${month.slice(5, 7)}`)}
              >
                {Array.from({ length: 12 }, (_, index) => {
                  const year = new Date().getFullYear() - 10 + index;
                  return <option key={year} value={String(year)}>{year}</option>;
                })}
              </select>
            </label>
          </div>
          <button className="secondary" onClick={onOpenInventory}>
            {t('ఇన్వెంటరీ తెరవండి →', 'Open inventory →')}
          </button>
        </div>

        {data && (
          <>
            <div className="section-head analytics-subhead">
              <p className="muted analytics-source">
                {data.storeLabel} · {data.invoiceCount}{' '}
                {t('చెల్లుతున్న బిల్లులు · రద్దు బిల్లులు మినహా', 'active bills · void bills excluded')}
              </p>
              <span className={growth !== null && growth < 0 ? 'comparison-badge down' : 'comparison-badge'}>
                {growth === null
                  ? t('గత నెలలో అమ్మకాలు లేవు', 'No sales last month')
                  : `${growth >= 0 ? '+' : ''}${growth.toFixed(1)}% ${t('గత నెల కంటే', 'vs last month')}`}
              </span>
            </div>

            <div className="report-grid analytics-stats">
              <div className="report-stat">
                <small>{t('మొత్తం అమ్మకాలు', 'Total sales')}</small>
                <b>{money(data.salesPaise)}</b>
                <small>{t('గత నెల', 'Last month')} {money(data.previousSalesPaise)}</small>
              </div>
              <div className="report-stat">
                <small>{t('బిల్లులు', 'Bills')}</small>
                <b>{data.invoiceCount}</b>
                <small>{t('గత నెల', 'Last month')} {data.previousInvoiceCount}</small>
              </div>
              <div className="report-stat">
                <small>{t('సగటు బిల్లు', 'Average bill')}</small>
                <b>{money(averageBill)}</b>
              </div>
              <div className="report-stat">
                <small>{t('నగదు', 'Cash')}</small>
                <b>{money(data.cashPaise)}</b>
                <small>{cashShare.toFixed(1)}% {t('అమ్మకాల్లో', 'of sales')}</small>
              </div>
              <div className="report-stat">
                <small>{t('బాకీ', 'Udhar')}</small>
                <b>{money(data.udharPaise)}</b>
                <small>{udharShare.toFixed(1)}% {t('అమ్మకాల్లో', 'of sales')}</small>
              </div>
              <div className="report-stat">
                <small>{t('పన్ను', 'Tax collected')}</small>
                <b>{money(data.taxPaise || 0)}</b>
                <small>{taxShare.toFixed(1)}% {t('అమ్మకాల్లో', 'of sales')}</small>
              </div>
              <div className="report-stat">
                <small>{t('వాక్-ఇన్ అమ్మకాలు', 'Walk-in sales')}</small>
                <b>{money(data.walkInSalesPaise || 0)}</b>
                <small>{data.walkInInvoiceCount || 0} {t('బిల్లులు', 'bills')}</small>
              </div>
              <div className="report-stat">
                <small>{t('రద్దు రేటు', 'Void rate')}</small>
                <b>{data.voidRate ?? 0}%</b>
              </div>
            </div>

            <div className="charts-section">
              <Trend data={data.daily} en={en} />
              <div className="chart-row">
                <DayOfWeekChart data={data} en={en} />
                <HourlyChart data={data} en={en} />
              </div>
              <div className="chart-row">
                <RankPanel
                  title={t('ఎక్కువ అమ్ముడైన వస్తువులు', 'Top selling items')}
                  subtitle={t('ఈ నెల అమ్మకాల ఆధారంగా', 'By sales value this month')}
                  rows={productRows}
                  en={en}
                  kind="item"
                />
                <RankPanel
                  title={t('ఎక్కువ కొన్న కస్టమర్లు', 'Top customers')}
                  subtitle={t('ఈ నెల వాక్-ఇన్ కాకుండా', 'Regular customers this month')}
                  rows={customerRows}
                  en={en}
                  kind="customer"
                />
              </div>
            </div>
          </>
        )}
      </section>
    </>
  );
}

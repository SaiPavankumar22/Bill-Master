import { UNIT_LABELS, type SalesAnalytics } from '../shared/types';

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

const money = (p: number) =>
  new Intl.NumberFormat('te-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
  }).format((p || 0) / 100);

const quantity = (n: number) =>
  new Intl.NumberFormat('te-IN', { maximumFractionDigits: 3 }).format(n || 0);

function Trend({ data, en }: { data: SalesAnalytics['daily']; en: boolean }) {
  const width = 720,
    height = 260,
    left = 28,
    right = 20,
    top = 24,
    bottom = 32,
    base = height - bottom;
  const max = Math.max(1, ...data.map((row) => row.salesPaise));
  const points = data.map((row, index) => ({
    ...row,
    x: left + ((index * (width - left - right)) / Math.max(1, data.length - 1)),
    y: top + ((1 - (row.salesPaise / max)) * (base - top)),
  }));
  const labelPoints = points.map((point) => ({
    ...point,
    title: `${point.date} · ${money(point.salesPaise)} · ${point.invoiceCount} ${en ? 'bills' : 'బిల్లులు'}`,
  }));
  const line = points.map((p) => `${p.x},${p.y}`).join(' L ');
  const area = points.length
    ? `M ${points[0].x} ${base} L ${line} L ${points.at(-1)!.x} ${base} Z`
    : '';
  return (
    <div className="trend-chart">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={
          en
            ? 'Daily sales and bill count trend'
            : 'రోజో అమ్మకాలు మరియు బillot ధోరణి'
        }
      >
        {[0, 0.5, 1].map((fraction) => {
          const y = top + fraction * (base - top);
          return (
            <line
              key={fraction}
              x1={left}
              x2={width - right}
              y1={y}
              y2={y}
              className="chart-grid"
            />
          );
        })}
        <line
          x1={left}
          x2={width - right}
          y1={base}
          y2={base}
          className="chart-axis"
        />
        {area && <path d={area} className="chart-area" />}
        <polyline points={line} className="chart-line" />
        {labelPoints.map((point) => (
          <circle
            key={point.date}
            cx={point.x}
            cy={point.y}
            r={point.salesPaise ? 4 : 2}
            className="chart-point"
          >
            <title>{point.title}</title>
          </circle>
        ))}
      </svg>
      <div className="trend-labels">
        {points.map((point, index) => {
          const d = new Date(`${point.date}T00:00:00`);
          return (
            <span key={index}>
              {d.toLocaleDateString(en ? 'en-IN' : 'te-IN', {
                day: 'numeric',
                month: 'short',
              })}
            </span>
          );
        })}
      </div>
    </div>
  );
}

function DayOfWeekChart({ data, en }: { data: SalesAnalytics; en: boolean }) {
  const width = 400,
    height = 200,
    margin = 40,
    innerWidth = width - margin * 2,
    innerHeight = height - margin * 2;
  const max = Math.max(1, ...data.dayOfWeek.map((d) => d.salesPaise));
  const xScale = (d: number) => margin + (d / 6) * innerWidth;
  const yScale = (sales: number) => margin + (1 - sales / max) * innerHeight;
  const colors = [
    '#4A90E2',
    '#50E3C2',
    '#F5A623',
    '#D0021B',
    '#7030A0',
    '#F0AD4E',
    '#27AE60',
  ];

  return (
    <div className="card">
      <div className="section-head">
        <h2>{en ? 'Day-of-week sales' : 'రోజోádyాల అమ్మక ధోరణి'}</h2>
      </div>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={
          en
            ? 'Day-of-week sales distribution'
            : 'రోజోádyాల అమ్మక విభజనం'
        }
      >
        <g stroke="#666" strokeWidth="2">
          {data.dayOfWeek.map((d, i) => (
            <line
              key={i}
              x1={xScale(i)}
              y1={yScale(d.salesPaise)}
              x2={xScale(i)}
              y2={margin}
              stroke={colors[i]}
            />
          ))}
          <line
            x1={margin}
            y1={yScale(0)}
            x2={margin + innerWidth}
            y2={yScale(0)}
            stroke="#666"
            strokeWidth="1"
          />
          {data.dayOfWeek.map((d, i) => (
            <text
              key={i}
              x={xScale(i)}
              y={innerHeight + margin + 15}
              textAnchor="middle"
              fontSize={12}
              fill="#666"
            >
              {en ? WEEKDAY_NAMES_EN[i] : WEEKDAY_NAMES[i]}
            </text>
          ))}
        </g>
      </svg>
      <div className="muted" style={{ paddingTop: 8 }}>
        <span>
          {en ? '₹ ' : '₹ '}
          {Math.round(max / 100)}
        </span>{' '}{en ? 'max' : 'max'}
      </div>
    </div>
  );
}

function HourlyChart({ data, en }: { data: SalesAnalytics; en: boolean }) {
  const width = 600,
    height = 260,
    margin = 40,
    innerWidth = width - margin * 2,
    innerHeight = height - margin * 2;
  const max = Math.max(1, ...data.hourly.map((h) => h.salesPaise));
  const xScale = (h: number) => margin + ((h / 23) * innerWidth);
  const yScale = (sales: number) => margin + (1 - sales / max) * innerHeight;
  const colors = Array.from({ length: 24 }, (_, i) =>
    `hsl(${(360 / 24) * i},70%,60%)`,
  );

  return (
    <div className="card">
      <div className="section-head">
        <h2>{en ? 'Hourly sales heatmap' : 'రాయినదినం గంటలు వరకీ తెలా అమ్మక విభజనం'}</h2>
      </div>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={
          en
            ? 'Hourly sales distribution throughout the day'
            : 'రాయినదినం గంటలు వరకీ తెలా అమ్మక విభజనం'
        }
      >
        <g stroke="#666" strokeWidth="2">
          {data.hourly.map((h, i) => (
            <line
              key={i}
              x1={xScale(i)}
              y1={yScale(h.salesPaise)}
              x2={xScale(i)}
              y2={margin}
              stroke={colors[i]}
            />
          ))}
          <line
            x1={margin}
            y1={yScale(0)}
            x2={margin + innerWidth}
            y2={yScale(0)}
            stroke="#666"
            strokeWidth="1"
          />
          {data.hourly.map((h, i) => (
            <text
              key={i}
              x={xScale(i)}
              y={innerHeight + margin + 15}
              textAnchor="middle"
              fontSize={12}
              fill="#666"
            >
              {en ? String(i) : String(i)}
            </text>
          ))}
        </g>
      </svg>
      <div className="muted" style={{ paddingTop: 8 }}>
        <span>
          {en ? '₹ ' : '₹ '}
          {Math.round(max / 100)}
        </span>{' '}{en ? 'max' : 'max'}
      </div>
    </div>
  );
}

const WEEKDAY_NAMES = [
  'సోమవారం',
  'మంగళవారం',
  'బుధవారం',
  'గురువారం',
  'శుక్రవారం',
  'శనివారం',
  'ఆదివారం',
];
const WEEKDAY_NAMES_EN = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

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

  const maxProduct =
    Math.max(1, ...(data?.products.map((row) => row.salesPaise) || []));
  const averageBill =
    data?.invoiceCount
      ? Math.round(data.salesPaise / data.invoiceCount)
      : 0;
  const bestDay = data?.daily.reduce(
    (best, row) => (row.salesPaise > best.salesPaise ? row : best),
    data.daily[0],
  );
  const growth =
    data && data.previousSalesPaise > 0
      ? (data.salesPaise - data.previousSalesPaise) / data.previousSalesPaise * 100
      : null;
  const cashShare = data?.salesPaise
    ? (data.cashPaise / data.salesPaise) * 100
    : 0;
  const udharShare = data?.salesPaise
    ? (data.udharPaise / data.salesPaise) * 100
    : 0;
  const taxShare = data?.salesPaise
    ? (data.taxPaise || 0) / data.salesPaise * 100
    : 0;
  const customers = data?.customers || [];
  const maxCustomer = Math.max(1, ...customers.map((row) => row.salesPaise));

  return (
    <>
      <div className="page-title">
        <p className="eyebrow">{t('మొదుకatalog','Store insights')}</p>
        <h1>{t('అమ్మకాల విశ్లేషణ','Sales insights')}</h1>
        <p>
          {t(
            'గత నెలతో.committeen, బిల్లు విలువ, వస్తువులు మరియు కస్టమర్ల అమ్మకాలు',
            'Month comparison, bill value, product and customer sales',
          )}
        </p>
      </div>

      <section className="card">
        <div className="analytics-toolbar">
          <div className="report-month analytics-month">
            <label>
              <span>{t('నెల','Month')}</span>
              <select
                aria-label={t('నెల','Month')}
                value={month.slice(5, 7)}
                onChange={(e) =>
                  onMonth(`${month.slice(0, 4)}-${e.target.value}`)
                }
              >
                {MONTHS.map((item) => (
                  <option key={item.te} value={String(item.te)}>{en ? item.en : item.te}</option>
                ))}
              </select>
            </label>
            <label>
              <span>{t('సంవత్సరం','Year')}</span>
              <select
                aria-label={t('సంవత్సరం','Year')}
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
              {data.storeLabel} ·{' '}
              {data.invoiceCount} {t('చెల్లుతున్న బిల్లు·రద్దు బillent మినహా', 'active bills · void bills excluded')}
            </p>
            <span
              className={
                growth !== null && growth < 0 ? 'comparison-badge down' : ''
              }>
              {growth === null
                ? t('గత నెలలో అమ్మకాలు లేవు', 'No sales last month')
                : `${growth >= 0 ? '+' : ''}${growth.toFixed(1)}% ${t('గత నెల కంటే', 'vs last month')}`}
            </span>
          </div>

          <div className="report-grid">
            <div className="report-stat">
              <small>{t('మొత్తం అమ్మకాలు', 'Total sales')}</small>
              <b>{money(data?.salesPaise || 0)}</b>
              <small>{t('గత నెల', 'Last month')}{' '}{money(data?.previousSalesPaise || 0)}</small>
            </div>
            <div className="report-stat">
              <small>{t('బિલ్లు', 'Bills')}</small>
              <b>{data?.invoiceCount || 0}</b>
              <small>{t('గత నెల', 'Last month')}{' '}{data?.previousInvoiceCount || 0}</small>
            </div>
            <div className="report-stat">
              <small>{t('సగటు బిల్', 'Average bill')}</small>
              <b>{money(averageBill)}</b>
            </div>
            <div className="report-stat">
              <small>{t('నగదు', 'Cash')}</small>
              <b>{money(data?.cashPaise || 0)}</b>
              <small>{cashShare.toFixed(1)}% {t('అమ్మకాల్లో', 'of sales')}</small>
            </div>
            <div className="report-stat">
              <small>{t('బాకీ', 'Udhar')}</small>
              <b>{money(data?.udharPaise || 0)}</b>
              <small>{udharShare.toFixed(1)}% {t('అమ్మకాల్లో', 'of sales')}</small>
            </div>
            <div className="report-stat">
              <small>{t('పన్ను', 'Tax collected')}</small>
              <b>{money(data?.taxPaise || 0)}</b>
              <small>{taxShare.toFixed(1)}% {t('అమ్మకాల్లో', 'of sales')}</small>
            </div>
            <div className="report-stat">
              <small>{t('వాక్-ఇన్ అమ్మకాలు', 'Walk-in sales')}</small>
              <b>{money(data?.walkInSalesPaise || 0)}</b>
              <small>{data?.walkInInvoiceCount || 0} {t('బillot', 'bills')}</small>
            </div>
            <div className="report-stat">
              <small>{t('రద్దు రేటు', 'Void rate')}</small>
              <b>{data?.voidRate ?? 0}%</b>
            </div>
          </div>

          <div className="charts-section">
            <div className="chart-column">
              <DayOfWeekChart data={data} en={en} />
              <HourlyChart data={data} en={en} />
            </div>
            <div className="chart-column">
              <Trend data={data.daily} en={en} />
            </div>
          </div>
          </>
        )}
      </section>
    </>
  );
}
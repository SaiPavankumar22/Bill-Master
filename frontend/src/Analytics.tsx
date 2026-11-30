import { UNIT_LABELS, type SalesAnalytics } from '../shared/types';
import { reorderGuidance } from './inventory';

const MONTHS=[{te:'జనవరి',en:'January'},{te:'ఫిబ్రవరి',en:'February'},{te:'మార్చి',en:'March'},{te:'ఏప్రిల్',en:'April'},{te:'మే',en:'May'},{te:'జూన్',en:'June'},{te:'జూలై',en:'July'},{te:'ఆగస్టు',en:'August'},{te:'సెప్టెంబర్',en:'September'},{te:'అక్టోబర్',en:'October'},{te:'నవంబర్',en:'November'},{te:'డిసెంబర్',en:'December'}];
const money=(p:number)=>new Intl.NumberFormat('te-IN',{style:'currency',currency:'INR',maximumFractionDigits:2}).format((p||0)/100);
const quantity=(n:number)=>new Intl.NumberFormat('te-IN',{maximumFractionDigits:3}).format(n||0);

function Trend({data,en}:{data:SalesAnalytics['daily'];en:boolean}){
 const width=720,height=260,left=28,right=20,top=24,bottom=32,base=height-bottom;
 const max=Math.max(1,...data.map(row=>row.salesPaise));
 const points=data.map((row,index)=>({...row,x:left+index*(width-left-right)/Math.max(1,data.length-1),y:top+(1-row.salesPaise/max)*(base-top)}));
 const line=points.map(point=>`${point.x},${point.y}`).join(' ');
 const area=points.length?`M ${points[0].x} ${base} L ${points.map(point=>`${point.x} ${point.y}`).join(' L ')} L ${points.at(-1)!.x} ${base} Z`:'';
 const labels=[0,Math.floor((points.length-1)/2),points.length-1];
 return <div className="trend-chart"><svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={en?'Daily sales and bill count trend':'రోజువారీ అమ్మకాలు మరియు బిల్లుల ధోరణి'}>
  {[0,.5,1].map(fraction=>{const y=top+fraction*(base-top);return <line key={fraction} x1={left} x2={width-right} y1={y} y2={y} className="chart-grid"/>})}
  <line x1={left} x2={width-right} y1={base} y2={base} className="chart-axis"/>
  {area&&<path d={area} className="chart-area"/>}
  <polyline points={line} className="chart-line"/>
  {points.map(point=><circle key={point.date} cx={point.x} cy={point.y} r={point.salesPaise?4:2} className="chart-point"><title>{point.date} · {money(point.salesPaise)} · {point.invoiceCount} {en?'bills':'బిల్లులు'}</title></circle>)}
 </svg><div className="trend-labels">{labels.map(index=>{const point=points[index];return point?<span key={point.date}>{new Date(`${point.date}T00:00:00`).toLocaleDateString(en?'en-IN':'te-IN',{day:'numeric',month:'short'})}</span>:null})}</div></div>;
}

export default function Analytics({data,en,month,onMonth}:{data:SalesAnalytics|null;en:boolean;month:string;onMonth:(month:string)=>void}){
 const t=(te:string,english:string)=>en?english:te;
 const maxProduct=Math.max(1,...(data?.products.map(row=>row.salesPaise)||[]));
 const averageBill=data?.invoiceCount?Math.round(data.salesPaise/data.invoiceCount):0;
 const bestDay=data?.daily.reduce((best,row)=>row.salesPaise>best.salesPaise?row:best,data.daily[0]);
 const growth=data&&data.previousSalesPaise>0?(data.salesPaise-data.previousSalesPaise)/data.previousSalesPaise*100:null;
 const cashShare=data?.salesPaise?data.cashPaise/data.salesPaise*100:0;
 const udharShare=data?.salesPaise?data.udharPaise/data.salesPaise*100:0;
 return <>
  <div className="page-title"><p className="eyebrow">{t('దుకాణం ధోరణులు','Store insights')}</p><h1>{t('అమ్మకాలు & ఇన్వెంటరీ','Sales & inventory')}</h1><p>{t('గత నెలతో పోలిక, బిల్లు విలువ, వస్తువుల అమ్మకాలు మరియు స్టాక్','Month comparison, bill value, product sales and stock')}</p></div>
  <section className="card"><div className="report-month analytics-month"><label><span>{t('నెల','Month')}</span><select aria-label={t('నెల','Month')} value={month.slice(5,7)} onChange={e=>onMonth(`${month.slice(0,4)}-${e.target.value}`)}>{MONTHS.map((item,index)=><option key={item.te} value={String(index+1).padStart(2,'0')}>{en?item.en:item.te}</option>)}</select></label><label><span>{t('సంవత్సరం','Year')}</span><select aria-label={t('సంవత్సరం','Year')} value={month.slice(0,4)} onChange={e=>onMonth(`${e.target.value}-${month.slice(5,7)}`)}>{Array.from({length:12},(_,index)=>new Date().getFullYear()-10+index).map(year=><option key={year} value={year}>{year}</option>)}</select></label></div>
  {data&&<><div className="section-head analytics-subhead"><p className="muted analytics-source">{data.storeLabel} · {data.invoiceCount} {t('చెల్లుతున్న బిల్లులు · రద్దు బిల్లులు మినహా','active bills · void bills excluded')}</p><span className={`comparison-badge ${growth!==null&&growth<0?'down':''}`}>{growth===null?t('గత నెలలో అమ్మకాలు లేవు','No sales last month'):`${growth>=0?'+':''}${growth.toFixed(1)}% ${t('గత నెల కంటే','vs last month')}`}</span></div><div className="report-grid"><div className="report-stat"><small>{t('మొత్తం అమ్మకాలు','Total sales')}</small><b>{money(data.salesPaise)}</b><small>{t('గత నెల','Last month')} {money(data.previousSalesPaise)}</small></div><div className="report-stat"><small>{t('బిల్లులు','Bills')}</small><b>{data.invoiceCount}</b><small>{t('గత నెల','Last month')} {data.previousInvoiceCount}</small></div><div className="report-stat"><small>{t('సగటు బిల్లు','Average bill')}</small><b>{money(averageBill)}</b></div><div className="report-stat"><small>{t('నగదు','Cash')}</small><b>{money(data.cashPaise)}</b><small>{cashShare.toFixed(1)}% {t('అమ్మకాల్లో','of sales')}</small></div><div className="report-stat"><small>{t('బాకీ','Udhar')}</small><b>{money(data.udharPaise)}</b><small>{udharShare.toFixed(1)}% {t('అమ్మకాల్లో','of sales')}</small></div><div className="report-stat"><small>{t('వాక్-ఇన్ అమ్మకాలు','Walk-in sales')}</small><b>{money(data.walkInSalesPaise)}</b><small>{data.walkInInvoiceCount} {t('బిల్లులు','bills')}</small></div></div></>}</section>
  {data&&<>
  <section className="card"><div className="section-head"><h2>{t('రోజువారీ అమ్మకాల ధోరణి','Daily sales trend')}</h2><strong>{money(data.salesPaise)}</strong></div><Trend data={data.daily} en={en}/>{bestDay&&bestDay.salesPaise>0&&<p className="best-day">{t('అత్యధిక అమ్మకాల రోజు','Best sales day')}: <b>{new Date(`${bestDay.date}T00:00:00`).toLocaleDateString(en?'en-IN':'te-IN',{day:'numeric',month:'short'})}</b> · {money(bestDay.salesPaise)} · {bestDay.invoiceCount} {t('బిల్లులు','bills')}</p>}</section>
  <section className="card"><div className="section-head"><h2>{t('ఇన్వెంటరీ స్థితి','Inventory position')}</h2><span>{data.trackedItemCount} {t('ట్రాక్ చేస్తున్నవి','tracked')}</span></div><div className="report-grid inventory-insights"><div className="report-stat"><small>{t('స్టాక్ విలువ','Stock value')}</small><b>{money(data.inventoryValuePaise)}</b><small>{t('ప్రస్తుత అమ్మకం ధరలతో','At current sale prices')}</small></div><div className={`report-stat ${data.outOfStockCount?'stock-out':''}`}><small>{t('స్టాక్ అయిపోయినవి','Out of stock')}</small><b>{data.outOfStockCount}</b></div><div className={`report-stat ${data.lowStockCount?'stock-out':''}`}><small>{t('తక్కువ స్టాక్','Low stock')}</small><b>{data.lowStockCount}</b></div></div><div className="reorder-list">{data.lowStockItems.map(item=><div className="reorder-row" key={item.itemId}><div><b>{item.nameTe}</b><small>{reorderGuidance(item,en)}</small></div><strong>{quantity(item.currentStockQty)} {en?item.unit:UNIT_LABELS[item.unit]?.te||item.unit}</strong></div>)}{!data.lowStockItems.length&&<p className="muted">{t('ప్రస్తుతం తక్కువ స్టాక్ లేదు.','No low-stock items right now.')}</p>}</div></section>
  <section className="card"><div className="section-head"><h2>{t('వస్తువుల అమ్మకాలు','Product sales')}</h2><span>{data.products.length}</span></div>{data.products.length?<div className="product-analytics">{data.products.map(row=><div className="product-analytics-row" key={row.itemId}><div><b>{row.nameTe}</b><small>{quantity(row.quantity)} {en?row.unit:UNIT_LABELS[row.unit]?.[en?'en':'te']||row.unit} {t('అమ్మినవి','sold')} · {row.stockTracked?`${t('స్టాక్','Stock')} ${quantity(row.currentStockQty||0)}`:t('స్టాక్ ట్రాకింగ్ లేదు','Stock untracked')}</small></div><strong>{money(row.salesPaise)}<small className="product-share">{data.salesPaise?(row.salesPaise/data.salesPaise*100).toFixed(1):'0.0'}%</small></strong><div className="product-bar"><i style={{width:`${row.salesPaise/maxProduct*100}%`}}/></div></div>)}</div>:<p className="muted">{t('ఈ నెలలో అమ్మకాలు లేవు.','No sales this month.')}</p>}</section></>}
 </>;
}

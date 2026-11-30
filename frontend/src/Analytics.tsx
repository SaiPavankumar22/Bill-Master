import type { SalesAnalytics } from '../shared/types';

const MONTHS=[{te:'జనవరి',en:'January'},{te:'ఫిబ్రవరి',en:'February'},{te:'మార్చి',en:'March'},{te:'ఏప్రిల్',en:'April'},{te:'మే',en:'May'},{te:'జూన్',en:'June'},{te:'జూలై',en:'July'},{te:'ఆగస్టు',en:'August'},{te:'సెప్టెంబర్',en:'September'},{te:'అక్టోబర్',en:'October'},{te:'నవంబర్',en:'November'},{te:'డిసెంబర్',en:'December'}];
const units:Record<string,string>={kg:'కిలో',g:'గ్రా',litre:'లీటర్',ml:'మి.లీ',pc:'పీస్',packet:'ప్యాకెట్',dozen:'డజను',bag:'బస్తా'};
const money=(p:number)=>new Intl.NumberFormat('te-IN',{style:'currency',currency:'INR',maximumFractionDigits:2}).format((p||0)/100);
const quantity=(n:number)=>new Intl.NumberFormat('te-IN',{maximumFractionDigits:2}).format(n);

function Trend({data,en}:{data:SalesAnalytics['daily'];en:boolean}){
 const width=720,height=230,left=28,right=20,top=24,bottom=28,base=height-bottom;
 const max=Math.max(1,...data.map(row=>row.salesPaise));
 const points=data.map((row,index)=>({...row,x:left+index*(width-left-right)/Math.max(1,data.length-1),y:top+(1-row.salesPaise/max)*(base-top)}));
 const line=points.map(point=>`${point.x},${point.y}`).join(' ');
 const area=points.length?`M ${points[0].x} ${base} L ${points.map(point=>`${point.x} ${point.y}`).join(' L ')} L ${points.at(-1)!.x} ${base} Z`:'';
 const labels=[0,Math.floor((points.length-1)/2),points.length-1];
 return <div className="trend-chart"><svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={en?'Daily sales trend':'రోజువారీ అమ్మకాల ధోరణి'}>
  <line x1={left} x2={width-right} y1={base} y2={base} className="chart-axis"/>
  {area&&<path d={area} className="chart-area"/>}
  <polyline points={line} className="chart-line"/>
  {points.map(point=><circle key={point.date} cx={point.x} cy={point.y} r={point.salesPaise?4:2} className="chart-point"><title>{point.date} · {money(point.salesPaise)} · {point.invoiceCount}</title></circle>)}
 </svg><div className="trend-labels">{labels.map(index=>{const point=points[index];return point?<span key={point.date}>{new Date(`${point.date}T00:00:00`).toLocaleDateString(en?'en-IN':'te-IN',{day:'numeric',month:'short'})}</span>:null})}</div></div>;
}

export default function Analytics({data,en,month,onMonth}:{data:SalesAnalytics|null;en:boolean;month:string;onMonth:(month:string)=>void}){
 const t=(te:string,english:string)=>en?english:te;
 const maxProduct=Math.max(1,...(data?.products.map(row=>row.salesPaise)||[]));
 return <>
  <div className="page-title"><p className="eyebrow">{t('దుకాణం ధోరణులు','Store insights')}</p><h1>{t('అమ్మకాల విశ్లేషణ','Sales analytics')}</h1><p>{t('వస్తువులు, వాక్-ఇన్ అమ్మకాలు మరియు రోజువారీ ధోరణులు','Products, walk-in sales and daily trends')}</p></div>
  <section className="card"><div className="report-month analytics-month"><label><span>{t('నెల','Month')}</span><select aria-label={t('నెల','Month')} value={month.slice(5,7)} onChange={e=>onMonth(`${month.slice(0,4)}-${e.target.value}`)}>{MONTHS.map((item,index)=><option key={item.te} value={String(index+1).padStart(2,'0')}>{en?item.en:item.te}</option>)}</select></label><label><span>{t('సంవత్సరం','Year')}</span><select aria-label={t('సంవత్సరం','Year')} value={month.slice(0,4)} onChange={e=>onMonth(`${e.target.value}-${month.slice(5,7)}`)}>{Array.from({length:12},(_,index)=>new Date().getFullYear()-10+index).map(year=><option key={year} value={year}>{year}</option>)}</select></label></div>
  {data&&<><p className="muted analytics-source">{data.storeLabel} · {data.invoiceCount} {t('చెల్లుతున్న బిల్లులు · రద్దు బిల్లులు మినహా','active bills · void bills excluded')}</p><div className="report-grid"><div className="report-stat"><small>{t('మొత్తం అమ్మకాలు','Total sales')}</small><b>{money(data.salesPaise)}</b></div><div className="report-stat"><small>{t('బిల్లులు','Bills')}</small><b>{data.invoiceCount}</b></div><div className="report-stat"><small>{t('నగదు','Cash')}</small><b>{money(data.cashPaise)}</b></div><div className="report-stat"><small>{t('బాకీ','Udhar')}</small><b>{money(data.udharPaise)}</b></div><div className="report-stat"><small>{t('వాక్-ఇన్ అమ్మకాలు','Walk-in sales')}</small><b>{money(data.walkInSalesPaise)}</b></div><div className="report-stat"><small>{t('వాక్-ఇన్ బిల్లులు','Walk-in bills')}</small><b>{data.walkInInvoiceCount}</b></div></div></>}</section>
  {data&&<><section className="card"><div className="section-head"><h2>{t('రోజువారీ అమ్మకాల ధోరణి','Daily sales trend')}</h2><strong>{money(data.salesPaise)}</strong></div><Trend data={data.daily} en={en}/></section>
  <section className="card"><div className="section-head"><h2>{t('వస్తువుల అమ్మకాలు','Product sales')}</h2><span>{data.products.length}</span></div>{data.products.length?<div className="product-analytics">{data.products.map(row=><div className="product-analytics-row" key={row.itemId}><div><b>{row.nameTe}</b><small>{quantity(row.quantity)} {en?row.unit:units[row.unit]||row.unit}</small></div><strong>{money(row.salesPaise)}</strong><div className="product-bar"><i style={{width:`${row.salesPaise/maxProduct*100}%`}}/></div></div>)}</div>:<p className="muted">{t('ఈ నెలలో అమ్మకాలు లేవు.','No sales this month.')}</p>}</section></>}
 </>;
}

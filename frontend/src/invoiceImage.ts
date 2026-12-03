import type { Item, Invoice, LedgerEntry, Shop } from '../shared/types';
import { billDate } from './billDate';

const WIDTH = 1080;
const MARGIN = 72;
const CONTENT_WIDTH = WIDTH - MARGIN * 2;

const quantityLabel = (unit: string, quantity: number) => {
  const labels: Record<string, string> = {
    kg: 'kg', g: 'g', litre: 'L', ml: 'ml', pc: 'pc', packet: 'packet', dozen: 'dozen', bag: 'bag',
  };
  return `${Number(quantity.toFixed(3))} ${labels[unit] || unit}`;
};

const rupees = (paise: number) => `₹${new Intl.NumberFormat('en-IN', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
}).format((paise || 0) / 100)}`;



const timeLabel = (iso: string) => new Date(iso).toLocaleTimeString('en-IN', {
  hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Kolkata',
});

const rounded = (ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) => {
  const radius = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + radius, y);
  ctx.arcTo(x + w, y, x + w, y + h, radius);
  ctx.arcTo(x + w, y + h, x, y + h, radius);
  ctx.arcTo(x, y + h, x, y, radius);
  ctx.arcTo(x, y, x + w, y, radius);
  ctx.closePath();
};

const fitText = (ctx: CanvasRenderingContext2D, text: string, maxWidth: number) => {
  if (ctx.measureText(text).width <= maxWidth) return text;
  let short = text;
  while (short.length > 1 && ctx.measureText(`${short}…`).width > maxWidth) short = short.slice(0, -1);
  return `${short}…`;
};

export async function invoiceImageFile(
  invoice: Invoice,
  shop: Shop,
  en = false,
  items: Item[] = [],
): Promise<File> {
  await document.fonts.ready;
  const rows = Math.max(1, invoice.lines.length);
  const gstOn = invoice.showGst !== false;
  const height = Math.max(1080, 940 + rows * 66);
  const canvas = document.createElement('canvas');
  canvas.width = WIDTH;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('Invoice image could not be created');

  const ink = '#1f2434';
  const muted = '#696f80';
  const green = '#5146c6';
  const deep = '#2d276c';
  const gold = '#f4c95d';
  const line = '#e2e3eb';
  const soft = '#f6f5fb';
  const teal = '#197455';

  ctx.fillStyle = '#f2f0f8';
  ctx.fillRect(0, 0, WIDTH, height);
  ctx.fillStyle = '#ffffff';
  rounded(ctx, 28, 28, WIDTH - 56, height - 56, 28);
  ctx.fill();

  // Brand header
  ctx.fillStyle = deep;
  ctx.fillRect(28, 28, WIDTH - 56, 252);
  ctx.fillStyle = gold;
  ctx.fillRect(28, 28, WIDTH - 56, 9);
  ctx.fillStyle = '#ffffff';
  rounded(ctx, MARGIN, 65, 70, 70, 18);
  ctx.fill();
  ctx.fillStyle = deep;
  ctx.font = '800 44px "Noto Sans Telugu", Manrope, sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText('బి', MARGIN + 35, 116);
  ctx.textAlign = 'left';

  ctx.fillStyle = '#ffffff';
  ctx.font = '800 38px "Noto Sans Telugu", Manrope, sans-serif';
  ctx.fillText(fitText(ctx, shop.name || 'Bill Master', 510), MARGIN + 94, 101);
  ctx.fillStyle = '#d8d4ef';
  ctx.font = '500 21px Manrope, "Noto Sans Telugu", sans-serif';
  const shopLine = [
    shop.gstin ? `GSTIN ${shop.gstin}` : '',
    shop.phone ? `Ph ${shop.phone}` : '',
  ].filter(Boolean).join('  ·  ');
  if (shopLine) ctx.fillText(fitText(ctx, shopLine, 520), MARGIN + 94, 134);
  if (shop.address) {
    ctx.font = '500 19px Manrope, "Noto Sans Telugu", sans-serif';
    ctx.fillStyle = '#bfbadf';
    ctx.fillText(fitText(ctx, shop.address, 530), MARGIN + 94, 165);
  }

  ctx.textAlign = 'right';
  ctx.fillStyle = gold;
  ctx.font = '800 32px Manrope, sans-serif';
  ctx.fillText('INVOICE', WIDTH - MARGIN, 94);
  ctx.fillStyle = '#ffffff';
  ctx.font = '600 22px Manrope, sans-serif';
  ctx.fillText(invoice.number, WIDTH - MARGIN, 128);
  ctx.fillStyle = '#d8d4ef';
  ctx.font = '500 19px Manrope, "Noto Sans Telugu", sans-serif';
  ctx.fillText(`${billDate(invoice.dateISO)} · ${timeLabel(invoice.dateISO)}`, WIDTH - MARGIN, 158);
  ctx.fillStyle = invoice.paymentMode === 'udhar' ? '#ffd98b' : '#a8e6d2';
  ctx.font = '700 19px Manrope, sans-serif';
  ctx.fillText(invoice.status === 'void' ? 'VOID' : invoice.paymentMode === 'udhar' ? 'UDHAR / CREDIT' : 'CASH / PAID', WIDTH - MARGIN, 190);

  // Party details
  ctx.textAlign = 'left';
  ctx.fillStyle = muted;
  ctx.font = '700 16px Manrope, sans-serif';
  ctx.fillText('BILLED TO', MARGIN, 323);
  ctx.fillStyle = ink;
  ctx.font = '700 27px "Noto Sans Telugu", Manrope, sans-serif';
  const billedTo = en && invoice.customerName === 'వాక్-ఇన్ కస్టమర్'
    ? 'Walk-in customer'
    : invoice.customerName || 'Walk-in customer';
  ctx.fillText(fitText(ctx, billedTo, 510), MARGIN, 358);
  ctx.fillStyle = muted;
  ctx.font = '500 19px Manrope, sans-serif';
  ctx.fillText('Thank you for shopping with us.', MARGIN, 388);

  rounded(ctx, WIDTH - 326, 310, 254, 94, 14);
  ctx.fillStyle = soft;
  ctx.fill();
  ctx.fillStyle = muted;
  ctx.font = '700 15px Manrope, sans-serif';
  ctx.fillText('AMOUNT DUE', WIDTH - 306, 337);
  ctx.fillStyle = deep;
  ctx.font = '800 34px Manrope, sans-serif';
  ctx.fillText(rupees(invoice.totalPaise), WIDTH - 306, 375);
  if (gstOn) {
    ctx.fillStyle = muted;
    ctx.font = '500 16px Manrope, sans-serif';
    ctx.fillText(`Includes ${rupees(invoice.taxPaise)} GST`, WIDTH - 306, 397);
  }

  // Items table
  const tableY = 438;
  const rowH = 66;
  const tableHeader = 54;
  ctx.fillStyle = deep;
  ctx.fillRect(MARGIN, tableY, CONTENT_WIDTH, tableHeader);
  ctx.fillStyle = '#ffffff';
  ctx.font = '700 17px Manrope, sans-serif';
  ctx.fillText(en ? 'ITEM' : 'ITEM / వస్తువు', MARGIN + 18, tableY + 34);
  ctx.textAlign = 'center';
  ctx.fillText('QTY', 560, tableY + 34);
  ctx.textAlign = 'right';
  ctx.fillText('RATE', 776, tableY + 34);
  ctx.textAlign = 'right';
  ctx.fillText('AMOUNT', WIDTH - MARGIN - 18, tableY + 34);

  invoice.lines.forEach((item, index) => {
    const y = tableY + tableHeader + index * rowH;
    if (index % 2 === 1) {
      ctx.fillStyle = '#faf9fd';
      ctx.fillRect(MARGIN, y, CONTENT_WIDTH, rowH);
    }
    ctx.fillStyle = ink;
    ctx.font = '600 23px "Noto Sans Telugu", Manrope, sans-serif';
    ctx.textAlign = 'left';
    const itemName = en
      ? items.find(row => row.id === item.itemId)?.nameEn || item.nameEn || item.nameTe
      : item.nameTe;
    ctx.fillText(fitText(ctx, itemName, 420), MARGIN + 18, y + 30);
    if (gstOn) {
      ctx.fillStyle = muted;
      ctx.font = '500 16px Manrope, sans-serif';
      ctx.fillText(`GST ${item.taxRate}% · Tax ${rupees(item.taxPaise)}`, MARGIN + 18, y + 52);
    }

    ctx.fillStyle = ink;
    ctx.font = '600 19px Manrope, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(quantityLabel(item.unit, item.qty), 590, y + 34);
    ctx.textAlign = 'right';
    ctx.fillText(rupees(item.unitPricePaise), 778, y + 34);
    ctx.font = '700 20px Manrope, sans-serif';
    ctx.fillText(rupees(item.grossPaise), WIDTH - MARGIN - 18, y + 34);
    ctx.strokeStyle = line;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(MARGIN, y + rowH);
    ctx.lineTo(WIDTH - MARGIN, y + rowH);
    ctx.stroke();
  });

  // Payment/balance summary and totals
  const summaryY = tableY + tableHeader + rows * rowH + 34;
  const leftW = 410;
  rounded(ctx, MARGIN, summaryY, leftW, 220, 16);
  ctx.fillStyle = invoice.paymentMode === 'udhar' ? '#fff7e3' : '#eef8f3';
  ctx.fill();
  ctx.textAlign = 'left';

  ctx.fillStyle = invoice.paymentMode === 'udhar' ? '#a26800' : teal;
  ctx.font = '800 18px Manrope, sans-serif';
  ctx.fillText(invoice.paymentMode === 'udhar' ? 'UDHAR BALANCE' : 'PAYMENT RECEIVED', MARGIN + 22, summaryY + 35);

  if (invoice.paymentMode === 'udhar') {
    const before = invoice.balanceBeforePaise ?? 0;
    const after = invoice.balanceAfterPaise ?? before + invoice.totalPaise;
    ctx.fillStyle = ink;
    ctx.font = '600 21px Manrope, "Noto Sans Telugu", sans-serif';
    ctx.fillText(`Old balance  ${rupees(before)}`, MARGIN + 22, summaryY + 82);
    ctx.fillText(`This bill        ${rupees(invoice.totalPaise)}`, MARGIN + 22, summaryY + 121);
    ctx.strokeStyle = '#e7d7b6';
    ctx.beginPath();
    ctx.moveTo(MARGIN + 22, summaryY + 144);
    ctx.lineTo(MARGIN + leftW - 22, summaryY + 144);
    ctx.stroke();
    ctx.fillStyle = '#8c5900';
    ctx.font = '800 27px Manrope, sans-serif';
    ctx.fillText(`New balance  ${rupees(after)}`, MARGIN + 22, summaryY + 185);
  } else {
    ctx.fillStyle = ink;
    ctx.font = '500 20px Manrope, "Noto Sans Telugu", sans-serif';
    ctx.fillText('This invoice is fully paid.', MARGIN + 22, summaryY + 80);
    ctx.fillStyle = teal;
    ctx.font = '800 28px Manrope, sans-serif';
    ctx.fillText(rupees(invoice.totalPaise), MARGIN + 22, summaryY + 129);
  }

  const totalX = 525;
  const totalW = WIDTH - MARGIN - totalX;
  rounded(ctx, totalX, summaryY, totalW, 220, 16);
  ctx.fillStyle = soft;
  ctx.fill();
  if (gstOn) {
    ctx.textAlign = 'left';
    ctx.fillStyle = muted;
    ctx.font = '500 19px Manrope, sans-serif';
    ctx.fillText('Taxable value', totalX + 22, summaryY + 42);
    ctx.textAlign = 'right';
    ctx.fillStyle = ink;
    ctx.font = '600 19px Manrope, sans-serif';
    ctx.fillText(rupees(invoice.taxablePaise), totalX + totalW - 22, summaryY + 42);
    ctx.textAlign = 'left';
    ctx.fillStyle = muted;
    ctx.fillText(`GST (included)`, totalX + 22, summaryY + 78);
    ctx.textAlign = 'right';
    ctx.fillStyle = ink;
    ctx.fillText(rupees(invoice.taxPaise), totalX + totalW - 22, summaryY + 78);
  }
  const totalBoxY = gstOn ? summaryY + 105 : summaryY + 64;
  ctx.fillStyle = deep;
  rounded(ctx, totalX + 14, totalBoxY, totalW - 28, 92, 12);
  ctx.fill();
  ctx.fillStyle = '#ffffff';
  ctx.textAlign = 'left';
  ctx.font = '700 19px Manrope, sans-serif';
  ctx.fillText('TOTAL', totalX + 34, totalBoxY + 40);
  ctx.textAlign = 'right';
  ctx.font = '800 34px Manrope, sans-serif';
  ctx.fillText(rupees(invoice.totalPaise), totalX + totalW - 34, totalBoxY + 60);

  // Footer
  ctx.textAlign = 'center';
  ctx.fillStyle = muted;
  ctx.font = '500 17px Manrope, "Noto Sans Telugu", sans-serif';
  ctx.fillText(
    fitText(ctx, `Thank you · ${shop.name || 'Bill Master'} · Invoice image generated by Bill Master`, CONTENT_WIDTH),
    WIDTH / 2,
    height - 78,
  );
  ctx.fillStyle = '#b4b3c1';
  ctx.font = '500 15px Manrope, sans-serif';
  ctx.fillText(`${invoice.number} · ${billDate(invoice.dateISO)}`, WIDTH / 2, height - 52);

  const blob = await new Promise<Blob>((resolve, reject) => {
    canvas.toBlob(value => (value ? resolve(value) : reject(new Error('Invoice image could not be created'))), 'image/jpeg', 0.94);
  });
  const safeNumber = invoice.number.replace(/[^A-Za-z0-9]+/g, '-');
  return new File([blob], `invoice-${safeNumber}.jpg`, { type: 'image/jpeg' });
}

/** A customer's balance statement, shareable on WhatsApp as an image. */
export async function balanceImageFile(
  shop: Shop,
  customerName: string,
  balancePaise: number,
  entries: LedgerEntry[] = [],
  en = false,
): Promise<File> {
  await document.fonts.ready;
  const affecting = entries.filter(
    entry => entry.kind === 'opening_balance' || entry.debitPaise > 0 || entry.creditPaise > 0,
  );
  const statement = affecting.slice(0, 30);
  const height = Math.max(1080, 470 + 52 + Math.max(1, statement.length) * 64 + 190);
  const canvas = document.createElement('canvas');
  canvas.width = WIDTH;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('Balance image could not be created');

  const ink = '#1f2434';
  const muted = '#696f80';
  const deep = '#2d276c';
  const gold = '#f4c95d';
  const line = '#e2e3eb';
  const soft = '#f6f5fb';
  const teal = '#197455';

  ctx.fillStyle = '#f2f0f8';
  ctx.fillRect(0, 0, WIDTH, height);
  ctx.fillStyle = '#ffffff';
  rounded(ctx, 28, 28, WIDTH - 56, height - 56, 28);
  ctx.fill();

  // Shop header
  ctx.fillStyle = deep;
  ctx.fillRect(28, 28, WIDTH - 56, 232);
  ctx.fillStyle = gold;
  ctx.fillRect(28, 28, WIDTH - 56, 9);
  ctx.fillStyle = '#ffffff';
  rounded(ctx, MARGIN, 65, 70, 70, 18);
  ctx.fill();
  ctx.fillStyle = deep;
  ctx.font = '800 44px "Noto Sans Telugu", Manrope, sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText('బి', MARGIN + 35, 116);
  ctx.textAlign = 'left';
  ctx.fillStyle = '#ffffff';
  ctx.font = '800 38px "Noto Sans Telugu", Manrope, sans-serif';
  ctx.fillText(fitText(ctx, shop.name || 'Bill Master', 500), MARGIN + 94, 101);
  ctx.fillStyle = '#d8d4ef';
  ctx.font = '500 21px Manrope, "Noto Sans Telugu", sans-serif';
  const shopLine = [
    shop.phone ? `Ph ${shop.phone}` : '',
    shop.gstin ? `GSTIN ${shop.gstin}` : '',
  ].filter(Boolean).join('  ·  ');
  if (shopLine) ctx.fillText(fitText(ctx, shopLine, 510), MARGIN + 94, 134);
  if (shop.address) {
    ctx.font = '500 19px Manrope, "Noto Sans Telugu", sans-serif';
    ctx.fillStyle = '#bfbadf';
    ctx.fillText(fitText(ctx, shop.address, 520), MARGIN + 94, 165);
  }

  ctx.textAlign = 'right';
  ctx.fillStyle = gold;
  ctx.font = '800 30px Manrope, sans-serif';
  ctx.fillText('BALANCE', WIDTH - MARGIN, 96);
  ctx.fillStyle = '#ffffff';
  ctx.font = '600 22px "Noto Sans Telugu", Manrope, sans-serif';
  ctx.fillText(en ? 'Balance statement' : 'బాకీ వివరాలు', WIDTH - MARGIN, 132);
  ctx.fillStyle = '#d8d4ef';
  ctx.font = '500 19px Manrope, sans-serif';
  ctx.fillText(billDate(new Date().toISOString()), WIDTH - MARGIN, 164);

  // Customer and balance panel
  ctx.textAlign = 'left';
  ctx.fillStyle = muted;
  ctx.font = '700 16px Manrope, sans-serif';
  ctx.fillText('CUSTOMER', MARGIN, 312);
  ctx.fillStyle = ink;
  ctx.font = '800 32px "Noto Sans Telugu", Manrope, sans-serif';
  ctx.fillText(fitText(ctx, customerName || 'Customer', CONTENT_WIDTH - 400), MARGIN, 352);

  rounded(ctx, WIDTH - 420, 292, 348, 140, 16);
  ctx.fillStyle = balancePaise > 0 ? '#fff7e3' : '#eef8f3';
  ctx.fill();
  ctx.fillStyle = balancePaise > 0 ? '#a26800' : teal;
  ctx.font = '800 17px Manrope, sans-serif';
  ctx.fillText(
    balancePaise > 0 ? 'BALANCE DUE' : balancePaise < 0 ? 'ADVANCE WITH SHOP' : 'NO BALANCE',
    WIDTH - 398,
    328,
  );
  ctx.fillStyle = balancePaise > 0 ? '#8c5900' : deep;
  ctx.font = '800 38px Manrope, sans-serif';
  ctx.fillText(rupees(Math.abs(balancePaise)), WIDTH - 398, 380);
  ctx.fillStyle = muted;
  ctx.font = '500 17px "Noto Sans Telugu", Manrope, sans-serif';
  ctx.fillText(
    en
      ? (balancePaise > 0 ? 'Amount to pay' : balancePaise < 0 ? 'Extra is with the shop' : 'No balance due')
      : (balancePaise > 0 ? 'మీరు ఇవ్వాల్సిన బాకీ' : balancePaise < 0 ? 'మీ ఖాతాలో అదనంగా ఉంది' : 'బాకీ లేదు'),
    WIDTH - 398,
    410,
  );

  // Opening balance, udhar bills and payments, with the running balance after each
  const tableY = 470;
  const rowH = 64;
  const headerH = 52;
  ctx.fillStyle = deep;
  ctx.fillRect(MARGIN, tableY, CONTENT_WIDTH, headerH);
  ctx.fillStyle = '#ffffff';
  ctx.font = '700 16px Manrope, sans-serif';
  ctx.fillText(en ? 'DATE' : 'DATE / తేదీ', MARGIN + 18, tableY + 34);
  ctx.fillText(en ? 'DETAILS' : 'DETAILS / వివరాలు', MARGIN + 160, tableY + 34);
  ctx.textAlign = 'right';
  ctx.fillText('BILL', 790, tableY + 34);
  ctx.fillText('PAID', 890, tableY + 34);
  ctx.fillText('BALANCE', WIDTH - MARGIN - 18, tableY + 34);

  statement.forEach((entry, index) => {
    const y = tableY + headerH + index * rowH;
    if (index % 2 === 1) {
      ctx.fillStyle = '#faf9fd';
      ctx.fillRect(MARGIN, y, CONTENT_WIDTH, rowH);
    }
    ctx.textAlign = 'left';
    ctx.fillStyle = ink;
    ctx.font = '600 20px Manrope, sans-serif';
    ctx.fillText(billDate(entry.dateISO), MARGIN + 18, y + 38);
    ctx.font = '600 21px "Noto Sans Telugu", Manrope, sans-serif';
    const detail = en
      ? (entry.kind === 'opening_balance'
        ? 'Opening balance'
        : entry.kind === 'invoice'
          ? entry.ref || 'Bill'
          : entry.kind === 'payment' ? 'Payment received' : 'Money given')
      : (entry.kind === 'opening_balance' ? 'ప్రారంభ నిల్వ' : entry.ref || entry.label);
    ctx.fillText(fitText(ctx, detail, 400), MARGIN + 160, y + 38);
    ctx.textAlign = 'right';
    ctx.font = '600 20px Manrope, sans-serif';
    ctx.fillStyle = entry.debitPaise > 0 ? ink : muted;
    ctx.fillText(entry.debitPaise > 0 ? rupees(entry.debitPaise) : '—', 790, y + 38);
    ctx.fillStyle = entry.creditPaise > 0 ? teal : muted;
    ctx.fillText(entry.creditPaise > 0 ? rupees(entry.creditPaise) : '—', 890, y + 38);
    ctx.fillStyle = ink;
    ctx.font = '700 20px Manrope, sans-serif';
    ctx.fillText(rupees(entry.balancePaise), WIDTH - MARGIN - 18, y + 38);
    ctx.strokeStyle = line;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(MARGIN, y + rowH);
    ctx.lineTo(WIDTH - MARGIN, y + rowH);
    ctx.stroke();
  });

  if (!statement.length) {
    rounded(ctx, MARGIN, tableY + headerH + 20, CONTENT_WIDTH, 80, 14);
    ctx.fillStyle = soft;
    ctx.fill();
    ctx.textAlign = 'center';
    ctx.fillStyle = muted;
    ctx.font = '500 21px "Noto Sans Telugu", Manrope, sans-serif';
    ctx.fillText(
      en ? 'No bills or payments recorded yet' : 'ఇంకా బిల్లులు లేదా చెల్లింపులు నమోదు కాలేదు',
      WIDTH / 2,
      tableY + headerH + 68,
    );
    ctx.textAlign = 'left';
  }

  if (affecting.length > statement.length) {
    ctx.textAlign = 'right';
    ctx.fillStyle = muted;
    ctx.font = '500 17px "Noto Sans Telugu", Manrope, sans-serif';
    ctx.fillText(
      en
        ? `${affecting.length - statement.length} earlier entries are not shown`
        : `మరో ${affecting.length - statement.length} పాత ఎంట్రీలు ఇక్కడ లేవు`,
      WIDTH - MARGIN,
      tableY + headerH + Math.max(1, statement.length) * rowH + 34,
    );
    ctx.textAlign = 'left';
  }

  ctx.textAlign = 'center';
  ctx.fillStyle = muted;
  ctx.font = '500 17px Manrope, "Noto Sans Telugu", sans-serif';
  ctx.fillText(
    fitText(
      ctx,
      en
        ? `Thank you · ${shop.name || 'Bill Master'} · Balance statement from Bill Master`
        : `ధన్యవాదాలు · ${shop.name || 'Bill Master'} · Bill Master నుంచి బాకీ వివరాలు`,
      CONTENT_WIDTH,
    ),
    WIDTH / 2,
    height - 72,
  );

  const blob = await new Promise<Blob>((resolve, reject) => {
    canvas.toBlob(value => (value ? resolve(value) : reject(new Error('Balance image could not be created'))), 'image/jpeg', 0.94);
  });
  const safeName = customerName.replace(/[^A-Za-z0-9\u0C00-\u0C7F]+/g, '-').replace(/^-|-$/g, '') || 'customer';
  return new File([blob], `balance-${safeName}.jpg`, { type: 'image/jpeg' });
}

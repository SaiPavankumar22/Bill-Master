/** Domain types shared by the FastAPI backend and the React client. */

export type Unit = 'kg' | 'g' | 'litre' | 'ml' | 'pc' | 'packet' | 'dozen' | 'bag';

export const UNIT_LABELS: Record<Unit, { te: string; en: string }> = {
  kg: { te: 'కిలో', en: 'kg' },
  g: { te: 'గ్రాము', en: 'g' },
  litre: { te: 'లీటర్', en: 'litre' },
  ml: { te: 'మి.లీ', en: 'ml' },
  pc: { te: 'పీస్', en: 'pc' },
  packet: { te: 'ప్యాకెట్', en: 'packet' },
  dozen: { te: 'డజను', en: 'dozen' },
  bag: { te: 'బస్తా', en: 'bag' },
};

export interface Shop {
  name: string;
  gstin?: string;
  phone?: string;
  address?: string;
}

export interface Item {
  id: string;
  nameTe: string;
  nameEn: string;
  aliases: string[];
  unit: Unit;
  pricePaise: number;
  taxRate: number;
  stockTracked?: boolean;
  stockQty?: number;
  stockCountedAt?: string | null;
  soldQty?: number;
  currentStockQty?: number | null;
  reorderLevel?: number | null;
  targetStock?: number | null;
  lowStock?: boolean;
  suggestedOrderQty?: number | null;
}

export interface Customer {
  id: string;
  name: string;
  phone: string;
  openingBalancePaise: number;
  createdAt: string;
}

export type PaymentMode = 'cash' | 'udhar';

export interface InvoiceLine {
  itemId: string;
  nameTe: string;
  nameEn?: string;
  qty: number;
  unit: Unit;
  unitPricePaise: number;
  taxRate: number;
  grossPaise: number;
  taxablePaise: number;
  taxPaise: number;
}

export interface Invoice {
  id: string;
  number: string;
  dateISO: string;
  customerId: string | null;
  customerName: string;
  lines: InvoiceLine[];
  taxablePaise: number;
  taxPaise: number;
  totalPaise: number;
  balanceBeforePaise?: number;
  balanceAfterPaise?: number;
  paymentMode: PaymentMode;
  status: 'saved' | 'void';
  sourceTranscript?: string;
  createdAt: string;
}

export interface Payment {
  id: string;
  customerId: string;
  customerName: string;
  amountPaise: number;
  mode: 'cash' | 'upi' | 'other';
  note?: string;
  balanceAfterPaise?: number;
  dateISO: string;
  createdAt: string;
}

export interface Purchase {
  id: string;
  amountPaise: number;
  note?: string;
  dateISO: string;
  createdAt: string;
}

export interface Adjustment {
  id: string;
  customerId: string;
  refInvoiceId?: string;
  deltaPaise: number;
  reason: string;
  dateISO: string;
  createdAt: string;
}

export type Intent = 'new_bill' | 'payment' | 'purchase' | 'sales_query' | 'daily_briefing' | 'stock_query' | 'stock_recount' | 'unknown';

export interface UnderstoodItem {
  name: string;
  qty: number | null;
  unit: Unit | null;
}

export interface Understanding {
  intent: Intent;
  customer: string | null;
  items: UnderstoodItem[];
  payment_mode: PaymentMode | null;
  amount: number | null;
  confidence: {
    customer: number;
    items: number;
    payment_mode: number;
    qty: number;
  };
  source: 'nebius' | 'local';
  raw?: string;
  note?: string;
  stockQuery?: 'current' | 'sold' | 'out_of_stock' | null;
  resolution?: {
    customerCandidates: { id: string; name: string; phone: string; score: number }[];
    items: {
      spoken: string; itemId: string | null; nameTe: string | null; nameEn: string | null;
      unit: Unit; spokenUnit: Unit | null; pricePaise: number | null; taxRate: number | null;
      qty: number | null; score: number; qtyConfidence: number; unitMismatch?: boolean;
      stockTracked?: boolean; soldQty?: number; currentStockQty?: number | null;
      candidates: { itemId: string; nameTe: string; nameEn: string; unit: Unit; pricePaise: number; taxRate: number; score: number; stockTracked?: boolean; soldQty?: number; currentStockQty?: number | null }[];
    }[];
  };
}

export interface Bootstrap {
  shop: Shop;
  items: Item[];
  customers: Customer[];
  balances: Record<string, number>;
  overdue?: Record<string, number | null>;
  aging?: LedgerAging;
  today: string;
  store: 'mongo' | 'file';
  storeLabel?: string;
  warning?: string | null;
  ai: boolean;
  stt: boolean;
  tts: boolean;
  serverTime: string;
}

export interface LedgerEntry {
  id: string;
  kind: 'opening_balance' | 'invoice' | 'payment' | 'adjustment';
  dateISO: string;
  label: string;
  ref?: string;
  amountPaise?: number;
  debitPaise: number;
  creditPaise: number;
  balancePaise: number;
  transcript?: string;
}

export interface CustomerLedger {
  customer: Customer;
  balancePaise: number;
  entries: LedgerEntry[];
  lastActivityISO: string | null;
}

export type AgingBucket = 'd0to15' | 'd16to30' | 'd31to60' | 'd60plus';

/** One customer's pending udhar, bucketed by the age of its oldest unpaid charge. */
export interface CustomerAging {
  customerId: string;
  customerName: string;
  balancePaise: number;
  oldestDays: number;
  daysSinceLastPayment: number | null;
  bucketKey: AgingBucket;
  buckets: Record<AgingBucket, number>;
  lastReminderISO: string | null;
  remindedToday: boolean;
}

export interface LedgerAging {
  customers: CustomerAging[];
  totals: { balancePaise: number; buckets: Record<AgingBucket, number> };
}

export interface DailySummary {
  dateISO: string;
  salesPaise: number;
  cashPaise: number;
  udharPaise: number;
  paymentsPaise: number;
  outstandingPaise: number;
  invoiceCount: number;
  purchasesPaise: number;
  taxPaise: number;
  bills: Invoice[];
}

export interface StockAlert {
  itemId: string;
  nameTe: string;
  unit: Unit;
  currentStockQty: number;
  lowStock: boolean;
  reorderLevel: number | null;
  targetStock: number | null;
  suggestedOrderQty: number | null;
}

export interface DailyBriefing {
  dateISO: string;
  text: string;
  salesPaise: number;
  cashPaise: number;
  udharPaise: number;
  paymentsPaise: number;
  outstandingPaise: number;
  invoiceCount: number;
  outOfStockCount: number;
  outOfStockItems: { itemId: string; nameTe: string; unit: Unit; currentStockQty: number }[];
  stockAlertCount: number;
  stockAlertItems: StockAlert[];
}

export interface TaxRow {
  rate: number;
  taxablePaise: number;
  taxPaise: number;
}

export interface MonthlyInvoiceRecord {
  number: string;
  dateISO: string;
  customerName: string;
  paymentMode: PaymentMode;
  totalPaise: number;
  taxablePaise: number;
  taxPaise: number;
  lines: InvoiceLine[];
}

export interface MonthlyPaymentRecord {
  dateISO: string;
  customerName: string;
  amountPaise: number;
  mode: Payment['mode'];
  note: string;
}

export interface MonthlyPurchaseRecord {
  dateISO: string;
  amountPaise: number;
  note: string;
}

export interface MonthlyAdjustmentRecord {
  dateISO: string;
  customerName: string;
  invoiceNumber: string;
  deltaPaise: number;
  reason: string;
}

export interface StockReceipt {
  id: string;
  itemId: string;
  nameTe: string;
  unit: Unit;
  qty: number;
  amountPaise: number;
  supplier?: string;
  note?: string;
  dateISO: string;
  createdAt: string;
}

export interface InventoryRow extends Item {
  purchasedQty: number;
  purchasedAmountPaise: number;
  stockValuePaise: number;
}

export interface InventoryOverview {
  items: InventoryRow[];
  receipts: StockReceipt[];
  totals: {
    itemCount: number;
    trackedItemCount: number;
    outOfStockCount: number;
    lowStockCount: number;
    stockValuePaise: number;
    purchasedAmountPaise: number;
    receiptCount: number;
  };
}

export interface SalesAnalytics {
  month: string;
  fromISO: string;
  toISO: string;
  store: 'mongo' | 'file';
  storeLabel: string;
  salesPaise: number;
  cashPaise: number;
  udharPaise: number;
  walkInSalesPaise: number;
  invoiceCount: number;
  walkInInvoiceCount: number;
  previousMonth: string;
  previousSalesPaise: number;
  previousInvoiceCount: number;
  trackedItemCount: number;
  outOfStockCount: number;
  lowStockCount: number;
  lowStockItems: StockAlert[];
  inventoryValuePaise: number;
  taxPaise: number;
  customers: { customerId: string | null; customerName: string; salesPaise: number; invoiceCount: number }[];
  daily: { date: string; salesPaise: number; invoiceCount: number }[];
  products: { itemId: string; nameTe: string; unit: Unit; quantity: number; salesPaise: number; stockTracked: boolean; currentStockQty: number | null }[];
}

export interface MonthlyReport {
  month: string;
  salesPaise: number;
  cashPaise: number;
  udharPaise: number;
  taxPaise: number;
  taxablePaise: number;
  paymentsPaise: number;
  purchasesPaise: number;
  netPaise: number;
  outstandingPaise: number;
  invoiceCount: number;
  taxByRate: TaxRow[];
  invoiceRecords: MonthlyInvoiceRecord[];
  paymentRecords: MonthlyPaymentRecord[];
  purchaseRecords: MonthlyPurchaseRecord[];
  adjustmentRecords: MonthlyAdjustmentRecord[];
  fromISO: string;
  toISO: string;
  shop: Shop;
}

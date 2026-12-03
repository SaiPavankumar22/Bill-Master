"""HTTP routes: daily close, monthly tax records and shop profile."""
from __future__ import annotations

import re
import csv
import io

from fastapi import APIRouter, HTTPException, Query, Response

from ..db import now_iso
from ..ledger import local_day, summarize_month, summarize_day
from ..models import ShopIn
from ..money import line_gross
from ..services.analytics import build_daily_briefing, previous_month, stock_alert_details, summarize_analytics
from ..services.billing import inventory_rows, store

router = APIRouter(prefix="/api", tags=["reports"])


@router.post("/shop")
def save_shop(payload: ShopIn):
    """Save the shop profile; only the fields that were sent change."""
    patch = payload.model_dump(exclude_none=True, by_alias=True)
    if not patch:
        return store().get_shop()
    return store().save_shop(patch)


@router.get("/summary/daily")
def daily_summary(date: str | None = Query(default=None)):
    current = store()
    day = date or local_day(now_iso())
    return summarize_day(
        day,
        current.list_customers(),
        current.list_invoices(),
        current.list_payments(),
        current.list_purchases(),
        current.list_adjustments(),
    )


@router.get("/briefing/daily")
def daily_briefing():
    current = store()
    return build_daily_briefing(
        daily_summary(date=None),
        inventory_rows(current.list_items(), current.list_invoices()),
    )


@router.get("/reports/monthly")
def monthly_report(month: str | None = Query(default=None)):
    current = store()
    target = month or local_day(now_iso())[:7]
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", target):
        raise HTTPException(status_code=422, detail="నెల ఫార్మాట్ YYYY-MM")
    result = summarize_month(
        target,
        current.get_shop(),
        current.list_customers(),
        current.list_invoices(),
        current.list_payments(),
        current.list_purchases(),
        current.list_adjustments(),
    )
    # Add void rate to monthly report
    all_invoices = current.list_invoices()
    total = len(all_invoices)
    void_count = sum(1 for inv in all_invoices if inv.get("status") == "void")
    result["voidRate"] = round(void_count / total * 100, 1) if total > 0 else 0
    result["totalInvoices"] = total
    result["voidInvoices"] = void_count
    return result


@router.get("/analytics")
def sales_analytics(month: str | None = Query(default=None)):
    current = store()
    target = month or local_day(now_iso())[:7]
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", target):
        raise HTTPException(status_code=422, detail="నెల ఫార్మాట్ YYYY-MM")
    result = current.sales_analytics(target)
    previous = current.sales_analytics(previous_month(target))
    inventory = inventory_rows(current.list_items(), current.list_invoices())
    by_id = {item["id"]: item for item in inventory}
    for product in result["products"]:
        item = by_id.get(product["itemId"])
        product["stockTracked"] = bool(item and item["stockTracked"])
        product["currentStockQty"] = item["currentStockQty"] if item else None
    tracked = [item for item in inventory if item["stockTracked"]]
    low_stock = sorted(
        (item for item in tracked if item["lowStock"]),
        key=lambda item: (item["currentStockQty"], item["nameTe"]),
    )
    analytics = summarize_analytics(target, current.list_invoices())
    return {
        **result,
        "previousMonth": previous["month"],
        "previousSalesPaise": previous["salesPaise"],
        "previousInvoiceCount": previous["invoiceCount"],
        "trackedItemCount": len(tracked),
        "outOfStockCount": sum(1 for item in tracked if item["currentStockQty"] <= 0),
        "lowStockCount": len(low_stock),
        "lowStockItems": [stock_alert_details(item) for item in low_stock],
        "inventoryValuePaise": sum(
            line_gross(int(item["pricePaise"]), max(0, item["currentStockQty"])) for item in tracked
        ),
        "store": current.kind,
        "storeLabel": current.label,
        "voidRate": result.get("voidRate", 0),
        "dayOfWeek": analytics.get("dayOfWeek"),
        "hourly": analytics.get("hourly"),
    }


@router.get("/export/csv")
def export_csv(
    month: str | None = Query(default=None),
    format: str = Query(default="summary", regex="^(summary|detail|full)$"),
):
    """Export monthly data as CSV."""
    current = store()
    target = month or local_day(now_iso())[:7]
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", target):
        raise HTTPException(status_code=422, detail="నెల ఫార్మాట్ YYYY-MM")
    
    result = summarize_month(
        target,
        current.get_shop(),
        current.list_customers(),
        current.list_invoices(),
        current.list_payments(),
        current.list_purchases(),
        current.list_adjustments(),
    )
    
    # Add void info
    all_invoices = current.list_invoices()
    total = len(all_invoices)
    void_count = sum(1 for inv in all_invoices if inv.get("status") == "void")
    result["voidRate"] = round(void_count / total * 100, 1) if total > 0 else 0
    result["totalInvoices"] = total
    result["voidInvoices"] = void_count
    
    if format == "summary":
        # Export summary data
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Bill Master Export', target])
        writer.writerow(['Shop', result.get('shop', {}).get('name', '')])
        writer.writerow(['Period', target])
        writer.writerow(['Sales (paise)', result.get('salesPaise', 0)])
        writer.writerow(['Cash (paise)', result.get('cashPaise', 0)])
        writer.writerow(['Udhar (paise)', result.get('udharPaise', 0)])
        writer.writerow(['Tax (paise)', result.get('taxPaise', 0)])
        writer.writerow(['Purchases (paise)', result.get('purchasesPaise', 0)])
        writer.writerow(['Net (paise)', result.get('netPaise', 0)])
        writer.writerow(['Outstanding (paise)', result.get('outstandingPaise', 0)])
        writer.writerow(['Invoice Count', result.get('invoiceCount', 0)])
        writer.writerow(['Void Invoices', void_count])
        writer.writerow(['Void Rate (%)', result.get('voidRate', 0)])
        
        filename = f"billmaster_{target}_summary.csv"
        return Response(
            output.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    
    elif format == "detail":
        # Export detailed invoice records
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Bill Master Detail Export', target])
        writer.writerow(['Shop', result.get('shop', {}).get('name', '')])
        writer.writerow([])
        writer.writerow(['Invoice Records'])
        writer.writerow(['Invoice Number', 'Date', 'Customer', 'Payment Mode', 'Total (paise)', 'Tax (paise)', 'Void'])
        for invoice in result.get('invoiceRecords', []):
            writer.writerow([
                invoice.get('number', ''),
                invoice.get('dateISO', ''),
                invoice.get('customerName', ''),
                invoice.get('paymentMode', ''),
                invoice.get('totalPaise', 0),
                invoice.get('taxPaise', 0),
                invoice.get('status', 'saved') == 'void'
            ])
        
        writer.writerow(['Payment Records'])
        writer.writerow(['Date', 'Customer', 'Amount (paise)', 'Mode', 'Note'])
        for payment in result.get('paymentRecords', []):
            writer.writerow([
                payment.get('dateISO', ''),
                payment.get('customerName', ''),
                payment.get('amountPaise', 0),
                payment.get('mode', ''),
                payment.get('note', '')
            ])
        
        writer.writerow(['Purchase Records'])
        writer.writerow(['Date', 'Amount (paise)', 'Note'])
        for purchase in result.get('purchaseRecords', []):
            writer.writerow([
                purchase.get('dateISO', ''),
                purchase.get('amountPaise', 0),
                purchase.get('note', '')
            ])
        
        filename = f"billmaster_{target}_detail.csv"
        return Response(
            output.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    
    else:
        # Export full data
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Bill Master Full Export', target])
        writer.writerow(['Shop', result.get('shop', {}).get('name', '')])
        writer.writerow([])
        writer.writerow(['Invoice Records'])
        writer.writerow(['Invoice Number', 'Date', 'Customer', 'Payment Mode', 'Total (paise)', 'Tax (paise)', 'Status', 'Customer ID'])
        for invoice in result.get('invoiceRecords', []):
            writer.writerow([
                invoice.get('number', ''),
                invoice.get('dateISO', ''),
                invoice.get('customerName', ''),
                invoice.get('paymentMode', ''),
                invoice.get('totalPaise', 0),
                invoice.get('taxPaise', 0),
                invoice.get('status', 'saved'),
                invoice.get('customerId', '')
            ])
        
        writer.writerow(['Payment Records'])
        writer.writerow(['Date', 'Customer', 'Amount (paise)', 'Mode', 'Note'])
        for payment in result.get('paymentRecords', []):
            writer.writerow([
                payment.get('dateISO', ''),
                payment.get('customerName', ''),
                payment.get('amountPaise', 0),
                payment.get('mode', ''),
                payment.get('note', '')
            ])
        
        writer.writerow(['Purchase Records'])
        writer.writerow(['Date', 'Amount (paise)', 'Note'])
        for purchase in result.get('purchaseRecords', []):
            writer.writerow([
                purchase.get('dateISO', ''),
                purchase.get('amountPaise', 0),
                purchase.get('note', '')
            ])
        
        writer.writerow(['Adjustment Records'])
        writer.writerow(['Date', 'Customer', 'Invoice', 'Delta (paise)', 'Reason'])
        for adjustment in result.get('adjustmentRecords', []):
            writer.writerow([
                adjustment.get('dateISO', ''),
                adjustment.get('customerName', ''),
                adjustment.get('invoiceNumber', ''),
                adjustment.get('deltaPaise', 0),
                adjustment.get('reason', '')
            ])
        
        filename = f"billmaster_{target}_full.csv"
        return Response(
            output.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
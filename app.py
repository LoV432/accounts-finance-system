"""Accounts & Finance Management System - Flask backend.

Two kinds of routes:
  * page routes  (/invoices, /bills, ...) return HTML pages
  * API routes   (/api/...) return JSON; the pages call them with jQuery AJAX
"""
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import Flask, jsonify, render_template, request

from config import DATABASE_URL
from models import (ZERO, Bill, Customer, Invoice, PaymentMade,
                    PaymentReceived, Supplier, db, money)

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = DATABASE_URL
db.init_app(app)

PAYMENT_METHODS = ["Cash", "Bank Transfer", "Cheque", "Online"]

with app.app_context():
    db.create_all()  # creates any missing tables on startup


# ------------------------------------------------------------ input checking

class BadInput(Exception):
    """Raised when the user submits invalid data. Sent back as HTTP 400."""


@app.errorhandler(BadInput)
def handle_bad_input(error):
    return jsonify(error=str(error)), 400


def form_data():
    return request.get_json(silent=True) or {}


def required_text(data, field, label):
    value = str(data.get(field) or "").strip()
    if not value:
        raise BadInput(f"{label} is required.")
    return value


def optional_text(data, field):
    value = str(data.get(field) or "").strip()
    return value or None  # store NULL instead of '' (same on Postgres and Oracle)


def parse_amount(value):
    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise BadInput("Amount must be a number.")
    if amount <= 0:
        raise BadInput("Amount must be greater than zero.")
    if amount >= Decimal("10000000000"):
        raise BadInput("Amount is too large.")
    return amount


def parse_date(value, label):
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise BadInput(f"{label} is not a valid date.")


def parse_method(value):
    if value not in PAYMENT_METHODS:
        raise BadInput("Select a valid payment method.")
    return value


def get_record(model, record_id, label):
    try:
        record = db.session.get(model, int(record_id))
    except (TypeError, ValueError):
        record = None
    if record is None:
        raise BadInput(f"Select a valid {label}.")
    return record


def filter_by_status(documents, status):
    """status: 'all', 'open' (not fully paid) or 'overdue'."""
    if status == "open":
        return [d for d in documents if d.balance > 0]
    if status == "overdue":
        return [d for d in documents if d.is_overdue]
    return documents


# ---------------------------------------------------------------- HTML pages

@app.get("/")
def dashboard_page():
    return render_template("dashboard.html")


@app.get("/customers")
def customers_page():
    return render_template("customers.html")


@app.get("/invoices")
def invoices_page():
    return render_template("invoices.html")


@app.get("/payments-received")
def payments_received_page():
    return render_template("payments_received.html", methods=PAYMENT_METHODS)


@app.get("/receivables")
def receivables_page():
    return render_template("receivables.html")


@app.get("/reports/customer-balances")
def customer_balances_page():
    return render_template("customer_balances.html")


@app.get("/suppliers")
def suppliers_page():
    return render_template("suppliers.html")


@app.get("/bills")
def bills_page():
    return render_template("bills.html")


@app.get("/payments-made")
def payments_made_page():
    return render_template("payments_made.html", methods=PAYMENT_METHODS)


@app.get("/payables")
def payables_page():
    return render_template("payables.html")


@app.get("/reports/supplier-balances")
def supplier_balances_page():
    return render_template("supplier_balances.html")


# ------------------------------------------------ API: Accounts Receivable

@app.get("/api/customers")
def list_customers():
    customers = Customer.query.order_by(Customer.name).all()
    return jsonify([c.to_dict() for c in customers])


@app.post("/api/customers")
def add_customer():
    data = form_data()
    customer = Customer(
        name=required_text(data, "name", "Customer name"),
        phone=optional_text(data, "phone"),
        email=optional_text(data, "email"),
        address=optional_text(data, "address"),
    )
    db.session.add(customer)
    db.session.commit()
    return jsonify(customer.to_dict()), 201


@app.get("/api/invoices")
def list_invoices():
    invoices = Invoice.query.order_by(Invoice.invoice_date.desc(), Invoice.id.desc()).all()
    invoices = filter_by_status(invoices, request.args.get("status", "all"))
    return jsonify([i.to_dict() for i in invoices])


@app.post("/api/invoices")
def create_invoice():
    data = form_data()
    customer = get_record(Customer, data.get("customer_id"), "customer")
    invoice_date = parse_date(data.get("invoice_date"), "Invoice date")
    due_date = parse_date(data.get("due_date"), "Due date")
    if due_date < invoice_date:
        raise BadInput("Due date cannot be before the invoice date.")

    invoice = Invoice(
        customer=customer,
        invoice_date=invoice_date,
        due_date=due_date,
        description=required_text(data, "description", "Description"),
        amount=parse_amount(data.get("amount")),
    )
    db.session.add(invoice)
    db.session.commit()
    return jsonify(invoice.to_dict()), 201


@app.get("/api/payments-received")
def list_payments_received():
    payments = PaymentReceived.query.order_by(
        PaymentReceived.payment_date.desc(), PaymentReceived.id.desc()).all()
    return jsonify([p.to_dict() for p in payments])


@app.post("/api/payments-received")
def record_payment_received():
    data = form_data()
    invoice = get_record(Invoice, data.get("invoice_id"), "invoice")
    amount = parse_amount(data.get("amount"))
    payment_date = parse_date(data.get("payment_date"), "Payment date")

    if invoice.balance <= 0:
        raise BadInput(f"{invoice.invoice_no} is already fully paid.")
    if amount > invoice.balance:
        raise BadInput(f"Amount is more than the balance due on "
                       f"{invoice.invoice_no} (Rs {invoice.balance:,.2f}).")
    if payment_date < invoice.invoice_date:
        raise BadInput("Payment date cannot be before the invoice date.")

    payment = PaymentReceived(
        invoice=invoice,
        payment_date=payment_date,
        amount=amount,
        method=parse_method(data.get("method")),
        reference=optional_text(data, "reference"),
    )
    db.session.add(payment)
    db.session.commit()
    return jsonify(payment.to_dict()), 201


# --------------------------------------------------- API: Accounts Payable

@app.get("/api/suppliers")
def list_suppliers():
    suppliers = Supplier.query.order_by(Supplier.name).all()
    return jsonify([s.to_dict() for s in suppliers])


@app.post("/api/suppliers")
def add_supplier():
    data = form_data()
    supplier = Supplier(
        name=required_text(data, "name", "Supplier name"),
        phone=optional_text(data, "phone"),
        email=optional_text(data, "email"),
        address=optional_text(data, "address"),
    )
    db.session.add(supplier)
    db.session.commit()
    return jsonify(supplier.to_dict()), 201


@app.get("/api/bills")
def list_bills():
    bills = Bill.query.order_by(Bill.bill_date.desc(), Bill.id.desc()).all()
    bills = filter_by_status(bills, request.args.get("status", "all"))
    return jsonify([b.to_dict() for b in bills])


@app.post("/api/bills")
def create_bill():
    data = form_data()
    supplier = get_record(Supplier, data.get("supplier_id"), "supplier")
    bill_date = parse_date(data.get("bill_date"), "Bill date")
    due_date = parse_date(data.get("due_date"), "Due date")
    if due_date < bill_date:
        raise BadInput("Due date cannot be before the bill date.")

    bill = Bill(
        supplier=supplier,
        supplier_ref=optional_text(data, "supplier_ref"),
        bill_date=bill_date,
        due_date=due_date,
        description=required_text(data, "description", "Description"),
        amount=parse_amount(data.get("amount")),
    )
    db.session.add(bill)
    db.session.commit()
    return jsonify(bill.to_dict()), 201


@app.get("/api/payments-made")
def list_payments_made():
    payments = PaymentMade.query.order_by(
        PaymentMade.payment_date.desc(), PaymentMade.id.desc()).all()
    return jsonify([p.to_dict() for p in payments])


@app.post("/api/payments-made")
def record_payment_made():
    data = form_data()
    bill = get_record(Bill, data.get("bill_id"), "bill")
    amount = parse_amount(data.get("amount"))
    payment_date = parse_date(data.get("payment_date"), "Payment date")

    if bill.balance <= 0:
        raise BadInput(f"{bill.bill_no} is already fully paid.")
    if amount > bill.balance:
        raise BadInput(f"Amount is more than the balance due on "
                       f"{bill.bill_no} (Rs {bill.balance:,.2f}).")
    if payment_date < bill.bill_date:
        raise BadInput("Payment date cannot be before the bill date.")

    payment = PaymentMade(
        bill=bill,
        payment_date=payment_date,
        amount=amount,
        method=parse_method(data.get("method")),
        reference=optional_text(data, "reference"),
    )
    db.session.add(payment)
    db.session.commit()
    return jsonify(payment.to_dict()), 201


# ------------------------------------------------------- API: reports

def balance_report(parties, documents_of):
    """One row per customer/supplier with totals, plus a grand total row."""
    rows = []
    for party in parties:
        docs = documents_of(party)
        rows.append({
            "id": party.id,
            "name": party.name,
            "phone": party.phone,
            "documents": len(docs),
            "total": sum((d.amount for d in docs), ZERO),
            "paid": sum((d.paid_amount for d in docs), ZERO),
            "balance": sum((d.balance for d in docs), ZERO),
            "overdue": sum((d.balance for d in docs if d.is_overdue), ZERO),
        })

    totals = {key: sum((r[key] for r in rows), ZERO)
              for key in ("total", "paid", "balance", "overdue")}
    for row in rows:
        for key in totals:
            row[key] = money(row[key])
    return {"rows": rows, "totals": {k: money(v) for k, v in totals.items()}}


@app.get("/api/reports/customer-balances")
def customer_balances():
    customers = Customer.query.order_by(Customer.name).all()
    return jsonify(balance_report(customers, lambda c: c.invoices))


@app.get("/api/reports/supplier-balances")
def supplier_balances():
    suppliers = Supplier.query.order_by(Supplier.name).all()
    return jsonify(balance_report(suppliers, lambda s: s.bills))


def summarize(documents):
    open_docs = [d for d in documents if d.balance > 0]
    overdue = [d for d in open_docs if d.is_overdue]
    return {
        "outstanding": money(sum((d.balance for d in open_docs), ZERO)),
        "overdue": money(sum((d.balance for d in overdue), ZERO)),
        "open_count": len(open_docs),
        "overdue_count": len(overdue),
    }


@app.get("/api/dashboard")
def dashboard():
    invoices = Invoice.query.all()
    bills = Bill.query.all()
    receivable = summarize(invoices)
    payable = summarize(bills)

    def most_overdue(documents):
        late = sorted((d for d in documents if d.is_overdue),
                      key=lambda d: d.days_overdue, reverse=True)
        return [d.to_dict() for d in late[:5]]

    return jsonify({
        "receivable": receivable,
        "payable": payable,
        "net_position": receivable["outstanding"] - payable["outstanding"],
        "overdue_invoices": most_overdue(invoices),
        "overdue_bills": most_overdue(bills),
    })


if __name__ == "__main__":
    # 0.0.0.0 = reachable from other devices on the network (e.g. phone, viva PC)
    app.run(host="0.0.0.0", port=5000, debug=True)

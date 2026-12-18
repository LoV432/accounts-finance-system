"""Accounts & Finance Management System - Flask backend.

Two kinds of routes:
  * page routes  (/invoices, /bills, ...) return HTML pages
  * API routes   (/api/...) return JSON; the pages call them with jQuery AJAX

Flow of a typical request (e.g. creating an invoice):
  1. jQuery sends POST /api/invoices with the form data as JSON
  2. create_invoice() checks every field (raises BadInput if something is wrong)
  3. SQLAlchemy turns the new Invoice object into an INSERT statement
  4. the saved invoice is returned as JSON and the page refreshes its table
"""
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import Flask, jsonify, render_template, request

from config import DATABASE_URL
from models import (ZERO, Bill, Customer, Invoice, PaymentMade,
                    PaymentReceived, Supplier, db, money)

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = DATABASE_URL  # which database to connect to
db.init_app(app)  # connect the SQLAlchemy object from models.py to this app

# The only payment methods the system accepts (also shown in the dropdowns).
PAYMENT_METHODS = ["Cash", "Bank Transfer", "Cheque", "Online"]

with app.app_context():
    db.create_all()  # creates any missing tables on startup (existing data is kept)


# ------------------------------------------------------------ input checking
# Never trust data coming from the browser: the HTML form has checks too,
# but anyone can bypass those, so every value is checked again here.

class BadInput(Exception):
    """Raised when the user submits invalid data. Sent back as HTTP 400."""


@app.errorhandler(BadInput)
def handle_bad_input(error):
    # Any BadInput raised inside a route ends up here and becomes
    # {"error": "message"}, which the page shows in a red box.
    return jsonify(error=str(error)), 400


def form_data():
    """The JSON body sent by jQuery, or {} if there is none."""
    return request.get_json(silent=True) or {}


def required_text(data, field, label):
    """Return the trimmed text of a field, or fail if it is empty."""
    value = str(data.get(field) or "").strip()
    if not value:
        raise BadInput(f"{label} is required.")
    return value


def optional_text(data, field):
    value = str(data.get(field) or "").strip()
    return value or None  # store NULL instead of '' (same on Postgres and Oracle)


def parse_amount(value):
    """Convert to Decimal rounded to 2 places (paisa). Must be above zero.

    Decimal is used instead of float because floats cannot store money
    exactly (in Python 0.1 + 0.2 == 0.30000000000000004).
    """
    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise BadInput("Amount must be a number.")
    if amount <= 0:
        raise BadInput("Amount must be greater than zero.")
    if amount >= Decimal("10000000000"):  # the column is Numeric(12, 2): max 10 digits before the point
        raise BadInput("Amount is too large.")
    return amount


def parse_date(value, label):
    """Dates arrive as 'YYYY-MM-DD' (the format of <input type="date">)."""
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise BadInput(f"{label} is not a valid date.")


def parse_method(value):
    if value not in PAYMENT_METHODS:
        raise BadInput("Select a valid payment method.")
    return value


def get_record(model, record_id, label):
    """Load one row by id, e.g. get_record(Customer, 3, "customer").

    Fails with a friendly message if the id is missing, not a number,
    or does not exist in the database.
    """
    try:
        record = db.session.get(model, int(record_id))
    except (TypeError, ValueError):
        record = None
    if record is None:
        raise BadInput(f"Select a valid {label}.")
    return record


def filter_by_status(documents, status):
    """Filter invoices or bills by ?status= in the URL.

    status: 'all', 'open' (not fully paid) or 'overdue'.
    Filtering is done in Python because balance/overdue are calculated
    values, not database columns. Fine for a small company's data.
    """
    if status == "open":
        return [d for d in documents if d.balance > 0]
    if status == "overdue":
        return [d for d in documents if d.is_overdue]
    return documents


# ---------------------------------------------------------------- HTML pages
# These only return the empty page layout. The data in the tables is loaded
# afterwards by jQuery from the /api/... routes below.
# @app.get("/x") means: when the browser requests GET /x, run this function.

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
# Pattern used by every API route:
#   GET  -> query the table, convert each row with to_dict(), return a JSON list
#   POST -> check the input, create the object, add + commit, return it as JSON
#           with status 201 ("Created")

@app.get("/api/customers")
def list_customers():
    # SQL: SELECT * FROM customers ORDER BY name
    customers = Customer.query.order_by(Customer.name).all()
    return jsonify([c.to_dict() for c in customers])


@app.post("/api/customers")
def add_customer():
    data = form_data()  # e.g. {"name": "Al-Noor Traders", "phone": "0300-...", ...}
    customer = Customer(
        name=required_text(data, "name", "Customer name"),
        phone=optional_text(data, "phone"),
        email=optional_text(data, "email"),
        address=optional_text(data, "address"),
    )
    db.session.add(customer)  # stage the INSERT
    db.session.commit()       # save it permanently; the database assigns the id here
    return jsonify(customer.to_dict()), 201


@app.get("/api/invoices")
def list_invoices():
    # Newest first. Optional filter: /api/invoices?status=open or ?status=overdue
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

    # Setting customer=... fills in customer_id automatically (relationship).
    # The invoice number (INV-0001) is not entered: it comes from the id.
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

    # Business rules: no paying a settled invoice, no overpaying,
    # and no payment dated before the invoice existed.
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
# Mirror image of Accounts Receivable: suppliers instead of customers,
# bills instead of invoices, payments made instead of payments received.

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

    # Same business rules as payments received.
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
    """One row per customer/supplier with totals, plus a grand total row.

    Used for both balance reports, so the same code serves customers and
    suppliers:
      parties      - list of customers OR suppliers
      documents_of - function giving a party's invoices OR bills,
                     e.g. lambda c: c.invoices
    """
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

    # Grand totals are added up while values are still exact Decimals,
    # then everything is converted to numbers for JSON.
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
    """Dashboard figures for a list of invoices or bills."""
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
        """The 5 overdue items that are the most days late."""
        late = sorted((d for d in documents if d.is_overdue),
                      key=lambda d: d.days_overdue, reverse=True)
        return [d.to_dict() for d in late[:5]]

    return jsonify({
        "receivable": receivable,
        "payable": payable,
        # positive = customers owe us more than we owe suppliers
        "net_position": receivable["outstanding"] - payable["outstanding"],
        "overdue_invoices": most_overdue(invoices),
        "overdue_bills": most_overdue(bills),
    })


if __name__ == "__main__":
    # Runs only with `python app.py` (not when imported, e.g. by seed.py).
    # debug=True reloads on code changes and shows error details; turn it
    # off for anything beyond a local demo.
    # 0.0.0.0 = reachable from other devices on the network (e.g. phone, viva PC)
    app.run(host="0.0.0.0", port=5000, debug=True)

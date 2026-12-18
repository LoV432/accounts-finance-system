"""Database tables for the Accounts & Finance Management System.

Written with SQLAlchemy so the same code runs on PostgreSQL and Oracle.
Rules followed to keep it portable:
  * every String has a length (Oracle's VARCHAR2 requires one)
  * money is Numeric(12, 2), never Float (floats cause rounding errors)
  * no column is named date/number/comment/user (reserved words in Oracle)
  * empty text is saved as NULL (Oracle treats '' as NULL anyway)
  * ids use Identity() (auto-numbering that works on both databases)

Tables
  Accounts Receivable: customers -> invoices -> payments_received
  Accounts Payable:    suppliers -> bills    -> payments_made
"""
from datetime import date
from decimal import Decimal

from flask_sqlalchemy import SQLAlchemy

# The SQLAlchemy object. app.py connects it to the Flask app with db.init_app().
db = SQLAlchemy()
ZERO = Decimal("0.00")  # starting value for sums, so totals stay Decimal

# How a model works:
#   * each class = one table, each db.Column = one column
#   * db.ForeignKey("customers.id") = the column must hold an existing customer id
#   * db.relationship(...) is not a column; it lets Python code follow the link,
#     e.g. invoice.customer.name or customer.invoices
#   * back_populates links the two sides (Customer.invoices <-> Invoice.customer)
#   * lazy="selectin" loads related rows in one extra query instead of one
#     query per row (avoids the "N+1 queries" problem)


def money(value):
    """Convert a Decimal to a float for sending as JSON."""
    return float(value)


class OpenBalanceMixin:
    """Shared logic for invoices and bills: paid amount, balance and status.

    These values are calculated from the payments, not stored, so they can
    never get out of sync with the payment records.

    A "mixin" is a class whose methods are shared by other classes:
    Invoice and Bill both inherit these, so the rules are written once.
    @property means it is used like a field: invoice.balance (no brackets).
    """

    @property
    def paid_amount(self):
        return sum((p.amount for p in self.payments), ZERO)

    @property
    def balance(self):
        return self.amount - self.paid_amount

    @property
    def is_overdue(self):
        return self.balance > 0 and self.due_date < date.today()

    @property
    def days_overdue(self):
        return (date.today() - self.due_date).days if self.is_overdue else 0

    @property
    def status(self):
        # Checked in this order, so a late part-payment shows as "Overdue".
        if self.balance <= 0:
            return "Paid"
        if self.is_overdue:
            return "Overdue"
        if self.paid_amount > 0:
            return "Partially Paid"
        return "Unpaid"


# ---------------------------------------------------------------- Receivable

class Customer(db.Model):
    __tablename__ = "customers"

    id = db.Column(db.Integer, db.Identity(), primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    email = db.Column(db.String(100))
    address = db.Column(db.String(200))

    invoices = db.relationship("Invoice", back_populates="customer", lazy="selectin")

    def to_dict(self):
        """Convert to a dictionary so Flask can send it as JSON."""
        return {"id": self.id, "name": self.name, "phone": self.phone,
                "email": self.email, "address": self.address}


class Invoice(OpenBalanceMixin, db.Model):
    """An invoice sent to a customer (money the customer owes us).
    Inherits paid_amount / balance / status from OpenBalanceMixin."""
    __tablename__ = "invoices"

    id = db.Column(db.Integer, db.Identity(), primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False)
    invoice_date = db.Column(db.Date, nullable=False)
    due_date = db.Column(db.Date, nullable=False)
    description = db.Column(db.String(200), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)

    customer = db.relationship("Customer", back_populates="invoices", lazy="selectin")
    payments = db.relationship("PaymentReceived", back_populates="invoice", lazy="selectin")

    @property
    def invoice_no(self):
        # id 7 -> "INV-0007". Built from the id, so it is always unique
        # and needs no extra column.
        return f"INV-{self.id:04d}"

    def to_dict(self):
        return {
            "id": self.id, "invoice_no": self.invoice_no,
            "customer_id": self.customer_id, "customer_name": self.customer.name,
            "invoice_date": self.invoice_date.isoformat(),
            "due_date": self.due_date.isoformat(),
            "description": self.description,
            # calculated values are included so the page doesn't need to work them out
            "amount": money(self.amount), "paid": money(self.paid_amount),
            "balance": money(self.balance), "status": self.status,
            "days_overdue": self.days_overdue,
        }


class PaymentReceived(db.Model):
    """Money received from a customer against one invoice.
    An invoice can have many payments (paid in instalments)."""
    __tablename__ = "payments_received"

    id = db.Column(db.Integer, db.Identity(), primary_key=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey("invoices.id"), nullable=False)
    payment_date = db.Column(db.Date, nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    method = db.Column(db.String(20), nullable=False)
    reference = db.Column(db.String(50))

    invoice = db.relationship("Invoice", back_populates="payments", lazy="selectin")

    @property
    def receipt_no(self):
        return f"RCV-{self.id:04d}"

    def to_dict(self):
        return {
            "id": self.id, "receipt_no": self.receipt_no,
            "invoice_id": self.invoice_id, "invoice_no": self.invoice.invoice_no,
            "customer_name": self.invoice.customer.name,
            "payment_date": self.payment_date.isoformat(),
            "amount": money(self.amount), "method": self.method,
            "reference": self.reference,
        }


# ------------------------------------------------------------------- Payable

class Supplier(db.Model):
    __tablename__ = "suppliers"

    id = db.Column(db.Integer, db.Identity(), primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    email = db.Column(db.String(100))
    address = db.Column(db.String(200))

    bills = db.relationship("Bill", back_populates="supplier", lazy="selectin")

    def to_dict(self):
        return {"id": self.id, "name": self.name, "phone": self.phone,
                "email": self.email, "address": self.address}


class Bill(OpenBalanceMixin, db.Model):
    """A bill received from a supplier (money we owe). Same idea as Invoice."""
    __tablename__ = "bills"

    id = db.Column(db.Integer, db.Identity(), primary_key=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"), nullable=False)
    supplier_ref = db.Column(db.String(50))  # the supplier's own invoice number
    bill_date = db.Column(db.Date, nullable=False)
    due_date = db.Column(db.Date, nullable=False)
    description = db.Column(db.String(200), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)

    supplier = db.relationship("Supplier", back_populates="bills", lazy="selectin")
    payments = db.relationship("PaymentMade", back_populates="bill", lazy="selectin")

    @property
    def bill_no(self):
        return f"BILL-{self.id:04d}"

    def to_dict(self):
        return {
            "id": self.id, "bill_no": self.bill_no,
            "supplier_id": self.supplier_id, "supplier_name": self.supplier.name,
            "supplier_ref": self.supplier_ref,
            "bill_date": self.bill_date.isoformat(),
            "due_date": self.due_date.isoformat(),
            "description": self.description,
            "amount": money(self.amount), "paid": money(self.paid_amount),
            "balance": money(self.balance), "status": self.status,
            "days_overdue": self.days_overdue,
        }


class PaymentMade(db.Model):
    """Money paid to a supplier against one bill."""
    __tablename__ = "payments_made"

    id = db.Column(db.Integer, db.Identity(), primary_key=True)
    bill_id = db.Column(db.Integer, db.ForeignKey("bills.id"), nullable=False)
    payment_date = db.Column(db.Date, nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    method = db.Column(db.String(20), nullable=False)
    reference = db.Column(db.String(50))

    bill = db.relationship("Bill", back_populates="payments", lazy="selectin")

    @property
    def voucher_no(self):
        return f"PAY-{self.id:04d}"

    def to_dict(self):
        return {
            "id": self.id, "voucher_no": self.voucher_no,
            "bill_id": self.bill_id, "bill_no": self.bill.bill_no,
            "supplier_name": self.bill.supplier.name,
            "payment_date": self.payment_date.isoformat(),
            "amount": money(self.amount), "method": self.method,
            "reference": self.reference,
        }

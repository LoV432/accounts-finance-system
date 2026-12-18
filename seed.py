"""Fill the database with sample data for testing and the project demo.

WARNING: this deletes all existing data first.
Run:  python seed.py

Dates are relative to today, so some invoices/bills are always overdue.
"""
from datetime import date, timedelta
from decimal import Decimal

from app import app
from models import (Bill, Customer, Invoice, PaymentMade, PaymentReceived,
                    Supplier, db)

today = date.today()


def days_ago(n):
    return today - timedelta(days=n)


def seed():
    db.drop_all()
    db.create_all()

    # --- Accounts Receivable
    customers = [
        Customer(name="Al-Noor Traders", phone="0300-1234567",
                 email="accounts@alnoor.pk", address="Shah Alam Market, Lahore"),
        Customer(name="Crescent Textiles", phone="0321-7654321",
                 email="finance@crescent.pk", address="Site Area, Karachi"),
        Customer(name="Margalla Tech Solutions", phone="051-2223344",
                 email="billing@margallatech.pk", address="Blue Area, Islamabad"),
        Customer(name="Indus Pharma", phone="042-35761234",
                 address="Gulberg III, Lahore"),
    ]
    db.session.add_all(customers)

    invoices = [
        # customer, issued N days ago, payment terms (days), description, amount
        (0, 60, 30, "Office furniture supply", "185000"),
        (0, 20, 30, "Stationery - monthly order", "42500"),
        (1, 45, 15, "Packaging material", "320000"),
        (1, 10, 30, "Fabric rolls (200 m)", "275000"),
        (2, 50, 30, "Website development - phase 1", "450000"),
        (2, 5, 30, "Annual hosting renewal", "36000"),
        (3, 35, 30, "Lab equipment maintenance", "98000"),
    ]
    invoice_rows = []
    for cust, issued, terms, desc, amount in invoices:
        inv = Invoice(customer=customers[cust], invoice_date=days_ago(issued),
                      due_date=days_ago(issued) + timedelta(days=terms),
                      description=desc, amount=Decimal(amount))
        invoice_rows.append(inv)
    db.session.add_all(invoice_rows)

    db.session.add_all([
        PaymentReceived(invoice=invoice_rows[0], payment_date=days_ago(40),
                        amount=Decimal("100000"), method="Bank Transfer", reference="HBL-55821"),
        PaymentReceived(invoice=invoice_rows[0], payment_date=days_ago(25),
                        amount=Decimal("85000"), method="Cheque", reference="CHQ-001245"),
        PaymentReceived(invoice=invoice_rows[2], payment_date=days_ago(20),
                        amount=Decimal("120000"), method="Bank Transfer", reference="MCB-99310"),
        PaymentReceived(invoice=invoice_rows[4], payment_date=days_ago(15),
                        amount=Decimal("200000"), method="Online", reference="IBFT-77812"),
    ])

    # --- Accounts Payable
    suppliers = [
        Supplier(name="Pak Paper Mills", phone="042-36301122",
                 email="sales@pakpaper.pk", address="Kot Lakhpat, Lahore"),
        Supplier(name="K-Electric", phone="118", address="Karachi"),
        Supplier(name="Rawalpindi Office Rentals", phone="051-5551234",
                 address="Saddar, Rawalpindi"),
        Supplier(name="Faisal Logistics", phone="0333-9988776",
                 email="ops@faisallogistics.pk", address="Faisalabad"),
    ]
    db.session.add_all(suppliers)

    bills = [
        # supplier, supplier's ref, received N days ago, terms, description, amount
        (0, "PPM-2231", 40, 30, "A4 paper - 500 reams", "260000"),
        (1, "KE-0012345", 25, 14, "Electricity bill", "58400"),
        (2, "RENT-NOV", 48, 10, "Office rent - November", "150000"),
        (2, "RENT-DEC", 18, 10, "Office rent - December", "150000"),
        (3, "FL-889", 12, 30, "Goods transport Lahore-Karachi", "75000"),
    ]
    bill_rows = []
    for sup, ref, received, terms, desc, amount in bills:
        bill = Bill(supplier=suppliers[sup], supplier_ref=ref,
                    bill_date=days_ago(received),
                    due_date=days_ago(received) + timedelta(days=terms),
                    description=desc, amount=Decimal(amount))
        bill_rows.append(bill)
    db.session.add_all(bill_rows)

    db.session.add_all([
        PaymentMade(bill=bill_rows[2], payment_date=days_ago(40),
                    amount=Decimal("150000"), method="Cheque", reference="CHQ-778120"),
        PaymentMade(bill=bill_rows[0], payment_date=days_ago(15),
                    amount=Decimal("100000"), method="Bank Transfer", reference="UBL-22018"),
        PaymentMade(bill=bill_rows[1], payment_date=days_ago(15),
                    amount=Decimal("58400"), method="Online", reference="KE-APP"),
    ])

    db.session.commit()
    print("Sample data loaded.")


if __name__ == "__main__":
    with app.app_context():
        seed()

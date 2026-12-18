---
title: "Company Accounts and Finance Management System"
subtitle: "Project Documentation"
---

# 1. Introduction

Every company has to keep track of two kinds of money:

- **Money other people owe the company.** The company sells goods or services to a customer, sends an invoice, and waits for payment. This is called **Accounts Receivable (AR)**.
- **Money the company owes other people.** A supplier delivers goods or a service, sends the company a bill, and the company has to pay it. This is called **Accounts Payable (AP)**.

Many small businesses track this in registers or Excel sheets. That makes it hard to answer simple questions such as *"Which customers are late in paying?"* or *"How much do we owe in total this month?"*.

This project is a web application that records invoices, bills and payments, and answers those questions automatically.

## 1.1 Objectives

1. Record customer invoices and the payments received against them.
2. Record supplier bills and the payments made against them.
3. Automatically work out the balance and status (Paid, Partially Paid, Unpaid, Overdue) of every invoice and bill.
4. Show pending and overdue receivables and payables.
5. Produce customer-wise and supplier-wise balance reports.
6. Prevent common data-entry mistakes, such as paying more than is owed.
7. Allow reports to be exported to Excel and printed or saved as PDF.

## 1.2 Scope

**In scope:** the two core modules from the project brief (Accounts Receivable and Accounts Payable), with a dashboard, customer and supplier records, export and printing.

**Out of scope** (possible future work, see Section 12): user login, tax (GST) calculation, full double-entry bookkeeping (general ledger), multiple currencies, editing or deleting saved records, and emailing invoices.

# 2. Technologies Used

| Layer | Technology | Why it was chosen |
|---|---|---|
| Backend | **Python 3 + Flask** | Simple, readable web framework. A route is just a Python function. |
| Database access | **SQLAlchemy** (ORM) | Tables are written as Python classes. The same code works on PostgreSQL and Oracle. |
| Database | **PostgreSQL** | Free, reliable relational database. Can be switched to Oracle (Section 10). |
| Frontend | **HTML, CSS, jQuery** | jQuery makes AJAX calls and page updates short and easy to read. |
| Page templates | **Jinja2** (comes with Flask) | Lets all pages share one layout (sidebar and header). |

**Key terms:**

- **ORM (Object Relational Mapper):** a library that converts between database rows and Python objects. Instead of writing `INSERT INTO invoices ...`, the code creates an `Invoice(...)` object and SQLAlchemy writes the SQL.
- **API:** a set of URLs that return data (JSON) instead of web pages.
- **AJAX:** the browser fetching data from the server in the background without reloading the page.
- **JSON:** a text format for data, for example `{"name": "Al-Noor Traders", "balance": 42500}`.

# 3. System Architecture

The system follows a **three-tier architecture**:

```
+--------------------+        +----------------------+        +-------------+
|  Browser           |  HTTP  |  Flask server        |  SQL   |  PostgreSQL |
|  HTML + jQuery     | <----> |  app.py (routes)     | <----> |  database   |
|  (Presentation)    |  JSON  |  models.py (ORM)     |        |  (Data)     |
+--------------------+        |  (Business logic)    |        +-------------+
                              +----------------------+
```

1. **Presentation tier (browser):** shows forms and tables, and sends user input to the server.
2. **Business logic tier (Flask):** checks the input, applies the business rules, and calculates balances and statuses.
3. **Data tier (PostgreSQL):** stores customers, suppliers, invoices, bills and payments permanently.

## 3.1 How a page loads

1. The user opens `http://server:5000/invoices`.
2. Flask returns the page layout: the form and an empty table.
3. jQuery calls `GET /api/invoices` in the background.
4. Flask reads the invoices from the database and returns them as JSON.
5. jQuery builds the table rows from the JSON and puts them on the page.

## 3.2 How saving works (example: creating an invoice)

```
User fills form -> clicks "Create Invoice"
   |
   v
jQuery: setupForm() collects the fields -> POST /api/invoices  {"customer_id": "1", "amount": "5000", ...}
   |
   v
Flask: create_invoice()
   - get_record()   -> does customer 1 exist?
   - parse_date()   -> are the dates valid? is the due date after the invoice date?
   - parse_amount() -> is the amount a number above zero?
   - required_text()-> is the description filled in?
   |                         any check fails -> HTTP 400 {"error": "..."} -> red message on page
   v
SQLAlchemy: INSERT INTO invoices (...) VALUES (...)
   |
   v
Flask returns the new invoice as JSON (HTTP 201)
   |
   v
jQuery: green message "Invoice INV-0008 created", clears the form, reloads the table
```

All other forms (customers, suppliers, bills, payments) work the same way.

# 4. Project Structure

```
accounts-finance-system/
|-- app.py              Flask application: page routes, API routes, input checks, reports
|-- models.py           Database tables as Python classes + balance/status logic
|-- config.py           Database connection setting (DATABASE_URL)
|-- seed.py             Deletes all data and loads sample data for demo/testing
|-- requirements.txt    Python packages needed
|-- Dockerfile          Builds the app image (Python + gunicorn web server)
|-- docker-compose.yml  Runs the app + PostgreSQL together in Docker
|-- templates/          HTML pages (Jinja2)
|   |-- base.html             shared layout: sidebar menu, loads jQuery
|   |-- dashboard.html        summary figures
|   |-- customers.html        add/list customers
|   |-- invoices.html         create/list customer invoices
|   |-- payments_received.html record/list payments received
|   |-- receivables.html      pending/overdue invoices
|   |-- customer_balances.html customer balance report
|   |-- suppliers.html, bills.html, payments_made.html,
|   |   payables.html, supplier_balances.html   (same for the payable side)
|-- static/
|   |-- css/style.css   all styling
|   |-- js/app.js       shared jQuery helper functions
|   |-- js/jquery-3.7.1.min.js  jQuery library (stored locally, so no internet is needed)
|-- docs/               this document and screenshots
```

# 5. Database Design

## 5.1 Entity Relationship Diagram

```
+-----------+ 1      * +-----------+ 1      * +--------------------+
| customers |----------| invoices  |----------| payments_received  |
+-----------+          +-----------+          +--------------------+

+-----------+ 1      * +-----------+ 1      * +--------------------+
| suppliers |----------|   bills   |----------|   payments_made    |
+-----------+          +-----------+          +--------------------+
```

- One customer can have **many** invoices. Each invoice belongs to **one** customer.
- One invoice can have **many** payments, because customers can pay in instalments. Each payment is for **one** invoice.
- The payable side has exactly the same structure.

## 5.2 Tables (Data Dictionary)

**customers** (same structure for **suppliers**)

| Column | Type | Constraint | Description |
|---|---|---|---|
| id | INTEGER | Primary key, auto-generated | Unique number |
| name | VARCHAR(100) | NOT NULL | Company or person name |
| phone | VARCHAR(20) | | Contact number |
| email | VARCHAR(100) | | Email address |
| address | VARCHAR(200) | | Address |

**invoices**

| Column | Type | Constraint | Description |
|---|---|---|---|
| id | INTEGER | Primary key, auto-generated | Also used to make the invoice number (INV-0001) |
| customer_id | INTEGER | Foreign key -> customers.id, NOT NULL | Who the invoice is for |
| invoice_date | DATE | NOT NULL | Date of the invoice |
| due_date | DATE | NOT NULL | Last date to pay |
| description | VARCHAR(200) | NOT NULL | What was sold |
| amount | NUMERIC(12,2) | NOT NULL | Invoice total in rupees |

**bills**: same as invoices, with `supplier_id` (foreign key to suppliers.id), `bill_date`, and an extra column `supplier_ref` VARCHAR(50) that holds the bill number printed on the supplier's own bill.

**payments_received**

| Column | Type | Constraint | Description |
|---|---|---|---|
| id | INTEGER | Primary key, auto-generated | Used to make the receipt number (RCV-0001) |
| invoice_id | INTEGER | Foreign key -> invoices.id, NOT NULL | Which invoice is being paid |
| payment_date | DATE | NOT NULL | Date received |
| amount | NUMERIC(12,2) | NOT NULL | Amount received |
| method | VARCHAR(20) | NOT NULL | Cash, Bank Transfer, Cheque or Online |
| reference | VARCHAR(50) | | Cheque or transaction number |

**payments_made**: same as payments_received, with `bill_id` (foreign key to bills.id). Voucher numbers look like PAY-0001.

## 5.3 Design decisions

1. **Balance and status are not stored. They are calculated.**
   The balance of an invoice is always `amount - sum of its payments`. If the balance were stored in a column, it could disagree with the payments, for example after a mistake or a crash halfway through saving. Calculating it every time means it is always correct. This also follows database normalisation: no value is stored that can be derived from other data.

2. **Money uses NUMERIC(12,2), not FLOAT.**
   Floating-point numbers cannot store most decimals exactly (in Python, `0.1 + 0.2` gives `0.30000000000000004`). NUMERIC stores exact values with 2 decimal places, which is the standard for financial data.

3. **Document numbers come from the id.**
   INV-0001, BILL-0001, RCV-0001 and PAY-0001 are made from the row's id. The database guarantees ids are unique, so the numbers are unique too, and no extra column is needed.

4. **Foreign keys** make it impossible to save an invoice for a customer that does not exist, or a payment for an invoice that does not exist.

# 6. Modules and Features

## 6.1 Dashboard

![Dashboard](screenshots/01-dashboard.png)

Shows, at a glance:

- the total receivable (what customers owe) and how much of it is overdue
- the total payable (what the company owes) and how much of it is overdue
- the **net position** (receivable minus payable)
- the five most overdue invoices and the five most overdue bills

## 6.2 Accounts Receivable

### Customers

![Customers](screenshots/02-customers.png)

Add a customer with a name (required), phone, email and address. All customers are listed below the form.

### Create customer invoice

![Customer invoices](screenshots/03-invoices.png)

Choose a customer, then enter the invoice date, due date (filled in automatically as 30 days later, but it can be changed), amount and description. The invoice number is generated automatically. The table shows every invoice with its amount received, balance and status. Invoices that still have a balance have a **Receive** button that opens the payment form with that invoice already selected.

### Record payment received

![Payments received](screenshots/04-payments-received.png)

The invoice dropdown lists only invoices that still have a balance. Picking one fills in the remaining balance as the amount, which can be lowered for a part-payment. Choose the method and optionally enter a cheque or transaction reference. A receipt number is generated. The payment history is listed below.

### Pending / overdue receivables

![Pending receivables](screenshots/05-pending-receivables.png)

Lists every invoice that is not fully paid, with the oldest due date first so the most urgent are at the top. The **Overdue Only** button shows just the invoices past their due date, and how many days late each one is. The total balance is shown at the bottom.

### Customer balance report

![Customer balances](screenshots/06-customer-balances.png)

One row per customer: number of invoices, total invoiced, total received, balance due and overdue amount, with a grand total row.

## 6.3 Accounts Payable

This module mirrors Accounts Receivable.

| Receivable | Payable |
|---|---|
| Customers | Suppliers |
| Customer invoice | Supplier bill |
| Payment received (receipt RCV-) | Payment made (voucher PAY-) |
| Pending / overdue receivables | Pending payables |
| Customer balance report | Supplier balance report |

![Supplier bills](screenshots/07-bills.png)

A supplier bill also stores the **supplier's reference**, which is the number printed on the supplier's own bill. This makes it easy to match the record with the paper bill.

![Payments made](screenshots/08-payments-made.png)

![Pending payables](screenshots/09-pending-payables.png)

![Supplier balances](screenshots/10-supplier-balances.png)

## 6.4 Export and Print

- **Export CSV:** every list, payment history, pending list and balance report has this button. It downloads the table as a `.csv` file that opens in Excel. Amounts are saved as plain numbers (`150000.00`), so Excel can total them. The file name includes the date, for example `customer-balances-2026-12-18.csv`.
- **Print / PDF:** the pending lists and balance reports can be printed. The print layout hides the menu and buttons. Choosing "Save as PDF" in the print window creates a PDF.

# 7. Business Rules

## 7.1 Status of an invoice or bill

Calculated in this order:

| Condition | Status |
|---|---|
| Balance is 0 | **Paid** |
| Balance > 0 and today is after the due date | **Overdue** |
| Some amount paid, not yet due | **Partially Paid** |
| Nothing paid, not yet due | **Unpaid** |

```
balance       = amount - (sum of all payments)
is_overdue    = balance > 0 AND due_date < today
days_overdue  = today - due_date   (only when overdue)
```

Because these are calculated every time, an invoice becomes "Overdue" on its own when the due date passes. Nobody has to update it.

## 7.2 Validation rules

Every rule is checked **on the server** (in `app.py`), even if the browser also checks it. A user can bypass browser checks, but not server checks.

| Rule | Error message shown |
|---|---|
| Name and description are required | "Customer name is required." |
| Amount must be a number above zero | "Amount must be greater than zero." |
| Due date cannot be before the invoice/bill date | "Due date cannot be before the invoice date." |
| Customer, supplier, invoice or bill must exist | "Select a valid customer." |
| A payment cannot be more than the balance due | "Amount is more than the balance due on INV-0002 (Rs 42,500.00)." |
| A fully paid invoice/bill cannot be paid again | "INV-0001 is already fully paid." |
| The payment date cannot be before the invoice/bill date | "Payment date cannot be before the invoice date." |
| The payment method must be one from the list | "Select a valid payment method." |

![Validation error example](screenshots/11-validation-error.png)

# 8. Code Explanation

## 8.1 models.py: the database tables

Each class is one table:

```python
class Invoice(OpenBalanceMixin, db.Model):
    __tablename__ = "invoices"
    id = db.Column(db.Integer, db.Identity(), primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    ...
    customer = db.relationship("Customer", back_populates="invoices")
    payments = db.relationship("PaymentReceived", back_populates="invoice")
```

- `db.Column` defines a column. `db.ForeignKey` links it to another table.
- `db.relationship` is not a column. It lets the code follow links, for example `invoice.customer.name` or `invoice.payments`.
- `OpenBalanceMixin` is a class shared by `Invoice` and `Bill` that contains the balance and status logic, so it is written only once:

```python
class OpenBalanceMixin:
    @property
    def paid_amount(self):
        return sum((p.amount for p in self.payments), ZERO)

    @property
    def balance(self):
        return self.amount - self.paid_amount
```

- `to_dict()` converts an object into a dictionary so Flask can send it as JSON.

## 8.2 app.py: routes and logic

There are two kinds of routes:

```python
@app.get("/invoices")            # page route: returns HTML
def invoices_page():
    return render_template("invoices.html")

@app.get("/api/invoices")        # API route: returns JSON
def list_invoices():
    invoices = Invoice.query.order_by(Invoice.invoice_date.desc()).all()
    return jsonify([i.to_dict() for i in invoices])
```

Validation uses a custom exception. Any check that fails raises `BadInput`, and one error handler turns it into an HTTP 400 response:

```python
class BadInput(Exception): ...

@app.errorhandler(BadInput)
def handle_bad_input(error):
    return jsonify(error=str(error)), 400
```

`balance_report()` builds both the customer and the supplier balance reports. It receives the list of parties plus a function that returns each party's documents (`lambda c: c.invoices` or `lambda s: s.bills`).

## 8.3 static/js/app.js: shared frontend helpers

| Function | Purpose |
|---|---|
| `money(150000)` | Formats as "Rs 150,000.00" |
| `today()`, `addDays()` | Dates in the format date inputs need (YYYY-MM-DD) |
| `esc(text)` | Escapes HTML in user-typed text, so a name like `<script>` cannot run (prevents XSS) |
| `apiPost(url, data)` | Sends JSON to the server with jQuery `$.ajax` |
| `setupForm(form, url, onSuccess)` | Connects a form: submit -> POST -> green or red message |
| `fillTable(tbody, items, rowHtml)` | Fills a table, or shows "No data" if the list is empty |
| `exportTableToCsv(table, name)` | Downloads a table as a CSV file |

## 8.4 templates: the pages

`base.html` holds the layout. Every other page extends it and fills in three blocks: `title`, `content` (the form and table) and `scripts` (that page's jQuery code). A typical page script:

```javascript
function loadInvoices() {
  $.getJSON("/api/invoices", function (invoices) {       // 1. fetch data
    fillTable($("#invoice-rows"), invoices, (i) => `      // 2. build rows
      <tr><td>${i.invoice_no}</td><td>${esc(i.customer_name)}</td> ... </tr>`);
  });
}

setupForm($("#invoice-form"), "/api/invoices", function (invoice, $msg) {
  showMessage($msg, `Invoice ${invoice.invoice_no} created`, "success");
  loadInvoices();                                        // 3. refresh after saving
});

loadInvoices();                                          // run when page opens
```

# 9. API Reference

| Method | URL | Description |
|---|---|---|
| GET | `/api/customers` | List customers |
| POST | `/api/customers` | Add a customer |
| GET | `/api/invoices` (optional `?status=open` or `?status=overdue`) | List invoices |
| POST | `/api/invoices` | Create an invoice |
| GET | `/api/payments-received` | List payments received |
| POST | `/api/payments-received` | Record a payment received |
| GET | `/api/reports/customer-balances` | Customer balance report |
| GET | `/api/suppliers` | List suppliers |
| POST | `/api/suppliers` | Add a supplier |
| GET | `/api/bills` (optional `?status=open` or `?status=overdue`) | List bills |
| POST | `/api/bills` | Create a bill |
| GET | `/api/payments-made` | List payments made |
| POST | `/api/payments-made` | Record a payment made |
| GET | `/api/reports/supplier-balances` | Supplier balance report |
| GET | `/api/dashboard` | Dashboard figures |

**Example: create an invoice**

Request: `POST /api/invoices`

```json
{"customer_id": 1, "invoice_date": "2026-12-18", "due_date": "2027-01-17",
 "description": "Office furniture", "amount": "1000.50"}
```

Response `201 Created`:

```json
{"id": 8, "invoice_no": "INV-0008", "customer_name": "Al-Noor Traders",
 "amount": 1000.5, "paid": 0.0, "balance": 1000.5, "status": "Unpaid",
 "invoice_date": "2026-12-18", "due_date": "2027-01-17", "days_overdue": 0, ...}
```

Error response `400 Bad Request`:

```json
{"error": "Due date cannot be before the invoice date."}
```

# 10. Installation and Running

## 10.1 With Docker (easiest)

Only Docker Desktop is needed. Python and PostgreSQL run inside containers:

```
docker compose up -d --build              (start the app and the database)
docker compose exec app python seed.py    (optional: load sample data - deletes existing data!)
```

Open `http://localhost:5000`. `docker compose down` stops everything and keeps the data. `docker compose down -v` also deletes the data.

How it works:

- `Dockerfile` builds an image with Python, the required packages and the project code. Inside it, the app runs with **gunicorn**, a production web server, instead of Flask's development server.
- `docker-compose.yml` starts two containers: `db` (PostgreSQL) and `app`. The app waits until the database is ready, then connects to it using the hostname `db`.
- The database files are kept in a Docker volume (`pgdata`), so the data survives restarts.

## 10.2 Without Docker

**Requirements:** Python 3.10 or newer, and PostgreSQL.

1. Install Python from python.org. Tick **"Add Python to PATH"**.
2. Install PostgreSQL from postgresql.org. It includes pgAdmin.
3. Open **SQL Shell (psql)** as the `postgres` user and run:
   ```sql
   CREATE USER finance WITH PASSWORD 'finance';
   CREATE DATABASE finance OWNER finance;
   ```
4. In the project folder:
   ```
   python -m venv .venv
   .venv\Scripts\activate          (Windows)   |   source .venv/bin/activate   (Linux/Mac)
   pip install -r requirements.txt
   python seed.py                  (loads sample data - deletes existing data!)
   python app.py
   ```
5. Open `http://127.0.0.1:5000`. Other devices on the same network can use `http://<this-PC's-IP>:5000`.

The tables are created automatically when the app starts. No SQL script needs to be run.

**Using a different database user or password:** set the `DATABASE_URL` environment variable, for example
`set DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/finance`

## 10.3 Switching to Oracle

All database access goes through SQLAlchemy, and the models follow rules that work on both databases:

- every text column has a length (Oracle needs one)
- money uses NUMERIC
- ids use `Identity()`
- no Oracle reserved words such as `date` or `number` are used as column names

To switch:

1. Install Oracle Database 23ai Free.
2. As SYSTEM, connected to `FREEPDB1`:
   ```sql
   CREATE USER finance IDENTIFIED BY finance QUOTA UNLIMITED ON USERS;
   GRANT CREATE SESSION, CREATE TABLE, CREATE SEQUENCE TO finance;
   ```
3. `pip install oracledb`
4. `set DATABASE_URL=oracle+oracledb://finance:finance@localhost:1521/?service_name=FREEPDB1`
5. `python seed.py`, then `python app.py`

No Python, HTML or JavaScript code changes.

# 11. Testing

The following test cases were run against the API and the pages, using the sample data.

| # | Test | Input | Expected result | Result |
|---|---|---|---|---|
| 1 | All 11 pages open | Visit each page | HTTP 200, no JavaScript errors | Pass |
| 2 | Add customer with empty name | name = "  " | Error "Customer name is required." | Pass |
| 3 | Invoice for a customer that doesn't exist | customer_id = 999 | Error "Select a valid customer." | Pass |
| 4 | Due date before invoice date | 10 Dec invoice, 1 Dec due | Error about the due date | Pass |
| 5 | Negative amount | amount = -5 | Error "Amount must be greater than zero." | Pass |
| 6 | Text in number and date fields | customer_id = "abc", date = "bad" | Error, nothing saved | Pass |
| 7 | Overpayment | Pay Rs 999,999 on a Rs 42,500 balance | Error showing the balance due | Pass |
| 8 | Pay a fully paid invoice | INV-0001 (Paid) | Error "already fully paid" | Pass |
| 9 | Invalid payment method | method = "Bitcoin" | Error "Select a valid payment method." | Pass |
| 10 | Create invoice | Rs 1,000.50 | Saved as INV-0008, status Unpaid | Pass |
| 11 | Part payment | Pay Rs 400.25 | Status becomes Partially Paid, balance Rs 600.25 | Pass |
| 12 | Final payment | Pay the remaining Rs 600.25 | Status becomes Paid, balance 0 | Pass |
| 13 | Same flow for bills | Create bill, pay in full | BILL-0006 Unpaid, then Paid | Pass |
| 14 | Overdue detection | Sample invoice due 30 days ago | Status Overdue, days overdue 30 | Pass |
| 15 | Report totals | Customer balance report | Grand totals equal the sum of the rows and match the dashboard | Pass |
| 16 | CSV export | Click Export on all 10 tables | File downloads; amounts are plain numbers; columns line up | Pass |

# 12. Limitations and Future Enhancements

| Limitation | Possible enhancement |
|---|---|
| No login. Anyone on the network can use it. | User accounts with roles (Admin, Accountant, Viewer) |
| Saved records cannot be edited or deleted | Edit/cancel with an audit log of who changed what |
| Invoices have one amount, not line items | Line items (product, quantity, rate) with GST calculation |
| Single currency (PKR) | Multiple currencies with exchange rates |
| Not full double-entry accounting | General ledger, trial balance, profit and loss statement |
| CSV export only | Real Excel (.xlsx) and PDF invoice generation |
| No reminders | Email/SMS reminders for overdue invoices |
| Balances calculated in Python | For very large data, calculate with SQL `SUM()` / `GROUP BY` |

# 13. Viva Questions and Answers

**Q: What is the difference between Accounts Receivable and Accounts Payable?**
Receivable is money customers owe us, for sales we invoiced. Payable is money we owe suppliers, for bills we received.

**Q: Why didn't you store the balance in the invoices table?**
The balance can always be calculated from the amount and the payments. Storing it would duplicate data, and the stored value could become wrong. Calculating it every time keeps it correct, and this follows normalisation.

**Q: Why NUMERIC and not FLOAT for money?**
FLOAT cannot store decimals like 0.1 exactly, so totals pick up rounding errors. NUMERIC(12,2) stores exact values with 2 decimal places.

**Q: What is an ORM and why did you use one?**
An Object Relational Mapper lets us work with database rows as Python objects instead of writing SQL by hand. We used SQLAlchemy so the same code works on both PostgreSQL and Oracle.

**Q: What SQL does SQLAlchemy actually run?**
For example, `Customer.query.order_by(Customer.name).all()` runs `SELECT id, name, phone, email, address FROM customers ORDER BY name`. `db.session.add(invoice)` followed by `db.session.commit()` runs `INSERT INTO invoices (...) VALUES (...)` and then `COMMIT`.

**Q: What relationships exist between the tables?**
One-to-many. Customer to invoices, invoice to payments received, supplier to bills, and bill to payments made. They are enforced with foreign keys.

**Q: How do you stop someone from paying more than the balance?**
The server checks `amount > invoice.balance` before saving and returns an error. The browser form also fills in the balance as the default amount, but the server check is the one that really matters, because browser checks can be bypassed.

**Q: How does an invoice become "Overdue"?**
Status is calculated whenever it is requested: if the balance is above zero and the due date is earlier than today, it is Overdue. No scheduled job is needed.

**Q: What is AJAX and where do you use it?**
The browser fetches data from the server in the background without reloading the page. All tables load through `$.getJSON(...)`, and all forms save through `$.ajax` POST requests.

**Q: What is the purpose of `esc()` in the JavaScript?**
It escapes HTML characters in user-entered text. If someone enters a customer name like `<script>...</script>`, it is shown as plain text instead of running. This prevents Cross-Site Scripting (XSS).

**Q: What HTTP status codes does the API use?**
200 OK for reading data, 201 Created after saving, and 400 Bad Request for invalid input.

**Q: How are invoice numbers generated?**
From the auto-generated primary key: id 7 becomes INV-0007. The database guarantees the id is unique.

**Q: Why use jQuery?**
It shortens AJAX calls (`$.getJSON`), DOM updates (`$("#id").text(...)`) and event handling (`.on("submit", ...)`), which keeps the frontend code short and readable.

# Company Accounts and Finance Management System

A web app for tracking money a company is owed (**Accounts Receivable**) and money it owes (**Accounts Payable**).

**Tech stack:** Python (Flask) backend · jQuery frontend · PostgreSQL database through SQLAlchemy, so it can be switched to Oracle later.

**Full documentation** (architecture, database design, screenshots, test cases, viva Q&A): [docs/PROJECT_DOCUMENTATION.md](docs/PROJECT_DOCUMENTATION.md). A Word version is in `docs/PROJECT_DOCUMENTATION.docx`.

## Features

| Module | Feature | Page |
|---|---|---|
| Accounts Receivable | Create customer invoice | Customer Invoices |
| | Record payment received | Payments Received |
| | Pending / overdue receivables | Pending / Overdue |
| | Customer balance report | Customer Balances |
| Accounts Payable | Create supplier bill | Supplier Bills |
| | Record payment made | Payments Made |
| | Pending payables | Pending Payables |
| | Supplier balance report | Supplier Balances |
| Extra | Dashboard with totals and most overdue items | Dashboard |
| | Customer and supplier records | Customers, Suppliers |
| | Export to CSV (opens in Excel) | Every list, history, pending list and report |
| | Print / save as PDF | Pending lists and balance reports |

Business rules enforced by the backend:
- An invoice or bill must have an amount above zero, and its due date cannot be before its own date.
- A payment cannot be more than the balance still due, so nothing can be overpaid.
- A payment date cannot be before the invoice or bill date.
- Status is calculated from the payments and is never typed in by hand:
  - **Paid**: balance is 0
  - **Overdue**: balance above 0 and the due date has passed
  - **Partially Paid**: some payment made, not yet due
  - **Unpaid**: no payment made, not yet due

## Project structure

```
app.py            Flask app: page routes + JSON API + validation
models.py         Database tables (SQLAlchemy models)
config.py         Database connection setting
seed.py           Loads sample data for testing / demo
templates/        HTML pages (Jinja templates, one per screen)
static/js/app.js  Shared jQuery helpers (AJAX, formatting, tables)
static/css/       Styles
Dockerfile        Builds the app image (Python + gunicorn)
docker-compose.yml Runs the app + PostgreSQL together
```

How a page works: the browser loads an HTML page, then jQuery calls the `/api/...` endpoints to fetch or save data as JSON and updates the table without reloading the page.

## Database design

```
customers 1──* invoices 1──* payments_received
suppliers 1──* bills    1──* payments_made
```

| Table | Main columns |
|---|---|
| customers / suppliers | id, name, phone, email, address |
| invoices | id, customer_id (FK), invoice_date, due_date, description, amount |
| bills | id, supplier_id (FK), supplier_ref, bill_date, due_date, description, amount |
| payments_received | id, invoice_id (FK), payment_date, amount, method, reference |
| payments_made | id, bill_id (FK), payment_date, amount, method, reference |

Paid amount, balance and status are **not stored**. They are calculated from the payment rows, so they can never disagree with the payments.
Document numbers (INV-0001, BILL-0001, RCV-0001, PAY-0001) are generated from the id.

## Run with Docker (easiest)

Needs only [Docker Desktop](https://www.docker.com/products/docker-desktop/). Python and PostgreSQL run inside containers.

```
docker compose up -d --build              # start the app + database
docker compose exec app python seed.py    # optional: load sample data (deletes existing data)
```

Open http://localhost:5000

| Command | What it does |
|---|---|
| `docker compose logs -f app` | Show the app's log |
| `docker compose down` | Stop everything (data is kept) |
| `docker compose down -v` | Stop and **delete all data** |
| `docker compose up -d --build` | Restart after changing the code |

If port 5000 or 5432 is already in use: `APP_PORT=8080 DB_PORT=5433 docker compose up -d` (PowerShell: `$env:APP_PORT=8080; $env:DB_PORT=5433; docker compose up -d`).

In Docker the app runs with **gunicorn** (a production web server) instead of Flask's development server.

## Setup without Docker (Windows)

1. Install **Python 3.10+** from python.org. Tick "Add Python to PATH".
2. Install **PostgreSQL** from postgresql.org. It comes with pgAdmin. Remember the password you set for the `postgres` user.
3. Open **SQL Shell (psql)** or the pgAdmin Query Tool, log in as `postgres`, and run:
   ```sql
   CREATE USER finance WITH PASSWORD 'finance';
   CREATE DATABASE finance OWNER finance;
   ```
4. In the project folder, open a terminal and run:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   python seed.py
   python app.py
   ```
5. Open http://127.0.0.1:5000

`python seed.py` **deletes all data** and loads sample customers, suppliers, invoices and bills. Run it again any time to reset the demo.

**Docker for the database only** (instead of steps 2–3): `docker compose up -d db`

**Different username, password or port?** Set `DATABASE_URL` before running:
```
set DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/finance       (cmd)
$env:DATABASE_URL="postgresql+psycopg://USER:PASSWORD@localhost:5432/finance"    (PowerShell)
```

## Switching to Oracle

The code uses SQLAlchemy and avoids database-specific SQL, so no Python code needs to change.

1. Install Oracle Database 23ai Free, either natively or with `docker run -d -p 1521:1521 -e ORACLE_PASSWORD=oracle gvenzl/oracle-free:slim`.
2. Create the user (as SYSTEM, connected to the `FREEPDB1` database):
   ```sql
   CREATE USER finance IDENTIFIED BY finance QUOTA UNLIMITED ON USERS;
   GRANT CREATE SESSION, CREATE TABLE, CREATE SEQUENCE TO finance;
   ```
3. `pip install oracledb`
4. Set the connection:
   ```
   set DATABASE_URL=oracle+oracledb://finance:finance@localhost:1521/?service_name=FREEPDB1
   ```
5. `python seed.py` then `python app.py`

Rules followed in `models.py` to keep this working: every text column has a length, money uses `Numeric(12,2)`, ids use `Identity()`, no reserved words such as `date` or `number` are used as column names, and empty text is stored as NULL.

## API endpoints

| Method | URL | Purpose |
|---|---|---|
| GET / POST | `/api/customers`, `/api/suppliers` | List / add |
| GET / POST | `/api/invoices`, `/api/bills` | List (`?status=all\|open\|overdue`) / create |
| GET / POST | `/api/payments-received`, `/api/payments-made` | List / record payment |
| GET | `/api/reports/customer-balances`, `/api/reports/supplier-balances` | Balance reports |
| GET | `/api/dashboard` | Dashboard totals |

Invalid input returns HTTP 400 with `{"error": "message"}`, which the page shows in red above the form.

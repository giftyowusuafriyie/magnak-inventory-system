# Mag-NAK Mini Mart — Inventory & Stock Management System

A lightweight, full-stack inventory and stock-movement dashboard built with **Python (Flask)**, **SQLite**, and vanilla **HTML/CSS/JavaScript** for tracking mini-mart products, restocks (`IN`), sales (`OUT`), low-stock thresholds, and audit history.

## Features (v1.0 MVP)

- **Real-Time Stock Dashboard:** Displays SKUs, product names, categories, unit prices (GH₵), on-hand quantities, minimum stock levels, and low-stock alert badges.
- **Stock-In / Stock-Out Transactions:** Atomic `POST /api/stock-movement` endpoint that validates quantities, prevents overselling (`OUT` above available stock), logs historical unit prices, and updates product balances.
- **Recent Stock Movements Ledger:** Live `GET /api/stock-movements` feed joining products, movement types, quantities, timestamps, notes, and recording users.
- **Idempotent Seeding:** Automatically initializes SQLite tables and starter seed records (`users`, `categories`, `suppliers`, and products) on first run.

## Tech Stack

- **Backend & API:** Flask, Werkzeug (`generate_password_hash`)
- **Database:** SQLite (`sqlite3` with parameterized queries)
- **Frontend:** Server-rendered Jinja2 template (`templates/index.html`), Fetch API, CSS (`static/style.css`)

## Database Schema

The persistence layer centers on five relational tables:

- `users` — Store accounts, password hashes, and roles (`Admin`, `Staff`).
- `categories` — Product groupings (e.g., Cleaning Supplies, Beverages, Pantry & Snacks).
- `suppliers` — Vendor contact details and supply sources.
- `products` — SKUs, pricing, current `quantity_in_stock`, and `min_stock_level` thresholds.
- `stock_movements` — Immutable ledger of `IN`/`OUT` events, `unit_price_at_time`, notes, and timestamps.

## Project Structure

```text
magnak-inventory-system/
├── app.py
├── database.py
├── requirements.txt
├── .gitignore
├── static/
│   └── style.css
└── templates/
    └── index.html

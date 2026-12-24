import os
from flask import Flask, jsonify, render_template, request
from werkzeug.security import generate_password_hash
from database import get_connection, init_db

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-me")


def seed_sample_data() -> None:
    """Insert starter Mag-NAK Mini Mart records once if the database is empty."""
    with get_connection() as conn:
        user_count = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
        if user_count > 0:
            return

        conn.executemany(
            """
            INSERT INTO users (full_name, email, password_hash, role)
            VALUES (?, ?, ?, ?)
            """,
            [
                ("Store Manager", "admin@magnak.local", generate_password_hash("Admin123!"), "Admin"),
                ("Sales Associate", "staff@magnak.local", generate_password_hash("Staff123!"), "Staff"),
            ],
        )

        conn.executemany(
            "INSERT INTO categories (name, description) VALUES (?, ?)",
            [
                ("Cleaning Supplies", "Bleach disinfectants, detergents, and surface cleaners"),
                ("Beverages", "Bottled water, juices, and soft drinks"),
                ("Pantry & Snacks", "Canned goods, biscuits, and dry staples"),
            ],
        )

        conn.executemany(
            "INSERT INTO suppliers (name, contact_person, phone, email) VALUES (?, ?, ?, ?)",
            [
                ("Magnak Investment & Trading", "Kwame Mensah", "0240000000", "orders@magnak.local"),
                ("Accra Beverage Hub", "Ama Boateng", "0200000000", "supply@accrabev.local"),
            ],
        )

        conn.executemany(
            """
            INSERT INTO products (sku, name, category_id, supplier_id, unit_price, quantity_in_stock, min_stock_level)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                ("MAG-BL-500", "Magmorzone Bleach Disinfectant (500ml)", 1, 1, 18.00, 24, 8),
                ("MAG-BL-1L", "Magmorzone Bleach Disinfectant (1L)", 1, 1, 32.00, 6, 8),
                ("BEV-WTR-750", "Spring Bottled Water (750ml)", 2, 2, 5.00, 40, 15),
            ],
        )
        conn.commit()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/health")
def health():
    with get_connection() as conn:
        products = conn.execute(
            """
            SELECT p.product_id, p.sku, p.name, c.name AS category,
                   p.unit_price, p.quantity_in_stock, p.min_stock_level,
                   (p.quantity_in_stock <= p.min_stock_level) AS low_stock
            FROM products p
            JOIN categories c ON p.category_id = c.category_id
            ORDER BY p.name
            """
        ).fetchall()
    return jsonify({"status": "ok", "products": [dict(row) for row in products]})


@app.route("/api/stock-movement", methods=["POST"])
def record_stock_movement():
    data = request.get_json(silent=True) or {}
    product_id = data.get("product_id")
    movement_type = (data.get("movement_type") or "").upper()
    notes = (data.get("notes") or "").strip()

    try:
        quantity = int(data.get("quantity", 0))
        user_id = int(data.get("user_id", 2))  # Defaults to seeded Staff user for v1.0 MVP
    except (TypeError, ValueError):
        return jsonify({"error": "Quantity and user_id must be valid integers."}), 400

    if movement_type not in ("IN", "OUT") or quantity <= 0:
        return jsonify({"error": "movement_type must be IN or OUT and quantity > 0."}), 400

    with get_connection() as conn:
        product = conn.execute(
            "SELECT product_id, unit_price, quantity_in_stock, min_stock_level FROM products WHERE product_id = ?",
            (product_id,),
        ).fetchone()
        if not product:
            return jsonify({"error": "Product not found."}), 404

        current_qty = product["quantity_in_stock"]
        if movement_type == "OUT" and current_qty < quantity:
            return jsonify({"error": f"Insufficient stock (only {current_qty} available)."}), 400

        new_qty = current_qty + quantity if movement_type == "IN" else current_qty - quantity

        conn.execute(
            """
            INSERT INTO stock_movements (product_id, user_id, movement_type, quantity, unit_price_at_time, notes)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (product_id, user_id, movement_type, quantity, product["unit_price"], notes),
        )
        conn.execute(
            """
            UPDATE products
            SET quantity_in_stock = ?, updated_at = CURRENT_TIMESTAMP
            WHERE product_id = ?
            """,
            (new_qty, product_id),
        )
        conn.commit()

    return jsonify({
        "status": "ok",
        "new_quantity": new_qty,
        "low_stock_alert": new_qty <= product["min_stock_level"],
    })


@app.route("/api/stock-movements")
def list_stock_movements():
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT m.movement_id, p.sku, p.name AS product_name,
                   m.movement_type, m.quantity, m.unit_price_at_time,
                   m.notes, m.created_at, u.full_name AS recorded_by
            FROM stock_movements m
            JOIN products p ON m.product_id = p.product_id
            JOIN users u ON m.user_id = u.user_id
            ORDER BY m.movement_id DESC
            LIMIT 15
            """
        ).fetchall()
    return jsonify({"movements": [dict(row) for row in rows]})


@app.get("/api/suppliers")
def list_suppliers():
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM suppliers ORDER BY name ASC").fetchall()
    return jsonify({"suppliers": [dict(r) for r in rows]}), 200


@app.post("/api/suppliers")
def create_supplier():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Supplier name is required"}), 400

    contact_person = (data.get("contact_person") or "").strip() or None
    phone = (data.get("phone") or data.get("contact") or "").strip() or None
    email = (data.get("email") or "").strip() or None

    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO suppliers (name, contact_person, phone, email)
            VALUES (?, ?, ?, ?)
            """,
            (name, contact_person, phone, email),
        )
        supplier_id = cur.lastrowid
        row = conn.execute(
            "SELECT * FROM suppliers WHERE supplier_id = ?",
            (supplier_id,),
        ).fetchone()
        conn.commit()
    return jsonify({"supplier": dict(row)}), 201


@app.put("/api/suppliers/<int:supplier_id>")
def update_supplier(supplier_id):
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Supplier name is required"}), 400

    with get_connection() as conn:
        existing = conn.execute(
            "SELECT * FROM suppliers WHERE supplier_id = ?",
            (supplier_id,),
        ).fetchone()
        if not existing:
            return jsonify({"error": "Supplier not found"}), 404

        current = dict(existing)
        contact_person = (
            (data.get("contact_person") if "contact_person" in data else current.get("contact_person")) or ""
        ).strip() or None
        phone = (
            (data.get("phone") if "phone" in data else current.get("phone")) or ""
        ).strip() or None
        email = (
            (data.get("email") if "email" in data else current.get("email")) or ""
        ).strip() or None

        conn.execute(
            """
            UPDATE suppliers
            SET name = ?, contact_person = ?, phone = ?, email = ?
            WHERE supplier_id = ?
            """,
            (name, contact_person, phone, email, supplier_id),
        )
        row = conn.execute(
            "SELECT * FROM suppliers WHERE supplier_id = ?",
            (supplier_id,),
        ).fetchone()
        conn.commit()
    return jsonify({"supplier": dict(row)}), 200


@app.delete("/api/suppliers/<int:supplier_id>")
def delete_supplier(supplier_id):
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT supplier_id FROM suppliers WHERE supplier_id = ?",
            (supplier_id,),
        ).fetchone()
        if not existing:
            return jsonify({"error": "Supplier not found"}), 404

        linked = conn.execute(
            "SELECT COUNT(*) AS cnt FROM products WHERE supplier_id = ?",
            (supplier_id,),
        ).fetchone()
        if linked["cnt"] > 0:
            return jsonify({"error": "Cannot delete supplier with linked products"}), 409

        conn.execute("DELETE FROM suppliers WHERE supplier_id = ?", (supplier_id,))
        conn.commit()
    return jsonify({"deleted": supplier_id}), 200


if __name__ == "__main__":
    init_db()
    seed_sample_data()
    app.run(debug=True)

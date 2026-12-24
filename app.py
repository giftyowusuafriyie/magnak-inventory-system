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


@app.get("/api/products")
def list_products():
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT p.product_id, p.sku, p.name,
                   p.category_id, c.name AS category_name,
                   p.supplier_id, s.name AS supplier_name,
                   p.unit_price, p.quantity_in_stock, p.min_stock_level,
                   p.updated_at,
                   (p.quantity_in_stock <= p.min_stock_level) AS low_stock
            FROM products p
            JOIN categories c ON p.category_id = c.category_id
            LEFT JOIN suppliers s ON p.supplier_id = s.supplier_id
            ORDER BY p.name ASC
            """
        ).fetchall()
    return jsonify({"products": [dict(r) for r in rows]}), 200


@app.post("/api/products")
def create_product():
    data = request.get_json(silent=True) or {}
    sku = (data.get("sku") or "").strip()
    name = (data.get("name") or "").strip()
    if not sku or not name:
        return jsonify({"error": "SKU and product name are required"}), 400

    try:
        category_id = int(data.get("category_id"))
        supplier_id_raw = data.get("supplier_id")
        supplier_id = int(supplier_id_raw) if supplier_id_raw is not None else None
        unit_price = float(data.get("unit_price"))
        quantity_in_stock = int(data.get("quantity_in_stock", 0))
        min_stock_level = int(data.get("min_stock_level", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid numeric fields in product payload"}), 400

    if unit_price < 0 or quantity_in_stock < 0 or min_stock_level < 0:
        return jsonify({"error": "Prices and stock quantities must be non-negative"}), 400

    with get_connection() as conn:
        cat = conn.execute(
            "SELECT category_id FROM categories WHERE category_id = ?",
            (category_id,),
        ).fetchone()
        if not cat:
            return jsonify({"error": "Category not found"}), 400

        if supplier_id is not None:
            sup = conn.execute(
                "SELECT supplier_id FROM suppliers WHERE supplier_id = ?",
                (supplier_id,),
            ).fetchone()
            if not sup:
                return jsonify({"error": "Supplier not found"}), 400

        existing_sku = conn.execute(
            "SELECT product_id FROM products WHERE sku = ?",
            (sku,),
        ).fetchone()
        if existing_sku:
            return jsonify({"error": "Product SKU already exists"}), 409

        cur = conn.execute(
            """
            INSERT INTO products (
                sku, name, category_id, supplier_id,
                unit_price, quantity_in_stock, min_stock_level
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (sku, name, category_id, supplier_id, unit_price, quantity_in_stock, min_stock_level),
        )
        product_id = cur.lastrowid
        row = conn.execute(
            "SELECT * FROM products WHERE product_id = ?",
            (product_id,),
        ).fetchone()
        conn.commit()
    return jsonify({"product": dict(row)}), 201


@app.put("/api/products/<int:product_id>")
def update_product(product_id):
    data = request.get_json(silent=True) or {}

    with get_connection() as conn:
        existing = conn.execute(
            "SELECT * FROM products WHERE product_id = ?",
            (product_id,),
        ).fetchone()
        if not existing:
            return jsonify({"error": "Product not found"}), 404

        current = dict(existing)
        sku = (data.get("sku") if "sku" in data else current["sku"] or "").strip()
        name = (data.get("name") if "name" in data else current["name"] or "").strip()
        if not sku or not name:
            return jsonify({"error": "SKU and product name are required"}), 400

        try:
            category_id = int(data["category_id"]) if "category_id" in data else int(current["category_id"])
            if "supplier_id" in data:
                supplier_id = int(data["supplier_id"]) if data["supplier_id"] is not None else None
            else:
                supplier_id = current["supplier_id"]
            unit_price = float(data["unit_price"]) if "unit_price" in data else float(current["unit_price"])
            quantity_in_stock = (
                int(data["quantity_in_stock"])
                if "quantity_in_stock" in data
                else int(current["quantity_in_stock"])
            )
            min_stock_level = (
                int(data["min_stock_level"])
                if "min_stock_level" in data
                else int(current["min_stock_level"])
            )
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid numeric fields in product payload"}), 400

        if unit_price < 0 or quantity_in_stock < 0 or min_stock_level < 0:
            return jsonify({"error": "Prices and stock quantities must be non-negative"}), 400

        cat = conn.execute(
            "SELECT category_id FROM categories WHERE category_id = ?",
            (category_id,),
        ).fetchone()
        if not cat:
            return jsonify({"error": "Category not found"}), 400

        if supplier_id is not None:
            sup = conn.execute(
                "SELECT supplier_id FROM suppliers WHERE supplier_id = ?",
                (supplier_id,),
            ).fetchone()
            if not sup:
                return jsonify({"error": "Supplier not found"}), 400

        dup = conn.execute(
            "SELECT product_id FROM products WHERE sku = ? AND product_id != ?",
            (sku, product_id),
        ).fetchone()
        if dup:
            return jsonify({"error": "Product SKU already exists"}), 409

        conn.execute(
            """
            UPDATE products
            SET sku = ?, name = ?, category_id = ?, supplier_id = ?,
                unit_price = ?, quantity_in_stock = ?, min_stock_level = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE product_id = ?
            """,
            (sku, name, category_id, supplier_id, unit_price, quantity_in_stock, min_stock_level, product_id),
        )
        row = conn.execute(
            "SELECT * FROM products WHERE product_id = ?",
            (product_id,),
        ).fetchone()
        conn.commit()
    return jsonify({"product": dict(row)}), 200


@app.delete("/api/products/<int:product_id>")
def delete_product(product_id):
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT product_id FROM products WHERE product_id = ?",
            (product_id,),
        ).fetchone()
        if not existing:
            return jsonify({"error": "Product not found"}), 404

        linked = conn.execute(
            "SELECT COUNT(*) AS cnt FROM stock_movements WHERE product_id = ?",
            (product_id,),
        ).fetchone()
        if linked["cnt"] > 0:
            return jsonify({"error": "Cannot delete product with stock movement history"}), 409

        conn.execute("DELETE FROM products WHERE product_id = ?", (product_id,))
        conn.commit()
    return jsonify({"deleted": product_id}), 200


if __name__ == "__main__":
    init_db()
    seed_sample_data()
    app.run(debug=True)

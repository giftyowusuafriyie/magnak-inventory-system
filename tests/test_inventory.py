import importlib
import pytest


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test_magnak.db"
    monkeypatch.setenv("MAGNAK_DB_PATH", str(db_file))

    import database
    import app as app_module

    importlib.reload(database)
    importlib.reload(app_module)

    app_module.init_db()
    app_module.seed_sample_data()
    app_module.seed_sample_data()  # Verify idempotent seeding

    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as test_client:
        yield test_client


def test_health_and_seed_counts(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    products = res.get_json()["products"]
    assert len(products) == 3


def test_stock_in_clears_low_stock_alert(client):
    health = client.get("/api/health").get_json()["products"]
    target = next(p for p in health if p["sku"] == "MAG-BL-1L")
    assert target["low_stock"] == 1

    res = client.post(
        "/api/stock-movement",
        json={
            "product_id": target["product_id"],
            "movement_type": "IN",
            "quantity": 10,
            "notes": "Restock test",
        },
    )
    assert res.status_code == 200
    body = res.get_json()
    assert body["new_quantity"] == target["quantity_in_stock"] + 10
    assert body["low_stock_alert"] is False


def test_oversell_is_rejected(client):
    health = client.get("/api/health").get_json()["products"]
    target = next(p for p in health if p["sku"] == "MAG-BL-1L")

    res = client.post(
        "/api/stock-movement",
        json={
            "product_id": target["product_id"],
            "movement_type": "OUT",
            "quantity": target["quantity_in_stock"] + 50,
            "notes": "Oversell check",
        },
    )
    assert res.status_code == 400
    assert "Insufficient stock" in res.get_json()["error"]


def test_movements_ledger_returns_recorded_entries(client):
    health = client.get("/api/health").get_json()["products"]
    target = next(p for p in health if p["sku"] == "BEV-WTR-750")

    client.post(
        "/api/stock-movement",
        json={
            "product_id": target["product_id"],
            "movement_type": "OUT",
            "quantity": 3,
            "notes": "Counter sale",
        },
    )

    res = client.get("/api/stock-movements")
    assert res.status_code == 200
    movements = res.get_json()["movements"]
    assert len(movements) == 1
    assert movements[0]["sku"] == "BEV-WTR-750"
    assert movements[0]["movement_type"] == "OUT"


def test_suppliers_crud_and_delete_conflict(client):
    create_res = client.post(
        "/api/suppliers",
        json={
            "name": "Accra Wholesale",
            "contact_person": "Kwame Mensah",
            "phone": "0240000000",
            "email": "orders@accrawholesale.example",
        },
    )
    assert create_res.status_code == 201
    supplier = create_res.get_json()["supplier"]

    list_res = client.get("/api/suppliers")
    assert list_res.status_code == 200
    assert any(
        s["supplier_id"] == supplier["supplier_id"]
        for s in list_res.get_json()["suppliers"]
    )

    update_res = client.put(
        f"/api/suppliers/{supplier['supplier_id']}",
        json={"name": "Accra Wholesale Ltd"},
    )
    assert update_res.status_code == 200
    assert update_res.get_json()["supplier"]["name"] == "Accra Wholesale Ltd"
    assert update_res.get_json()["supplier"]["phone"] == "0240000000"

    # Seeded supplier 1 is linked to products, so deleting it should conflict
    conflict_res = client.delete("/api/suppliers/1")
    assert conflict_res.status_code == 409

    # Newly created unlinked supplier can be deleted cleanly
    delete_res = client.delete(f"/api/suppliers/{supplier['supplier_id']}")
    assert delete_res.status_code == 200


def test_products_crud_and_delete_conflict(client):
    create_res = client.post(
        "/api/products",
        json={
            "sku": "MAG-BL-2L",
            "name": "Magmorzone Bleach Disinfectant (2L)",
            "category_id": 1,
            "supplier_id": 1,
            "unit_price": 55.0,
            "quantity_in_stock": 10,
            "min_stock_level": 4,
        },
    )
    assert create_res.status_code == 201
    product = create_res.get_json()["product"]

    list_res = client.get("/api/products")
    assert list_res.status_code == 200
    assert any(p["product_id"] == product["product_id"] for p in list_res.get_json()["products"])

    update_res = client.put(
        f"/api/products/{product['product_id']}",
        json={"unit_price": 60.0, "min_stock_level": 5},
    )
    assert update_res.status_code == 200
    assert update_res.get_json()["product"]["unit_price"] == 60.0

    # Record a stock movement so this product has history and cannot be deleted
    move_res = client.post(
        "/api/stock-movement",
        json={
            "product_id": product["product_id"],
            "movement_type": "IN",
            "quantity": 2,
            "notes": "Test receipt",
        },
    )
    assert move_res.status_code == 200

    conflict_res = client.delete(f"/api/products/{product['product_id']}")
    assert conflict_res.status_code == 409

    # A separate product with no stock movement history can be deleted cleanly
    temp_res = client.post(
        "/api/products",
        json={
            "sku": "MAG-TMP-1",
            "name": "Temporary Test Item",
            "category_id": 1,
            "supplier_id": 1,
            "unit_price": 10.0,
            "quantity_in_stock": 1,
            "min_stock_level": 0,
        },
    )
    assert temp_res.status_code == 201
    temp_id = temp_res.get_json()["product"]["product_id"]

    delete_res = client.delete(f"/api/products/{temp_id}")
    assert delete_res.status_code == 200

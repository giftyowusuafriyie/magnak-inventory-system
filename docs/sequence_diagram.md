```mermaid
sequenceDiagram
    actor Staff as Staff (Sales Associate)
    participant UI as Web UI (HTML/JS)
    participant API as Flask Backend
    participant DB as SQLite Database

    Staff->>UI: Submit sale (product_id, quantity)
    UI->>API: POST /api/stock-out
    API->>DB: BEGIN TRANSACTION
    API->>DB: SELECT quantity_in_stock, min_stock_level FROM PRODUCTS
    alt Sufficient stock
        API->>DB: INSERT INTO STOCK_MOVEMENTS (type='OUT')
        API->>DB: UPDATE PRODUCTS SET quantity_in_stock = quantity_in_stock - qty
        API->>DB: COMMIT
        alt quantity_in_stock <= min_stock_level
            API-->>UI: 200 OK + low_stock_alert: true
            UI-->>Staff: Show sale receipt & Low-Stock Warning badge
        else Healthy stock
            API-->>UI: 200 OK + low_stock_alert: false
            UI-->>Staff: Show sale confirmation
        end
    else Insufficient stock
        API->>DB: ROLLBACK
        API-->>UI: 400 Bad Request (Insufficient stock)
        UI-->>Staff: Show error message (no stock changed)
    end
```

```mermaid
erDiagram
    USERS {
        int user_id PK
        string full_name
        string email UK
        string password_hash
        string role "Admin or Staff"
        datetime created_at
    }

    CATEGORIES {
        int category_id PK
        string name UK
        string description
    }

    SUPPLIERS {
        int supplier_id PK
        string name
        string contact_person
        string phone
        string email
    }

    PRODUCTS {
        int product_id PK
        string sku UK
        string name
        int category_id FK
        int supplier_id FK
        decimal unit_price
        int quantity_in_stock
        int min_stock_level "Low-stock threshold"
        datetime updated_at
    }

    STOCK_MOVEMENTS {
        int movement_id PK
        int product_id FK
        int user_id FK
        string movement_type "IN (Restock) or OUT (Sale)"
        int quantity
        decimal unit_price_at_time
        string notes
        datetime created_at
    }

    CATEGORIES ||--o{ PRODUCTS : "contains"
    SUPPLIERS ||--o{ PRODUCTS : "supplies"
    PRODUCTS ||--o{ STOCK_MOVEMENTS : "tracks"
    USERS ||--o{ STOCK_MOVEMENTS : "records"
```

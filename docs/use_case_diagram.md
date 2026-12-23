```mermaid
flowchart LR
    %% Actors
    Staff(["Staff (Sales Associate)"])
    Admin(["Admin (Store Manager)"])

    %% System Boundary
    subgraph System["Mag-NAK Mini Mart — Inventory & Stock Management System"]
        UC1(("Log In / Log Out"))
        UC2(("View Dashboard & Low-Stock Alerts"))
        UC3(("Search & View Products"))
        UC4(("Record Stock-Out / Sales"))
        UC5(("Record Stock-In / Restock"))
        UC6(("Manage Products & Categories"))
        UC7(("Manage Suppliers"))
        UC8(("Generate Sales & Inventory Reports"))
        UC9(("Manage User Accounts & Roles"))
    end

    %% Staff Permissions
    Staff --- UC1
    Staff --- UC2
    Staff --- UC3
    Staff --- UC4
    Staff --- UC5

    %% Admin Permissions
    Admin --- UC1
    Admin --- UC2
    Admin --- UC3
    Admin --- UC4
    Admin --- UC5
    Admin --- UC6
    Admin --- UC7
    Admin --- UC8
    Admin --- UC9
```

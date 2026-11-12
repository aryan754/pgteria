# PGteria — Entity-Relationship Diagram (Mermaid)

Below is the normalized PostgreSQL Entity-Relationship diagram covering all 27 core entities and their cardinalities.

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERSHIPS : "has members"
    USERS ||--o{ ORGANIZATION_MEMBERSHIPS : "belongs to"
    ROLES ||--o{ ORGANIZATION_MEMBERSHIPS : "assigned to"
    ROLES ||--o{ ROLE_PERMISSIONS : "grants"
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : "included in"

    ORGANIZATIONS ||--o{ PROPERTIES : "owns"
    PROPERTIES ||--o{ BUILDINGS : "contains"
    BUILDINGS ||--o{ FLOORS : "contains"
    FLOORS ||--o{ ROOMS : "contains"
    ROOMS ||--o{ BEDS : "contains"

    ORGANIZATIONS ||--o{ TENANTS : "registers"
    TENANTS ||--o{ TENANCIES : "holds over time"
    BEDS ||--o{ TENANCIES : "allocated to (max 1 ACTIVE)"
    TENANCIES ||--|| ADMISSIONS : "initiated by"
    TENANCIES ||--o| CHECKOUT_RECORDS : "closed by"

    TENANCIES ||--o{ RENT_OBLIGATIONS : "generates"
    TENANCIES ||--o{ PAYMENTS : "receives"
    RENT_OBLIGATIONS ||--o{ PAYMENT_ALLOCATIONS : "settled via"
    PAYMENTS ||--o{ PAYMENT_ALLOCATIONS : "allocated via"
    TENANCIES ||--o{ SECURITY_DEPOSITS : "holds"
    TENANCIES ||--o{ REFUNDS_OR_ADJUSTMENTS : "adjusted via"

    PROPERTIES ||--o{ FOOD_MENUS : "publishes"
    PROPERTIES ||--o{ ANNOUNCEMENTS : "broadcasts"
    PROPERTIES ||--o{ COMPLAINTS : "tracks"
    TENANTS ||--o{ COMPLAINTS : "raises"
    ROOMS ||--o{ COMPLAINTS : "located in"
    COMPLAINTS ||--o{ COMPLAINT_COMMENTS : "has history"

    ORGANIZATIONS ||--o{ NOTIFICATIONS : "dispatches"
    ORGANIZATIONS ||--o{ AUDIT_LOGS : "records"
    ORGANIZATIONS ||--o{ UPLOADED_FILES : "stores privately"

    ORGANIZATIONS {
        uuid id PK
        varchar name
        varchar slug UK
        varchar gstin
        varchar primary_phone
        varchar city
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    USERS {
        uuid id PK
        varchar email UK
        varchar phone UK
        varchar full_name
        varchar password_hash
        boolean is_active
        timestamptz last_login_at
        timestamptz created_at
    }

    ORGANIZATION_MEMBERSHIPS {
        uuid id PK
        uuid organization_id FK
        uuid user_id FK
        uuid role_id FK
        jsonb scoped_property_ids
        jsonb custom_permissions
        boolean is_active
        timestamptz created_at
    }

    PROPERTIES {
        uuid id PK
        uuid organization_id FK
        varchar code UK
        varchar name
        text address_line
        varchar locality
        varchar city
        varchar pincode
        varchar gender_policy
        varchar status
        timestamptz created_at
    }

    BUILDINGS {
        uuid id PK
        uuid organization_id FK
        uuid property_id FK
        varchar name
        varchar code
        boolean is_active
    }

    FLOORS {
        uuid id PK
        uuid organization_id FK
        uuid building_id FK
        int floor_number
        varchar floor_name
        boolean is_active
    }

    ROOMS {
        uuid id PK
        uuid organization_id FK
        uuid floor_id FK
        varchar room_number
        varchar room_type
        int target_capacity
        varchar gender_policy
        numeric monthly_rent
        numeric security_deposit
        jsonb facilities
        varchar status
    }

    BEDS {
        uuid id PK
        uuid organization_id FK
        uuid room_id FK
        varchar bed_label
        varchar status
        numeric custom_rent_override
        boolean is_active
    }

    TENANTS {
        uuid id PK
        uuid organization_id FK
        varchar full_name
        varchar phone
        varchar email
        varchar gender
        date date_of_birth
        text permanent_address
        varchar emergency_contact_name
        varchar emergency_contact_phone
        varchar kyc_document_type
        varchar kyc_document_ref
        uuid kyc_file_id FK
        varchar status
    }

    TENANCIES {
        uuid id PK
        uuid organization_id FK
        uuid tenant_id FK
        uuid property_id FK
        uuid room_id FK
        uuid bed_id FK
        date admission_date
        date expected_checkout_date
        date actual_checkout_date
        numeric agreed_monthly_rent
        numeric agreed_security_deposit
        varchar payment_frequency
        varchar status
    }

    RENT_OBLIGATIONS {
        uuid id PK
        uuid organization_id FK
        uuid tenancy_id FK
        uuid property_id FK
        date billing_period_start
        date billing_period_end
        date due_date
        varchar category
        numeric amount_due
        numeric amount_allocated
        varchar status
    }

    PAYMENTS {
        uuid id PK
        uuid organization_id FK
        uuid tenant_id FK
        uuid tenancy_id FK
        uuid property_id FK
        varchar receipt_number UK
        varchar idempotency_key UK
        numeric amount
        varchar currency
        date payment_date
        varchar payment_method
        varchar payment_category
        varchar reference_number
        varchar verification_status
        uuid recorded_by FK
    }

    PAYMENT_ALLOCATIONS {
        uuid id PK
        uuid organization_id FK
        uuid payment_id FK
        uuid obligation_id FK
        numeric allocated_amount
        timestamptz created_at
    }
```

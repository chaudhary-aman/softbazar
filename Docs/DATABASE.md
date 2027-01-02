# SoftBazar — Database Design

## 1. Overview

SoftBazar uses PostgreSQL as its primary relational database.

The database is managed through Django's Object-Relational Mapper (ORM). Each Django model represents a database table, and model fields represent columns.

The database is divided into five application areas:

| Application | Responsibility |
|---|---|
| Accounts | User identity, authentication and roles |
| Products | Product catalogue, categories and images |
| Cart | Shopping carts and cart items |
| Orders | Orders, order items and payments |
| AI | AI integration; currently has no database models |

---


## 2. Entity Relationship Diagram (ERD)

The following diagram represents the relationships defined by the current Django models.

```mermaid
erDiagram
    USER ||--o{ PRODUCT : sells
    CATEGORY ||--o{ PRODUCT : contains
    PRODUCT ||--o{ PRODUCT_IMAGE : has

    USER ||--|| CART_USER : owns
    CART_USER ||--o{ CART_ITEM : contains
    PRODUCT ||--o{ CART_ITEM : appears_in

    USER ||--o{ ORDER : places
    ORDER ||--o{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : references
    USER ||--o{ ORDER_ITEM : sells

    ORDER ||--o{ PAYMENT : has

    USER {
        bigint id PK
        varchar email UK
        varchar password
        varchar role
        varchar first_name
        varchar last_name
        boolean is_active
        boolean is_staff
    }

    CATEGORY {
        bigint id PK
        varchar name
        varchar slug
        text description
    }

    PRODUCT {
        bigint id PK
        varchar name
        varchar slug UK
        text description
        decimal price
        integer stock
        bigint category_id FK
        bigint seller_id FK
        datetime created_at
    }

    PRODUCT_IMAGE {
        bigint id PK
        bigint product_id FK
        varchar image
    }

    CART_USER {
        bigint id PK
        bigint user_id FK, UK
        datetime created_at
        datetime updated_at
    }

    CART_ITEM {
        bigint id PK
        bigint cart_id FK
        bigint product_id FK
        integer quantity
    }

    ORDER {
        bigint id PK
        bigint user_id FK
        decimal total_price
        datetime created_at
        varchar status
        datetime expires_at
    }

    ORDER_ITEM {
        bigint id PK
        bigint order_id FK
        bigint product_id FK
        integer quantity
        decimal price
        bigint seller_id FK
    }

    PAYMENT {
        bigint id PK
        bigint order_id FK
        varchar pid UK
        varchar transaction_id UK
        decimal amount
        varchar status
        datetime created_at
    }
```

**Note:** This diagram represents the conceptual database relationships. Primary-key types are illustrative; actual types depend on the project's Django `DEFAULT_AUTO_FIELD` configuration. The `USER` entity also includes inherited Django `AbstractUser` fields and relationships.

**Note:** The diagram shows the conceptual relationships. Primary-key types are illustrative; the actual type follows the project's Django `DEFAULT_AUTO_FIELD` configuration. The `USER` entity also contains inherited Django `AbstractUser` fields and relationships.

---

## 3. Accounts Application

### User

The `User` model inherits from Django's `AbstractUser`.

It uses email instead of username for authentication.

| Field | Type | Description |
|---|---|---|
| id | Primary key | Automatically generated identifier |
| email | EmailField | Unique email address |
| password | Password field | Hashed password |
| role | CharField | Customer or seller |
| first_name | CharField | Inherited from AbstractUser |
| last_name | CharField | Inherited from AbstractUser |
| is_active | BooleanField | Whether the account is active |
| is_staff | BooleanField | Whether the user can access Django admin |
| is_superuser | BooleanField | Whether the user has all permissions |

Other inherited fields and relationships are provided by Django's `AbstractUser`.

### User roles

The application currently supports two roles:

- `customer`: Can purchase products.
- `seller`: Can manage their own products.

A separate Seller table is not required because seller identity is represented by the User model.

### Authentication configuration

```python
username = None
USERNAME_FIELD = 'email'
REQUIRED_FIELDS = []
```

This removes username-based authentication and makes email the authentication identifier.

The custom `UserManager` provides:

- `create_user()` — creates a normal user and hashes the password using `set_password()`.
- `create_superuser()` — creates a user with staff and superuser privileges.

---

## 4. Products Application

### Category

Stores product categories.

| Field | Type | Description |
|---|---|---|
| id | Primary key | Category identifier |
| name | CharField(100) | Category name |
| slug | SlugField(100) | URL-friendly category identifier |
| description | TextField(500) | Category description |

**Indexes:** A PostgreSQL GIN trigram index is defined on `name` to support text searching.

### Product

Stores the products listed by sellers.

| Field | Type | Description |
|---|---|---|
| id | Primary key | Product identifier |
| name | CharField(100) | Product name |
| slug | SlugField(100) | Unique URL-friendly identifier |
| description | TextField(500) | Product description |
| price | DecimalField(10,2) | Product price |
| stock | PositiveIntegerField | Available stock |
| category | ForeignKey | Associated category |
| seller | ForeignKey | User who owns the product |
| created_at | DateTimeField | Product creation timestamp |

**Important constraints:**

- Product slug must be unique.
- Product price cannot be negative.
- Category deletion is restricted while products reference it.
- Seller deletion is restricted while products reference that seller.

**Indexes:**

| Index | Purpose |
|---|---|
| `product_name_trgm_idx` | Text search on product names |
| `product_desc_trgm_idx` | Text search on descriptions |
| `product_price_idx` | Price-based queries |
| `product_created_idx` | Creation-date sorting |
| `product_cat_price_idx` | Category and price filtering |
| `product_cat_created_idx` | Category and date filtering |

### ProductImage

Stores image references associated with products.

| Field | Type | Description |
|---|---|---|
| id | Primary key | Image identifier |
| product | ForeignKey | Associated product |
| image | ImageField | Uploaded image path |

One product can have multiple images.

The image field stores the file reference in the database; the actual image file is handled by Django's configured media storage.

---

## 5. Cart Application

### CartUser

Represents one shopping cart per user.

| Field | Type | Description |
|---|---|---|
| id | Primary key | Cart identifier |
| user | OneToOneField | Cart owner |
| created_at | DateTimeField | Cart creation timestamp |
| updated_at | DateTimeField | Last cart update |

The OneToOne relationship ensures that a user can have only one CartUser record.

### CartItem

Represents an individual product inside a shopping cart.

| Field | Type | Description |
|---|---|---|
| id | Primary key | Cart item identifier |
| cart | ForeignKey | Associated cart |
| product | ForeignKey | Selected product |
| quantity | PositiveIntegerField | Selected quantity |

**Important constraint:**

```python
models.UniqueConstraint(
    fields=['cart', 'product'],
    name='unique_cart_product'
)
```

This prevents the same product from appearing in multiple rows in one cart.

For example:

A cart should contain:

| Product | Quantity |
|---|---:|
| Keyboard | 2 |
| Mouse | 1 |

It should not contain two separate rows for the same keyboard.

---

## 6. Orders Application

The Orders application handles checkout, order history and payment records.

### Order

Represents a customer's purchase.

| Field | Type | Description |
|---|---|---|
| id | Primary key | Order identifier |
| user | ForeignKey | Customer who placed the order |
| total_price | DecimalField(10,2) | Total order amount |
| created_at | DateTimeField | Order creation timestamp |
| status | CharField | Current order status |
| expires_at | DateTimeField | Payment expiry timestamp |

### Order status

| Status | Meaning |
|---|---|
| pending_payment | Waiting for payment |
| paid | Payment successfully completed |
| cancelled | Order cancelled |

The default expiration time is 15 minutes after order creation.

### OrderItem

Represents a product included in an order.

| Field | Type | Description |
|---|---|---|
| id | Primary key | Order item identifier |
| order | ForeignKey | Associated order |
| product | ForeignKey | Purchased product |
| quantity | PositiveIntegerField | Purchased quantity |
| price | DecimalField(10,2) | Product price at purchase time |
| seller | ForeignKey | Seller associated with the item |

**Why store price and seller separately?**

Product prices and ownership can change over time.

Suppose a customer purchases a keyboard for Rs. 5,000.

Later, the seller changes its price to Rs. 6,000.

The existing order should still show Rs. 5,000.

Storing the purchase price in `OrderItem` preserves that historical information. Storing the seller also preserves the seller associated with the transaction.

The product and seller foreign keys use `PROTECT` to prevent deletion while an order item references them.

### Payment

Stores payment attempts and their transaction information.

| Field | Type | Description |
|---|---|---|
| id | Primary key | Payment identifier |
| order | ForeignKey | Associated order |
| pid | CharField(100) | Unique payment identifier |
| transaction_id | CharField(100) | Unique transaction identifier |
| amount | DecimalField(10,2) | Payment amount |
| status | CharField | Payment state |
| created_at | DateTimeField | Payment creation timestamp |

### Payment statuses

| Status | Meaning |
|---|---|
| initiated | Payment initiated |
| pending | Payment awaiting confirmation |
| completed | Payment successfully verified |
| failed | Payment failed |
| refunded | Payment refunded |
| expired | Payment expired |
| cancelled | Payment cancelled |

The `pid` and `transaction_id` fields are unique but nullable. PostgreSQL permits multiple NULL values in ordinary unique constraints.

An order can have multiple payment records because the relationship is a ForeignKey rather than a OneToOneField.

---

## 7. Database Relationships and Deletion Behavior

The application uses Django's `on_delete` options to control what happens when referenced records are deleted.

| Relationship | Type | on_delete | Behavior |
|---|---|---|---|
| User → Product | One-to-many | PROTECT | Seller cannot be deleted while products reference them |
| Category → Product | One-to-many | PROTECT | Category cannot be deleted while products reference it |
| Product → ProductImage | One-to-many | CASCADE | Product images are deleted with the product |
| User → CartUser | One-to-one | CASCADE | Cart is deleted with the user |
| CartUser → CartItem | One-to-many | CASCADE | Cart items are deleted with the cart |
| Product → CartItem | One-to-many | CASCADE | Cart references are deleted with the product |
| User → Order | One-to-many | CASCADE | Orders are deleted with the user |
| Order → OrderItem | One-to-many | CASCADE | Order items are deleted with the order |
| Product → OrderItem | One-to-many | PROTECT | Purchased product cannot be deleted while referenced |
| User → OrderItem | One-to-many | PROTECT | Referenced seller cannot be deleted |
| Order → Payment | One-to-many | CASCADE | Payments are deleted with the order |

**Important:** Django's `on_delete` behavior is applied through the ORM. These options should not be confused with a guarantee that every corresponding database foreign-key constraint has the same native SQL `ON DELETE` action.

---

## 8. Database Constraints and Integrity

The database uses several constraints to protect data integrity.

| Constraint | Model | Purpose |
|---|---|---|
| Unique email | User | Prevent duplicate user email addresses |
| Unique slug | Product | Prevent duplicate product URLs |
| Unique cart and product combination | CartItem | Prevent duplicate product rows in a cart |
| Unique PID | Payment | Prevent duplicate payment identifiers |
| Unique transaction ID | Payment | Prevent duplicate transaction identifiers |
| Non-negative product price | Product | Reject negative prices |

These constraints provide protection at the database level rather than relying only on API validation.

**Additional consideration:** `PositiveIntegerField` permits zero. If quantities must always be greater than zero, that requirement should also be enforced explicitly. Similarly, order totals and payment amounts currently have no explicit non-negative database check constraint in the supplied models.

---

## 9. Search and Indexing Strategy

SoftBazar uses PostgreSQL indexes to improve common query patterns.

### Trigram indexes

The `GinIndex` with `gin_trgm_ops` supports similarity and partial-text searches.

It is configured on:

- Category name
- Product name
- Product description

This is useful for searching product names and descriptions without requiring an exact match.

The PostgreSQL `pg_trgm` extension must be available for these indexes to work.

### B-tree indexes

Additional indexes support:

- Product price filtering.
- Product creation-date sorting.
- Category combined with price.
- Category combined with creation date.

These indexes target common catalogue browsing and filtering operations.

---

## 10. Transactional Data Consistency

Database transactions are particularly important during checkout and payment processing.

### Checkout

The checkout process uses database transactions and row-level locking to protect stock.

Conceptually:

1. Read the cart.
2. Begin a database transaction.
3. Lock the relevant product rows.
4. Validate available stock.
5. Create the order.
6. Create order items.
7. Decrease product stock.
8. Remove purchased cart items.
9. Commit the transaction.

If an operation fails before commit, the transaction can be rolled back.

### Payment

Payment processing uses order and payment records to track the transaction.

The application verifies payment information with eSewa before marking an order as paid.

Database locking and transaction handling help prevent concurrent callbacks from processing the same order multiple times.

The payment provider's confirmation is treated as authoritative rather than trusting a browser redirect alone.

---

## 11. AI Application

The current `AI/models.py` file does not define any Django models.

Therefore, the AI application does not currently introduce additional database tables through this model file.

It communicates with the AI service to generate product summaries.

---

## 12. Future Improvements

Potential database improvements as the application grows:

- Add explicit positive quantity constraints for cart and order items.
- Add non-negative checks for order totals and payment amounts.
- Consider soft deletion or archival for users and products to preserve business history.
- Add a dedicated seller profile model if seller-specific business information becomes necessary.
- Add database-level strategies for payment reconciliation and audit history.
- Evaluate additional indexes using real query plans and production workloads.

---

## Conclusion

The SoftBazar database is organized around users, products, shopping carts, orders and payments.

Its design uses relational constraints, foreign keys, indexing, transaction handling and row-level locking to support multi-vendor commerce while protecting important business data.

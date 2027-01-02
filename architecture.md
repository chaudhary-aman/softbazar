# SoftBazar — System Architecture

## 1. Introduction

SoftBazar is a multi-vendor e-commerce backend built using Django REST Framework and PostgreSQL.

The system follows a modular application architecture. Each Django application is responsible for a specific business domain, while the Django project configuration coordinates the applications and infrastructure.

The architecture is designed around:

- Separation of business responsibilities.
- RESTful API communication.
- Relational data consistency.
- Transaction-safe order processing.
- Secure payment verification.
- Redis-based caching.
- External AI and payment service integration.
- Containerized deployment.

---

## 2. High-Level System Architecture

```mermaid
flowchart TB
    Client["Client / API Consumer"]

    subgraph Infrastructure["Infrastructure Layer"]
        Nginx["Nginx Reverse Proxy"]
        Gunicorn["Gunicorn WSGI Server"]
    end

    subgraph Application["Django Application Layer"]
        Django["Django REST Framework"]

        Accounts["Accounts App"]
        Products["Products App"]
        Cart["Cart App"]
        Orders["Orders App"]
        AI["AI App"]
        Schema["API Schema / Swagger"]
    end

    PostgreSQL[("PostgreSQL")]
    Redis[("Redis Cache")]
    Esewa["eSewa Sandbox"]
    Ollama["Ollama AI Service"]

    Client -->|"HTTPS Request"| Nginx
    Nginx -->|"Proxy Request"| Gunicorn
    Gunicorn --> Django

    Django --> Accounts
    Django --> Products
    Django --> Cart
    Django --> Orders
    Django --> AI
    Django --> Schema

    Accounts --> PostgreSQL
    Products --> PostgreSQL
    Cart --> PostgreSQL
    Orders --> PostgreSQL

    Products <--> Redis

    Orders <-->|"Payment Initiation / Verification"| Esewa
    AI -->|"HTTP API Request"| Ollama
```

## 3. Infrastructure and Request Lifecycle

### 3.1 Request Flow

A request passes through several layers before reaching the business logic.

```mermaid
sequenceDiagram
    participant Client
    participant Nginx
    participant Gunicorn
    participant Django
    participant DRF
    participant Database

    Client->>Nginx: HTTPS Request
    Nginx->>Nginx: TLS Termination
    Nginx->>Gunicorn: Forward HTTP Request
    Gunicorn->>Django: WSGI Request
    Django->>DRF: URL Routing
    DRF->>DRF: Authentication
    DRF->>DRF: Permission Checks
    DRF->>DRF: Request Validation
    DRF->>Database: Execute Business Operations
    Database-->>DRF: Query Results
    DRF-->>Django: API Response
    Django-->>Gunicorn: WSGI Response
    Gunicorn-->>Nginx: HTTP Response
    Nginx-->>Client: HTTPS Response
```

### 3.2 Responsibilities of Each Layer

| Component | Responsibility |
|---|---|
| Client | Sends API requests and receives responses |
| Nginx | Reverse proxy and HTTPS termination |
| Gunicorn | Runs Django using the WSGI interface |
| Django | Application configuration and request routing |
| DRF | Authentication, permissions, serialization, and API responses |
| PostgreSQL | Persistent relational data storage |
| Redis | Caching frequently accessed data |
| eSewa | External payment processing |
| Ollama | AI model inference |

### 3.3 Why Nginx and Gunicorn?

Django's development server is intended for development, not production deployment.

Gunicorn acts as the application server and runs Django workers.

Nginx sits in front of Gunicorn and handles incoming HTTP/HTTPS traffic.

The separation allows:

- Nginx to manage incoming connections.
- Gunicorn to execute application requests.
- Django to focus on application logic.

---

## 4. Django Application Architecture

SoftBazar separates its business responsibilities into Django applications.

```mermaid
flowchart TD
    Config["config/"]
    
    Config --> Accounts["accounts/"]
    Config --> Products["products/"]
    Config --> Cart["cart/"]
    Config --> Orders["orders/"]
    Config --> AI["AI/"]

    Accounts --> Auth["User Authentication"]
    Accounts --> Profile["User Profiles"]
    Accounts --> Roles["Role Management"]

    Products --> Category["Categories"]
    Products --> Product["Products"]
    Products --> Images["Product Images"]
    Products --> Cache["Redis Caching"]

    Cart --> CartItems["Cart Items"]
    Cart --> CartOperations["Cart Operations"]

    Orders --> Order["Order Management"]
    Orders --> Payment["Payment Management"]
    Orders --> Checkout["Checkout"]
    Orders --> Expiry["Order Expiration"]

    AI --> Prompt["Prompt Construction"]
    AI --> OllamaAPI["Ollama API"]
```

### Application Responsibilities

**Accounts**

- Custom user model.
- Email-based authentication.
- JWT token management.
- User roles and permissions.

**Products**

- Product and category management.
- Product images.
- Search and filtering.
- Product and category caching.

**Cart**

- Customer-specific shopping carts.
- Cart item management.
- Quantity updates and removal.

**Orders**

- Checkout.
- Order and order-item creation.
- Stock management.
- Payment initiation.
- Payment verification.
- Order expiration.

**AI**

- Product information retrieval.
- Prompt construction.
- Ollama API communication.
- AI-generated product summaries.

---

## 5. Authentication Architecture

SoftBazar uses a custom user model and JSON Web Tokens (JWT).

### Authentication Flow

```mermaid
sequenceDiagram
    participant Client
    participant LoginView
    participant Serializer
    participant UserDB
    participant JWT

    Client->>LoginView: POST Login Credentials
    LoginView->>Serializer: Validate Credentials
    Serializer->>UserDB: Retrieve User
    UserDB-->>Serializer: User Record
    Serializer->>Serializer: Verify Password

    alt Valid Credentials
        Serializer->>JWT: Generate Tokens
        JWT-->>LoginView: Access and Refresh Tokens
        LoginView-->>Client: 200 OK + Tokens
    else Invalid Credentials
        Serializer-->>LoginView: Authentication Error
        LoginView-->>Client: 401 Unauthorized
    end
```

### JWT Request Lifecycle

```mermaid
flowchart TD
    A["Client Sends API Request"]
    B["Authorization: Bearer Token"]
    C["JWT Authentication"]
    D{"Token Valid?"}
    E["Permission Checks"]
    F{"Authorized?"}
    G["Execute View"]
    H["Return API Response"]
    I["401 Unauthorized"]
    J["403 Forbidden"]

    A --> B --> C --> D
    D -->|No| I
    D -->|Yes| E
    E --> F
    F -->|No| J
    F -->|Yes| G --> H
```

The access token is used to authenticate protected API requests.

The refresh token is used to obtain a new access token when the existing access token expires, subject to the configured token policies.

---

## 6. Product Caching Architecture

Redis is used to reduce repeated database queries for product and category API requests.

### Product Request Flow

```mermaid
flowchart TD
    A["Client Requests Products"]
    B["Django Product API"]
    C["Check Redis Cache"]
    D{"Cache Hit?"}
    E["Return Cached Data"]
    F["Query PostgreSQL"]
    G["Serialize Results"]
    H["Store Result in Redis"]
    I["Return API Response"]

    A --> B --> C --> D
    D -->|Yes| E --> I
    D -->|No| F --> G --> H --> I
```

### Cache Invalidation

When relevant product or category data changes, cached data must be invalidated or refreshed.

```mermaid
flowchart TD
    A["Product / Category Update"]
    B["Validate Request"]
    C["Save Changes in PostgreSQL"]
    D["Invalidate Relevant Cache"]
    E["Future Request"]
    F["Fetch Updated Data"]
    G["Populate Cache Again"]

    A --> B --> C --> D --> E --> F --> G
```

This prevents stale cached data from being served after relevant updates.

---

## 7. Checkout Architecture

Checkout converts the customer's shopping cart into an order.

The checkout operation must maintain consistency between:

- Cart contents.
- Product availability.
- Product stock.
- Order records.
- Order items.

### Checkout Flow

```mermaid
flowchart TD
    A["Customer Requests Checkout"]
    B["Expire Old Pending Orders"]
    C["Retrieve Customer Cart"]
    D{"Cart Empty?"}
    E["Return 400 Bad Request"]
    F["Start Database Transaction"]
    G["Lock Products in Sorted Order"]
    H["Validate Product Availability"]
    I{"Sufficient Stock?"}
    J["Rollback Transaction"]
    K["Calculate Total"]
    L["Create Order"]
    M["Create Order Items"]
    N["Decrease Product Stock"]
    O["Delete Cart Items"]
    P["Commit Transaction"]
    Q["Return Order Details"]

    A --> B --> C --> D
    D -->|Yes| E
    D -->|No| F --> G --> H --> I
    I -->|No| J
    I -->|Yes| K --> L --> M --> N --> O --> P --> Q
```

### Transaction Management

The checkout operation uses:

```python
transaction.atomic()
```

This creates a database transaction.

If an operation fails before the transaction commits, database changes made within the transaction are rolled back.

### Row-Level Locking

The checkout operation uses:

```python
select_for_update()
```

This locks selected product rows until the transaction completes.

For example, suppose a product has only one unit remaining.

Two customers attempt to purchase that product simultaneously.

Without appropriate locking, both requests could read the same stock value before either updates it.

With row-level locking:

1. The first transaction acquires the product lock.
2. It checks stock availability.
3. It decreases stock and commits.
4. The second transaction obtains the lock.
5. It sees the updated stock.
6. The second checkout is rejected if stock is insufficient.

This protects stock consistency under concurrent checkout requests.

---

## 8. Order and Payment Architecture

SoftBazar separates order creation from payment confirmation.

An order is created with a pending payment status. Payment initiation creates or reuses a payment record associated with that order.

### Order and Payment Lifecycle

```mermaid
stateDiagram-v2
    [*] --> PendingPayment: Checkout

    PendingPayment --> Paid: Verified Payment
    PendingPayment --> Cancelled: Expiration / Cancellation

    state Payment {
        [*] --> Initiated
        Initiated --> Pending
        Initiated --> Completed: Verified
        Pending --> Completed: Verified
        Initiated --> Expired
        Pending --> Expired
        Initiated --> Failed
        Pending --> Failed
        Completed --> Refunded
    }
```

An order and its associated payment have separate status fields. Their transitions must be validated independently.

### Payment Initiation Flow

```mermaid
sequenceDiagram
    participant Client
    participant PaymentView
    participant Database
    participant Esewa

    Client->>PaymentView: Initiate Payment
    PaymentView->>Database: Lock Order Row
    PaymentView->>PaymentView: Validate Order Status

    alt Order Already Paid
        PaymentView-->>Client: Reject Request
    else Order Pending
        PaymentView->>Database: Find Existing Initiated/Pending Payment

        alt Existing Payment Found
            Database-->>PaymentView: Reuse Payment
        else No Existing Payment
            PaymentView->>Database: Create Payment Record
        end

        PaymentView->>PaymentView: Generate Signed Payment Fields
        PaymentView-->>Client: Payment Form Details
        Client->>Esewa: Submit Payment
    end
```

The order row is locked during payment initiation to help prevent simultaneous requests from creating multiple active payment records for the same order.

### eSewa Payment Verification

A browser redirect alone is not trusted as proof of payment.

SoftBazar performs signature verification and server-to-server transaction verification before marking an order as paid.

```mermaid
sequenceDiagram
    participant Esewa
    participant SuccessView
    participant Signature
    participant Verification
    participant Database

    Esewa->>SuccessView: Success Callback
    SuccessView->>SuccessView: Decode Base64 Response
    SuccessView->>Signature: Verify HMAC Signature

    alt Invalid Signature
        Signature-->>SuccessView: Invalid
        SuccessView-->>Esewa: Reject Callback
    else Valid Signature
        Signature-->>SuccessView: Valid
        SuccessView->>Database: Find Payment
        SuccessView->>SuccessView: Validate Amount and Status
        SuccessView->>Verification: Verify Transaction with eSewa
        Verification-->>SuccessView: Gateway Transaction Status

        alt Transaction Not Verified
            SuccessView-->>Esewa: Reject Confirmation
        else Transaction Verified
            SuccessView->>Database: Start Atomic Transaction
            SuccessView->>Database: Lock Order and Payment
            SuccessView->>Database: Update Payment to Completed
            SuccessView->>Database: Update Order to Paid
            SuccessView->>Database: Commit
            SuccessView-->>Esewa: Payment Confirmed
        end
    end
```

### Payment Verification Checks

The callback processing flow checks:

1. Base64 response decoding.
2. Response structure and required fields.
3. HMAC signature validity.
4. Transaction UUID.
5. Product code.
6. Payment amount.
7. Gateway transaction status.
8. Transaction reference ID.
9. Existing payment state.
10. Existing order state.
11. Order expiration.

Only a verified transaction is allowed to update the order to `paid`.

### Duplicate Callback Protection

Payment gateways and clients may deliver repeated callbacks.

SoftBazar uses database state checks and transaction locking to prevent a completed payment callback from processing the same order again.

The completed-payment check makes repeated successful callbacks idempotent at the order-state level.

---

## 9. Order Expiration and Stock Restoration

Orders awaiting payment have a limited payment window.

SoftBazar uses a 15-minute expiration period.

When a pending order expires:

1. The order row is locked.
2. Its current status is checked.
3. The expiration time is validated.
4. Related products are locked in a consistent order.
5. Previously reserved stock is restored.
6. The order becomes cancelled.
7. Initiated or pending payment records become expired.

```mermaid
flowchart TD
    A["Expiration Check"]
    B["Find Expired Pending Orders"]
    C["Start Transaction"]
    D["Lock Order"]
    E{"Still Pending and Expired?"}
    F["Return Without Changes"]
    G["Lock Related Products"]
    H["Restore Reserved Stock"]
    I["Cancel Order"]
    J["Expire Active Payment Records"]
    K["Commit Transaction"]

    A --> B --> C --> D --> E
    E -->|No| F
    E -->|Yes| G --> H --> I --> J --> K
```

This prevents stock from remaining reserved indefinitely for unpaid orders.

---

## 10. AI Integration Architecture

The AI application communicates with Ollama through HTTP requests.

The Django application constructs a prompt using product information and sends it to the configured Ollama model.

```mermaid
sequenceDiagram
    participant Client
    participant AIView
    participant Django
    participant Ollama

    Client->>AIView: Request Product Summary
    AIView->>Django: Retrieve Product Information
    Django-->>AIView: Product Details
    AIView->>AIView: Construct Prompt
    AIView->>Ollama: POST /api/generate
    Ollama->>Ollama: Run Model Inference
    Ollama-->>AIView: Generated Summary
    AIView->>AIView: Process Response
    AIView-->>Client: Return Product Summary
```

The application uses environment-based configuration for the Ollama URL and model name.

This keeps the AI provider separate from the main business logic.

---

## 11. Database Architecture

PostgreSQL is the primary persistent database.

The major business entities include:

- Users.
- Products.
- Categories.
- Product images.
- Shopping carts.
- Cart items.
- Orders.
- Order items.
- Payments.

### Conceptual Entity Relationships

```mermaid
erDiagram
    USER ||--o{ PRODUCT : sells
    CATEGORY ||--o{ PRODUCT : contains
    PRODUCT ||--o{ PRODUCT_IMAGE : has

    USER ||--o| CART : owns
    CART ||--o{ CART_ITEM : contains
    PRODUCT ||--o{ CART_ITEM : referenced_by

    USER ||--o{ ORDER : places
    ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : referenced_by
    USER ||--o{ ORDER_ITEM : sells

    ORDER ||--o{ PAYMENT : has
```

This is a conceptual relationship diagram. Exact cardinalities, constraints, and field definitions should be checked against the current Django models.

### Database Consistency

The application uses:

- Foreign key relationships.
- Unique constraints where required.
- Database transactions.
- Row-level locking.
- Protected deletion for certain order-related product references.

These mechanisms help preserve relationships and business data consistency.

---

## 12. API Documentation Architecture

SoftBazar uses drf-spectacular to generate an OpenAPI schema.

```mermaid
flowchart TD
    A["Django REST Framework Views"]
    B["Serializers and Schema Metadata"]
    C["drf-spectacular"]
    D["OpenAPI Schema"]
    E["Swagger UI"]

    A --> C
    B --> C
    C --> D
    D --> E
    E --> F["Interactive API Documentation"]
```

The documentation endpoints are:

- `/api/schema/`
- `/api/docs/`

Swagger UI allows developers to inspect API operations, request schemas, response schemas, and authentication requirements.

---

## 13. Testing Architecture

SoftBazar uses several testing approaches.

```mermaid
flowchart TD
    A["Testing Strategy"]

    A --> B["Functional Tests"]
    A --> C["Integration Tests"]
    A --> D["Concurrency Tests"]
    A --> E["Payment Tests"]
    A --> F["Performance Tests"]
    A --> G["Infrastructure Validation"]

    B --> B1["API and Business Logic"]
    C --> C1["Database and External Services"]
    D --> D1["Simultaneous Checkout"]
    D --> D2["Payment Initiation"]
    D --> D3["Duplicate Callbacks"]
    E --> E1["Payment Success"]
    E --> E2["Verification Failure"]
    F --> F1["Locust"]
    F --> F2["Checkout Benchmark"]
    G --> G1["Django System Check"]
    G --> G2["Nginx Configuration"]
```

### Recorded Testing Results

| Test | Recorded result |
|---|---|
| Functional and AI tests | 16 passed |
| Concurrent checkout | Passed |
| Concurrent payment initiation | Passed |
| Concurrent payment callbacks | Passed |
| eSewa success callback | Passed |
| eSewa status API failure | Passed |
| Checkout benchmark | 1,373 requests, 0 failures |
| Django system check | No issues |
| Nginx configuration | Valid |

### Performance Testing

A previously recorded Locust browsing benchmark reported:

- 1,200 simulated users.
- 116,948 requests.
- Zero failed requests.
- 389.83 requests per second average throughput.

These figures represent a local test environment and are not production capacity guarantees.

---

## 14. Docker Deployment Architecture

Docker Compose orchestrates the backend infrastructure.

```mermaid
flowchart TB
    subgraph DockerCompose["Docker Compose Environment"]
        Nginx["Nginx Container"]
        Web["Django + Gunicorn Container"]
        DB[("PostgreSQL Container")]
        Redis[("Redis Container")]
    end

    Client["External Client"]

    Client -->|"Ports 8081 / 8443"| Nginx
    Nginx -->|"Internal HTTP"| Web
    Web --> DB
    Web --> Redis
```

### Container Responsibilities

| Container | Responsibility |
|---|---|
| web | Runs Django through Gunicorn |
| db | Stores application data |
| redis | Provides caching |
| nginx | Handles incoming HTTP/HTTPS traffic |

The local configuration exposes:

- HTTP on port `8081`.
- HTTPS on port `8443`.

The local TLS certificate is self-signed.

---

## 15. Design Considerations

The architecture emphasizes several important backend engineering principles.

### Separation of Concerns

Each Django application owns a distinct business responsibility.

### Transaction Safety

Checkout and payment state transitions use database transactions to prevent partial database updates.

### Concurrency Control

Row-level locks help coordinate operations involving shared products, orders, and payments.

### Payment Security

Payment confirmation requires signature verification and server-side gateway verification rather than trusting a browser redirect.

### Performance

Redis reduces repeated database access for selected APIs, while Locust provides a way to measure application performance.

### Scalability

The use of Gunicorn, Nginx, PostgreSQL, Redis, and Docker provides a foundation for scaling individual infrastructure components as workload increases.

---

## 16. Future Architectural Improvements

Potential improvements include:

- Background workers for order expiration and payment reconciliation.
- Structured logging and application monitoring.
- Automated CI/CD with GitHub Actions.
- Distributed tracing.
- More extensive database performance monitoring.
- Automated backup and recovery procedures.
- Frontend integration.
- Production-grade AI service deployment.

---

## Conclusion

SoftBazar demonstrates a modular Django REST Framework architecture with PostgreSQL persistence, Redis caching, JWT authentication, eSewa payment integration, AI-powered product summaries, and Docker-based deployment.

Its most important engineering considerations include transactional checkout, inventory consistency, payment verification, duplicate callback handling, and concurrent request processing.
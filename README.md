# SoftBazar — Multi-Vendor E-Commerce Backend

A production-oriented e-commerce backend built with **Django REST Framework, PostgreSQL, and Redis**.

SoftBazar provides REST APIs for customer and seller authentication, product management, shopping carts, order processing, eSewa payment integration, and AI-powered product summaries.

The project demonstrates practical backend engineering concepts including transaction management, concurrency control, payment verification, caching, API documentation, containerization, and performance testing.

## Key Features

- **Authentication:** Custom email-based user model, JWT authentication, and role-based permissions.
- **Product Management:** Products, categories, image uploads, search, filtering, sorting, and pagination.
- **Shopping Cart:** User-specific carts with item management.
- **Order Processing:** Transactional checkout, stock validation, row-level locking, and order history.
- **Payment Integration:** eSewa sandbox integration, HMAC-SHA256 signature verification, and server-to-server transaction verification.
- **AI Integration:** AI-generated product summaries using Ollama.
- **Caching:** Redis caching for product and category APIs, with cache invalidation.
- **API Documentation:** OpenAPI schema and interactive Swagger UI.
- **Deployment:** Docker Compose, Gunicorn, Nginx, and local HTTPS.
- **Testing:** Functional, payment, concurrency, and performance testing.

## Technology Stack

| Category | Technologies |
|---|---|
| Language | Python |
| Backend | Django, Django REST Framework |
| Database | PostgreSQL |
| Authentication | SimpleJWT |
| Caching | Redis |
| AI | Ollama |
| Payment | eSewa Sandbox |
| Application Server | Gunicorn |
| Reverse Proxy | Nginx |
| Containerization | Docker, Docker Compose |
| API Documentation | drf-spectacular, Swagger UI |
| Testing | Django Test Framework, DRF API Tests |
| Load Testing | Locust |

## Architecture

```mermaid
flowchart TD
    Client["Client / API Consumer"]
    Nginx["Nginx Reverse Proxy"]
    Gunicorn["Gunicorn"]
    Django["Django REST Framework"]

    Accounts["Accounts"]
    Products["Products"]
    Cart["Cart"]
    Orders["Orders and Payments"]
    AI["AI Integration"]

    DB[("PostgreSQL")]
    Redis[("Redis")]
    Esewa["eSewa Sandbox"]
    Ollama["Ollama"]

    Client --> Nginx
    Nginx --> Gunicorn
    Gunicorn --> Django

    Django --> Accounts
    Django --> Products
    Django --> Cart
    Django --> Orders
    Django --> AI

    Accounts --> DB
    Products --> DB
    Cart --> DB
    Orders --> DB

    Products <--> Redis
    Orders <--> Esewa
    AI --> Ollama
```

For detailed application architecture, request flows, database relationships, checkout transactions, payment verification, and deployment diagrams, see **[ARCHITECTURE.md](ARCHITECTURE.md)**.

## Project Structure

```text
softbazar/
│
├── README.md
├── ARCHITECTURE.md
├── .gitignore
│
└── backend/
    ├── AI/
    ├── accounts/
    ├── cart/
    ├── config/
    ├── orders/
    ├── products/
    ├── data/
    │
    ├── nginx/
    │   └── default.conf
    │
    ├── Dockerfile
    ├── docker-compose.yml
    ├── requirements.txt
    ├── manage.py
    ├── locustfile.py
    └── locustfile_auth.py
```

## Getting Started

SoftBazar is configured for local deployment using Docker Compose. It is not currently hosted as a public API.

### Prerequisites

- Git
- Docker Desktop
- Docker Compose

### 1. Clone the repository

```bash
git clone https://github.com/chaudhary-aman/softbazar.git
cd softbazar/backend
```

### 2. Configure environment variables

Create a local environment file:

```bash
cp .env.example .env
```

Configure the required database, Django, eSewa, and AI environment variables.

Do not commit your `.env` file or expose credentials.

### 3. Start the application

```bash
docker compose up -d --build
```

### 4. Apply database migrations

```bash
docker compose exec web python manage.py migrate
```

### 5. Create an administrator

```bash
docker compose exec web python manage.py createsuperuser
```

### 6. Collect static files

```bash
docker compose exec web python manage.py collectstatic --noinput
```

### 7. Access the application

| Service | Local URL |
|---|---|
| API | https://localhost:8443/api/ |
| Swagger UI | https://localhost:8443/api/docs/ |
| OpenAPI Schema | https://localhost:8443/api/schema/ |
| Django Admin | https://localhost:8443/admin/ |

**Note:** The local HTTPS certificate is self-signed, so your browser may display a security warning.

The AI summary feature requires an accessible Ollama instance and a downloaded model. Configure `OLLAMA_BASE_URL` and `OLLAMA_MODEL`.

Payment processing uses the eSewa sandbox, not live payments.

## API Overview

All endpoints use the `/api/` prefix.

### Accounts

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/accounts/registers/` | Register a user |
| POST | `/api/accounts/logins/` | Obtain JWT tokens |
| POST | `/api/accounts/refreshs/` | Refresh access token |
| GET | `/api/accounts/profiles/` | Retrieve user profile |

### Products and Categories

| Method | Endpoint | Description |
|---|---|---|
| GET, POST | `/api/products/` | List or create products |
| GET, POST | `/api/products/categories/` | List or create categories |
| GET, PUT, PATCH, DELETE | `/api/products/categories/{id}/` | Manage categories |
| GET, PUT, PATCH, DELETE | `/api/products/products/{id}/` | Manage products |
| POST | `/api/products/images/` | Upload product image |
| DELETE | `/api/products/images/{id}/` | Delete product image |

### Shopping Cart

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/carts/views/` | Retrieve current user's cart |
| POST | `/api/carts/adds/` | Add product to cart |
| PATCH | `/api/carts/items/{item_id}/` | Update cart item |
| DELETE | `/api/carts/delete/{item_id}/` | Remove cart item |

### Orders and Payments

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/orders/checkout/` | Create an order |
| POST | `/api/orders/payment/initiate/` | Initiate payment |
| GET | `/api/orders/my-orders/` | Retrieve order history |
| GET | `/api/orders/payment/success/` | Handle payment success callback |
| GET | `/api/orders/payment/failure/` | Handle payment failure callback |

### AI

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/ai/product/{product_id}/summary/` | Generate product summary |

Protected endpoints require JWT authentication.

Example authorization header:

```http
Authorization: Bearer <access_token>
```

For complete API schemas and interactive testing, visit the Swagger UI.

## Testing

SoftBazar includes functional, integration, payment, and concurrency tests.

### Recorded Test Results

| Test | Result |
|---|---|
| Functional and AI tests | 16 passed |
| Concurrent checkout | Passed |
| Concurrent payment initiation | Passed |
| Concurrent payment callbacks | Passed |
| eSewa successful callback | Passed |
| eSewa status API failure | Passed |
| Django system check | Passed |
| Nginx configuration validation | Passed |

Run the functional test suite:

```bash
docker compose run --rm -T web python manage.py test \
orders.test_business_flows AI.tests \
--settings=config.test_settings --noinput
```

Run the concurrency tests:

```bash
docker compose run --rm -T web python manage.py test \
orders.test_business_flows.ConcurrentBusinessFlowTests \
--settings=config.test_settings --noinput
```

## Performance Testing

Locust is used to evaluate API performance under concurrent user activity.

### Recorded Browsing Benchmark

| Metric | Result |
|---|---:|
| Simulated users | 1,200 |
| Total requests | 116,948 |
| Failed requests | 0 |
| Median response time | 29 ms |
| 95th percentile | 200 ms |
| 99th percentile | 2,000 ms |
| Average response time | 183.63 ms |
| Average throughput | 389.83 requests/sec |

### Checkout Benchmark

| Metric | Result |
|---|---:|
| Total requests | 1,373 |
| Failed requests | 0 |
| Throughput | 90.9 requests/sec |
| 95th percentile latency | 108.4 ms |

These are historical local benchmark results. They are not production performance guarantees and depend on hardware, workload, and configuration.

## Environment Configuration

The application uses environment variables for:

- Django secret key and debug mode.
- PostgreSQL credentials.
- Redis configuration.
- eSewa sandbox credentials.
- Ollama URL and model.
- Allowed hosts and security settings.

Never commit real credentials, private keys, or local environment files.

## Future Improvements

- GitHub Actions CI/CD integration.
- Structured logging and monitoring.
- Further database query optimization.
- Background task processing for scheduled operations.
- Production observability.
- Frontend integration.

## Documentation

- [System Architecture](ARCHITECTURE.md)
- [Swagger API Documentation](https://localhost:8443/api/docs/) (available when running locally)

## License

No license has been specified yet. Until a license is added, the repository should not be assumed to grant permission for reuse, modification, or redistribution.
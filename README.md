# SoftBazar — E-Commerce Backend

A full-stack-ready e-commerce backend built with Django REST Framework and PostgreSQL. SoftBazar provides REST APIs for user authentication, product management, shopping carts, order processing, eSewa payment integration, and AI-powered product summaries.

The project uses Docker Compose, Gunicorn, Nginx, and Redis to demonstrate a production-oriented backend architecture.

## Features

### Authentication and Authorization
- Custom user model with email-based authentication.
- JWT authentication using SimpleJWT.
- Role-based permissions for customers and sellers.
- Protected API endpoints.

### Product Management
- Product and category management.
- Product image uploads.
- Product search, filtering, and sorting.
- Pagination.
- Seller-specific product permissions.

### Shopping Cart and Orders
- Add, update, and remove cart items.
- User-specific shopping carts.
- Checkout and order creation.
- Database transactions and row-level locking to help prevent race conditions.
- Order history.

### Payment Integration
- eSewa sandbox payment integration.
- Payment initiation and callback handling.
- HMAC signature verification.
- Transaction status verification before marking orders as paid.

### AI Product Summaries
- AI-generated product descriptions using Ollama.
- Product information is used as input to generate summaries.

### Performance and Infrastructure
- Redis caching for product and category APIs.
- Cache invalidation when relevant product or category data changes.
- PostgreSQL database.
- Gunicorn application server.
- Nginx reverse proxy.
- Docker Compose for local service orchestration.
- HTTPS configuration for local development.
- Locust-based load testing.

## Technology Stack

| Category | Technologies |
|---|---|
| Backend | Python, Django, Django REST Framework |
| Database | PostgreSQL |
| Authentication | SimpleJWT |
| Caching | Redis |
| AI | Ollama |
| Payment | eSewa Sandbox |
| Application Server | Gunicorn |
| Reverse Proxy | Nginx |
| Containerization | Docker, Docker Compose |
| Load Testing | Locust |
| Testing | Django Test Framework, DRF API Tests |

## Architecture

```mermaid
flowchart TD
    Client[Client / API Consumer]
    Nginx[Nginx Reverse Proxy]
    Gunicorn[Gunicorn]
    Django[Django REST Framework]

    DB[(PostgreSQL)]
    Redis[(Redis Cache)]
    Esewa[eSewa Sandbox]
    Ollama[Ollama AI Service]

    Client --> Nginx
    Nginx --> Gunicorn
    Gunicorn --> Django

    Django --> DB
    Django --> Redis
    Django --> Esewa
    Django --> Ollama
```

## Project Structure

```text
softbazar/
│
├── README.md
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

## Running Locally with Docker

SoftBazar is designed to be run locally using Docker Compose. It is not currently hosted as a public API.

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

Create your local environment file:

```bash
cp .env.example .env
```

On Windows PowerShell, use:

```powershell
Copy-Item .env.example .env
```

Update `.env` with your own local configuration. Do not commit this file.

### 3. Start the services

```bash
docker compose up -d --build
```

This starts the application services:

- Django application running through Gunicorn.
- PostgreSQL database.
- Redis cache.
- Nginx reverse proxy.

### 4. Run database migrations

```bash
docker compose exec web python manage.py migrate
```

### 5. Create an administrator account

```bash
docker compose exec web python manage.py createsuperuser
```

### 6. Collect static files

```bash
docker compose exec web python manage.py collectstatic --noinput
```

### 7. Access the application

The local Nginx configuration uses:

- HTTPS: `https://localhost:8443`
- HTTP: `http://localhost:8081` (redirects to HTTPS)
- Django Admin: `https://localhost:8443/admin/`

The local HTTPS certificate is self-signed, so your browser may display a security warning.

**Note:** The AI summary feature requires an accessible Ollama instance and a downloaded model. Configure `OLLAMA_BASE_URL` and `OLLAMA_MODEL` in your environment. Payment processing uses the eSewa sandbox, not live payments.

## API Endpoints

All API endpoints use the `/api/` prefix.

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
| GET, PUT, PATCH, DELETE | `/api/products/categories/{id}/` | Manage a category |
| GET, PUT, PATCH, DELETE | `/api/products/products/{id}/` | Retrieve or manage a product |
| POST | `/api/products/images/` | Upload a product image |
| DELETE | `/api/products/images/{id}/` | Delete a product image |

### Shopping Cart

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/carts/views/` | Retrieve the current user's cart |
| POST | `/api/carts/adds/` | Add a product to the cart |
| PATCH | `/api/carts/items/{item_id}/` | Update a cart item |
| DELETE | `/api/carts/delete/{item_id}/` | Remove a cart item |

### Orders and Payments

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/orders/checkout/` | Create an order from the cart |
| POST | `/api/orders/payment/initiate/` | Initiate eSewa payment |
| GET | `/api/orders/my-orders/` | Retrieve the user's orders |
| GET/POST | `/api/orders/payment/success/` | Handle payment success callback |
| GET/POST | `/api/orders/payment/failure/` | Handle payment failure callback |

### AI Product Summary

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/ai/product/{product_id}/summary/` | Generate a product summary |

Protected endpoints require JWT authentication.

Example authorization header:

```http
Authorization: Bearer <access_token>
```

## Testing

Run the test suite using:

```bash
docker compose exec web python manage.py test --settings=config.test_settings
```

The project has previously passed a suite of **79 tests** covering application functionality.

## Load Testing

Locust is used to evaluate API performance under concurrent user activity.

Previously recorded local benchmark:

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

These results are from a local test environment. They are not a guarantee of production performance and depend on hardware, test configuration, database state, and workload.

## Environment Variables

Create a `.env` file inside `backend/` using `.env.example` as a template.

Important configuration includes:

- Django secret key and debug mode.
- PostgreSQL database credentials.
- eSewa sandbox configuration.
- Ollama URL and model configuration.

Never commit real credentials, private keys, or your local `.env` file.

## Future Improvements

- Expand automated test coverage.
- Add CI workflows using GitHub Actions.
- Improve API documentation with OpenAPI/Swagger.
- Add monitoring and structured logging.
- Further optimize database queries and caching.
- Add frontend integration.

## Project Status

SoftBazar is an ongoing backend engineering project focused on REST API development, database design, payment integration, caching, containerization, and performance testing.

## License

A license has not yet been specified.
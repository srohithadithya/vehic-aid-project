# 🚗 Vehic-Aid Platform

Vehic-Aid is a comprehensive vehicle assistance platform connecting vehicle owners with service providers. It features a Django backend, a Next.js Admin Panel, a Provider Portal, and a Customer Web App.

## 📚 Documentation

All documentation has been consolidated into the `docs/` directory:

- **[Developer Guide](docs/DEVELOPER_GUIDE.md)**: Setup, installation, and quick start instructions.
- **[Integration Guide](docs/INTEGRATION_GUIDE.md)**: Detailed API documentation, authentication flows, and system architecture.
- **[Deployment Guide](docs/DEPLOYMENT_GUIDE.md)**: Instructions for deploying to production (Docker, Nginx, etc.).
- **[Walkthrough](docs/WALKTHROUGH.md)**: A tour of the completed features and user flows.

## 🚀 Quick Start

### Prerequisites
- Docker & Docker Compose
- Node.js (v18+)
- Python 3.11+

### Running the Platform

1.  **Start Backend & Infrastructure**
    ```bash
    cd 01_backend
    docker-compose up -d
    ```

2.  **Start Web Applications**
    Open three separate terminals:

    *Admin Panel (Port 3000)*
    ```bash
    cd web-admin-panel/admin
    npm run dev
    ```

    *Provider Portal (Port 3001)*
    ```bash
    cd web-admin-panel/provider-app
    npm run dev
    ```

    *Customer App (Port 3002)*
    ```bash
    cd web-admin-panel/customer-app
    npm run dev
    ```

3.  **Access the Apps**
    - Admin Panel: [http://localhost:3000](http://localhost:3000)
    - Provider Portal: [http://localhost:3001](http://localhost:3001)
    - Customer App: [http://localhost:3002](http://localhost:3002)
    - Backend API: [http://localhost:8000/api/v1/](http://localhost:8000/api/v1/)

## 🛠️ Project Structure

```
vehic-aid-project/
├── 01_backend/             # Django REST Framework API
├── web-admin-panel/
│   ├── admin/              # Admin Dashboard (Next.js)
│   ├── provider-app/       # Service Provider Portal (Next.js)
│   └── customer-app/       # Customer Web App (Next.js)
├── docs/                   # Documentation
└── docker-compose.yml      # Infrastructure orchestration
```

## 🧪 Testing

- **Backend**: `docker exec vehicaid_web pytest`
- **Frontend**: `npm test` (in respective app directories)

---
**Status**: ✅ Production Ready
**Version**: 1.0.0

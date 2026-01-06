# 🚗 Vehic-Aid: AI-Powered Roadside Assistance Platform

**A next-generation, agentic platform connecting stranded motorists with nearby service providers.**

![Logo](web-admin-panel/admin/public/logo.png)

## 🌟 Executive Summary

Vehic-Aid is an intelligent **Command Center** for roadside assistance. It leverages **Agentic AI** to coordinate service requests, ensuring the fastest possible response time by dynamically ranking providers based on real-time location and availability.

The platform includes a **High-End "Cosmic Glass" Admin Panel** for operators to monitor the entire ecosystem with subscription intelligence, automated dispatching, and live revenue tracking.

---

## ⚡ Quick Start (Docker Verification)

1. Navigate to the infrastructure directory:
   ```powershell
   cd infrastructure
   ```

2. Start the verification environment:
   ```powershell
   docker-compose -f docker-compose.verify.yml up --build -d
   ```

## Services & Credentials

### **Web Admin Panel**
- **URL**: [http://localhost:3002/login](http://localhost:3002/login)
- **Username**: `admin`
- **Password**: `admin123`

### **Command Center (Backend Admin)**
- **URL**: [http://localhost:8001/admin/](http://localhost:8001/admin/)
- **Username**: `admin`
- **Password**: `admin123`

### **API Documentation**
- **Swagger/OpenAPI**: [http://localhost:8001/api/docs/](http://localhost:8001/api/docs/)

---

## 🚀 Key Features

### 🧠 Smart Agentic Dispatch
- **Intelligent Ranking**: Uses **Haversine Distance** algorithms to find the nearest valid provider.
- **Automated Coordination**: `BookingAgent` manages the lifecycle from request -> dispatch -> confirmation.
- **Auto-Escalation**: Background tasks monitor stuck requests and re-dispatch automatically.

### 🎨 Cosmic Glass Admin Panel
- **Premium UI**: Deep midnight blue theme with neon accents and frosted glass effects.
- **Live Dashboard**: Interactive visualizations (Recharts) for Revenue Velocity and Active Users.
- **Subscription Analytics**: Dedicated insights page for MRR (Monthly Recurring Revenue) and plan churn.

### 🇮🇳 Indian Market Localization
- **Compliance**: Automated SMS reminders for **Insurance** and **PUC** expiry.
- **Languages**: Multilingual support for 8+ Indian languages (Hindi, Tamil, Telugu, etc.).
- **Payments**: Integrated **Razorpay** for seamless UPI and Card transactions.

### 📱 IoT & Real-Time Tracking
- **Connected Vehicle**: Simulates IoT device heartbeats for vehicle health monitoring.
- **Live Updates**: WebSocket integration for real-time status changes.

---

## 🛠️ Technology Stack

### Backend (The Core)
- **Framework**: Django 5.0 (Python) with Django REST Framework.
- **Database**: PostgreSQL 14 (Strictly Enforced).
- **Async**: Daphne + Channels (WebSockets).
- **Task Queue**: Celery + Redis.
- **Security**: Full API permission audit (IsAdminUser/IsAuthenticated).

### Frontend (The Face)
- **Framework**: Next.js 15 (App Router).
- **Styling**: Tailwind CSS + shadcn/ui.
- **Components**: Lucide Icons + Framer Motion.
- **Charts**: Recharts.

### Integrations
- **Payments**: Razorpay.
- **SMS**: Fast2SMS (simulated wrapper).
- **Maps**: OpenStreetMap / Google Maps integration.

---

## 📂 Project Structure
- `backend/`: Django REST Framework API
- `web-admin-panel/`: Next.js Admin Dashboard
- `infrastructure/`: Docker & Deployment configurations

## 🔒 Security & Privacy
- **Permission Audit**: Strict IsAuthenticated/IsAdminUser checks on all sensitive endpoints.
- **Audit Logging**: Tracks all critical admin actions.
- **Data Privacy**: PII masking in logs and secure user profile abstractions.

---

**Built with ❤️ for the Future of Roadside Assistance.**

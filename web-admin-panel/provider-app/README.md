# 🚗 Vehic-Aid Provider Portal

Service provider dashboard for managing roadside assistance requests.

## Features

- 🔐 Provider authentication
- 📊 Real-time dashboard with statistics
- 📋 Service request management
- ✅ Accept/Complete requests
- 💰 Earnings tracking
- 🟢 Availability toggle
- 📍 Location updates

## Getting Started

### Install Dependencies

```bash
npm install
```

### Run Development Server

```bash
npm run dev
```

The app will run on [http://localhost:3001](http://localhost:3001)

### Test Credentials

```
Username: provider1
Password: password123
```

## Tech Stack

- **Framework:** Next.js 16.0.3
- **Language:** TypeScript
- **Styling:** Tailwind CSS 4
- **HTTP Client:** Axios
- **Authentication:** JWT tokens

## API Integration

The provider portal connects to the Vehic-Aid backend API at `http://localhost:8000/api/v1`

### Key Endpoints

- `POST /users/token/` - Provider login
- `GET /services/admin/bookings/` - Fetch service requests
- `PUT /services/provider/update/{id}/` - Update request status

## Project Structure

```
provider-app/
├── app/
│   ├── dashboard/        # Provider dashboard
│   ├── login/            # Login page
│   ├── layout.tsx        # Root layout
│   └── page.tsx          # Home page (redirects to dashboard)
├── components/           # Reusable components
├── lib/
│   └── api.ts           # API client with JWT auth
└── package.json
```

## Development

- Port: 3001
- API URL: http://localhost:8000/api/v1
- Token Storage: localStorage (provider_access_token)

## Features Roadmap

- [x] Authentication
- [x] Dashboard with stats
- [x] Service request list
- [x] Accept/Complete requests
- [x] Availability toggle
- [ ] Real-time location updates
- [ ] Earnings details page
- [ ] Settings page
- [ ] Push notifications
- [ ] Chat with customers

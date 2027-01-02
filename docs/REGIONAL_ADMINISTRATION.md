# Regional Administration

VehicAid can be run by one national team or by regional teams that each own a
state or city. This guide covers how regions are recorded, what each kind of
admin can do, and the admin API behind the dashboard.

## How regions are recorded

| Record | Where the region comes from |
|---|---|
| Booking (`ServiceRequest.city/state`) | Parsed on save from the Google `formatted_address` in `location_name` (`apps/services/regions.py`). Bookings made from raw coordinates stay blank. |
| Provider (`ServiceProvider.city/state`) | Set by the provider in the Provider app profile, or by an admin on the **Providers** page. |
| Customer | Not stored. A customer belongs to a region when they have booked there. |

States are validated against the 28 states and 8 union territories of India.
Common old names (Orissa, Pondicherry, NCT of Delhi…) are normalised.

Migration `services/0020` backfills the region on existing bookings.

## Admin roles

| Role | How to create | Sees | Can do |
|---|---|---|---|
| **Super admin** | `is_superuser` | Everything, with an optional region/plan filter | Everything, plus assign regions on **Team & Regions** |
| **National admin** | `is_staff`, no managed state | Everything, with an optional region/plan filter | Verify, suspend and reassign providers anywhere |
| **Regional admin** | `is_staff`, `managed_state` set (and optionally `managed_city`) | Only their region: dashboard, users, bookings, payments, providers, leaderboards | Verify and suspend providers in their region. Can only move providers within their region. |

Regional admins cannot widen their view. The backend ignores a `state`/`city`
query parameter that points outside their region (`AdminScope` in
`apps/services/admin_views.py`). Opening a customer or provider outside the
region returns `404`. National reports that are not split by region yet
(IoT fleet, subscription analytics) return `403` and are hidden in the sidebar.

> Give regional admins **no Django-admin model permissions**. The Django admin
> at `/admin/` is not filtered by region. They should use the web admin app only.

### Assigning a region

1. Create the staff account in the Django admin (`is_staff` ticked, no superuser).
2. A super admin opens **Team & Regions** in the web admin and picks a state,
   optionally a city. Leave the state as *National* for full access.

The change takes effect on the admin's next page load.

## Provider administration

The **Providers** page lists providers in the admin's scope with tabs for
*Awaiting verification*, *Verified* and *Suspended*.

- **Verify / Unverify**: only verified providers are offered jobs.
- **Suspend**: deactivates the account and takes the provider offline at once.
  **Reactivate** restores the account. The provider chooses when to go online again.
- **Region**: click a provider's region to move them. Regional admins can only
  pick their own state (and city, when locked to one).

Changes are recorded by `django-auditlog` with the acting admin.

## Dashboard

The dashboard, users, bookings and payments pages share one filter bar:
**state → city → plan**. The choice is remembered between pages. The dashboard adds:

- customer / provider / awaiting-verification counts for the current scope;
- a user-type switch (all, customers, providers);
- **Top Customers** (by spend) and **Top Providers** (by jobs, rating or earnings) leaderboards;
- a drill-down page per user at `/users/view?id=<id>`: profile, spend or earnings, bookings/jobs and payments.

Growth figures compare calendar months and take the year into account.

## Admin API

All endpoints need an admin (`is_staff`) JWT. Every list accepts
`?state=&city=&plan=`. For regional admins their own region always applies.

| Method & path | Purpose |
|---|---|
| `GET /services/admin/me/` | Signed-in admin and their region lock |
| `GET /services/admin/filters/` | Regions (states with cities) and plan names for the filter bar |
| `GET /services/admin/dashboard-stats/` | Scoped bookings, providers, users, revenue, growth, recent activity |
| `GET /services/admin/leaderboard/?limit=5` | Top customers and providers (limit 1–50) |
| `GET /services/admin/users/` | Users in scope with role and region |
| `GET /services/admin/users/<id>/` | Customer or provider drill-down |
| `GET /services/admin/bookings/` | Bookings in scope |
| `GET /services/admin/payments/` | Payments in scope |
| `GET /services/admin/providers/?status=pending\|verified\|suspended` | Provider administration list |
| `PATCH /services/admin/providers/<id>/` | Body: any of `is_verified`, `is_active`, `state`, `city` |
| `GET /services/admin/team/` | Staff accounts (super admin only) |
| `PATCH /services/admin/team/<id>/` | Body: `managed_state`, `managed_city`. An empty state gives national access (super admin only). |

Providers set their own region with `PATCH /users/profile/` (`city`, `state`).
An unknown state returns `400`.

## Tests

`backend/apps/services/tests/test_admin_regions.py` covers address parsing,
filters, leaderboards, drill-down, regional lock-down (no cross-region reads or
writes), provider actions and team permissions.

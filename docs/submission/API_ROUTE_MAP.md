# Actual API route map — M13

23 operations. Generated from running FastAPI/OpenAPI parity; static/docs utilities excluded.

| Method | Path | Auth | Success |
|---|---|---|---|
| GET | /health | public | 200 |
| GET | /ready | public | 200 |
| POST | /api/sessions/{session_id}/bookings | MaxInitData | 200, 201 |
| POST | /api/sessions/{session_id}/waitlist | MaxInitData | 200, 201 |
| DELETE | /api/waitlist/{entry_id} | MaxInitData | 200 |
| POST | /api/bookings/{booking_id}/cancel | MaxInitData | 200 |
| POST | /api/offers/{offer_id}/accept | MaxInitData | 200 |
| POST | /api/offers/{offer_id}/decline | MaxInitData | 200 |
| POST | /api/admin/sessions/{session_id}/cancel | MaxInitData | 200 |
| POST | /integrations/max/webhook | MaxWebhookSecret | 200 |
| GET | /api/me/bookings | MaxInitData | 200 |
| GET | /api/me/bookings/{booking_id} | MaxInitData | 200 |
| GET | /api/me/bookings/{booking_id}/pass | MaxInitData | 200 |
| POST | /api/me/bookings/{booking_id}/pass | MaxInitData | 200 |
| GET | /api/check-in/sessions/{session_id} | MaxInitData | 200 |
| POST | /api/check-in/sessions/{session_id} | MaxInitData | 200, 201 |
| GET | /api/admin/organizations | MaxInitData | 200 |
| GET | /api/admin/organizations/{organization_id}/venues | MaxInitData | 200 |
| GET | /api/admin/organizations/{organization_id}/sessions | MaxInitData | 200 |
| POST | /api/admin/organizations/{organization_id}/sessions | MaxInitData | 200, 201 |
| GET | /api/admin/sessions/{session_id} | MaxInitData | 200 |
| GET | /api/admin/sessions/{session_id}/participants | MaxInitData | 200 |
| POST | /api/admin/sessions/{session_id}/publish | MaxInitData | 200 |

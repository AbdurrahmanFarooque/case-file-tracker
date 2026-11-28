# Project context: High Court Case File Tracker

Last updated: 28 November 2026. Status: planning finished, build not started (next step is Phase 0).

## How to use this file

Treat everything under "Settled decisions" as agreed and do not re-open it unless I ask. If a request conflicts with a decision, say so before proceeding. Items marked **(proposal)** are suggested defaults, open to change. Keep answers concise and practical, and ask at most one question at a time. Write code to the conventions in section 9.

## 1. What we are building

A web app that tracks the current location of **physical High Court case files**, shows a timeline of where each file has been, and lets authorised staff send files in batches to another location, with the receiving staff confirming receipt. The app does not own case data. It reads case details from the court's existing case database (read-only) and stores only where each file is and how it got there.

## 2. Settled decisions

**Roles and permissions**
- No "owner" concept. The right to send a file comes from being **assigned to the location where the file currently is**.
- Three roles, held in Keycloak: `viewer`, `staff`, `system_admin`. Location assignments and movement rules live in **our database**, never in Keycloak. A user with no recognised role gets no access.
- Every logged-in user can look up any file. No extra visibility restrictions for now.
- Staff can register unplaced files at their own assigned locations. System admins can register anywhere and correct locations.

**Transfers**
- A transfer is a batch of files from one location to one destination location, with a human-readable batch number such as `TRF-2026-000123`.
- A file is in one of three states: `UNPLACED`, `AT_LOCATION`, `IN_TRANSIT`. Starting a transfer makes files `IN_TRANSIT`. Confirming receipt makes them `AT_LOCATION` at the destination.
- While in transit, the sender's location stays responsible, and the file cannot join another transfer.
- **Anyone assigned to the destination can confirm.** An optional "attention of" user is only a label. Record the actual confirming user.
- Batches are all-or-nothing, with per-file error reasons. Maximum 500 files per batch.
- Confirmation covers the whole batch in release 1.
- There is no "return location" feature. Lookup and timeline are the only way to find a file. Moving a file back is a normal transfer.

**Rules and history**
- Movement between locations is controlled by admin-configurable **flow rules** (permitted pairs of from and to location). Default is deny. Rule changes are audited.
- History is **append-only**. Mistakes are fixed with a compensating event and a mandatory reason. Nothing is edited or deleted.
- Locations are flat (no hierarchy) and never deleted, only deactivated.

**Identifiers**
- CNR: eCourts format, 16 letters and digits. High Court CNRs start with the court's own code (for example `DLHC01`), then a 6-digit serial, then the year. Validate format only, never a checksum. Keep the check in one place so it can change. Normalise input by stripping spaces and hyphens and uppercasing. Test data uses made-up CNRs in this format. The format comes from a private site and still needs confirming against the court's data.
- An appeal has its own CNR, so it is a separate case with its own physical file.
- `physical_file` has its own UUID, separate from the CNR. One physical file per CNR for now, but lookup returns a list.
- The court prints **no QR codes today**. Release 1 uses typed or pasted CNRs. Later QR labels will encode the physical file UUID, with the CNR printed beside it.

**Scale (planning assumptions)**
About 5 million physical files, up to 50,000 files moved per day at peak, about 300 concurrent users, history kept indefinitely.

## 3. Stack

| Layer | Choice |
|---|---|
| Web | Next.js (App Router), TypeScript, Tailwind CSS, shadcn/ui |
| Web data and forms | TanStack Query, React Hook Form with Zod, typed client generated from the FastAPI OpenAPI schema (`openapi-typescript` or `orval`) |
| API | FastAPI, Python 3.12+, Pydantic v2 |
| Data access | **SQLAlchemy 2.0 (async)** with Alembic. Not SQLModel. Keep Pydantic schemas separate from database models. |
| Database | PostgreSQL 16+ (`pg_trgm`, monthly partitioning, triggers) |
| Login | Keycloak (OIDC, authorisation code with PKCE). The court is integrating Keycloak. |
| Next.js auth | Auth.js with the Keycloak provider, session in an httpOnly cookie, access token forwarded to FastAPI **(proposal)** |
| Token checks | PyJWT with the realm's public keys (JWKS), in a thin in-house dependency, not a third-party Keycloak wrapper **(proposal)** |
| Translations | `next-intl`, English first |
| Dev and test | Docker Compose (Postgres, Keycloak with an exported realm, API, web), pytest, Playwright with axe accessibility checks |
| Deployment | Caddy or Nginx reverse proxy, inside India (NIC or equivalent). No Redis or queue until notifications exist. |

## 4. Architecture in one paragraph

The browser talks only to Next.js. Next.js signs the user in through Keycloak and sends the access token to FastAPI. FastAPI validates the token (signature, issuer, audience, expiry), reads the role from the `realm_access` claim, and then checks location assignments and flow rules in the app database on **every request**. The court's case database is reached only through a read-only **case repository** interface. In development it is backed by a demo `case_master` table, and in production it can point at the real database or an API.

## 5. Data model

```
case_master (EXISTING in production, demo copy in dev, READ-ONLY)
  cnr (PK, text), case_type, case_number, case_year,
  petitioner, respondent, filing_date, status

physical_file
  id (PK, uuid), cnr (text, no FK to case_master), label,
  status ENUM[UNPLACED, AT_LOCATION, IN_TRANSIT],
  current_location_id NULL, version INT, created_at

location            id, name UNIQUE, type, is_active, created_at
app_user            id, keycloak_sub UNIQUE, display_name, email, is_active
user_location       user_id, location_id
location_flow_rule  from_location_id, to_location_id, is_enabled  (PK on the pair)
flow_rule_audit     id, changed_by, from_location_id, to_location_id, change, created_at

transfer
  id, batch_no UNIQUE, from_location_id, to_location_id,
  attention_of_user_id NULL, remark NULL, initiated_by,
  status ENUM[INITIATED, COMPLETED], created_at, completed_at NULL, confirmed_by NULL

transfer_item
  transfer_id, physical_file_id, status, received_by NULL, received_at NULL, note NULL

custody_event       (APPEND-ONLY, powers the timeline)
  id (bigint), physical_file_id, event_type, from_location_id NULL,
  to_location_id NULL, user_id, transfer_id NULL, reason NULL, created_at
```

Event types: `INITIAL_PLACEMENT`, `TRANSFER_INITIATED`, `RECEIVED`, `ADMIN_CORRECTION`. Reserved statuses for later: `PARTIALLY_RECEIVED`, `CANCELLED`, `REJECTED`.

**Integrity rules**
- `custody_event`: `UPDATE` and `DELETE` revoked for the application's database role, and blocked by a trigger.
- `physical_file.status` and `current_location_id` are a cached copy of the latest events, changed only in the same transaction that writes the event.
- Batch transfers lock the selected `physical_file` rows with `SELECT ... FOR UPDATE` in a fixed order (avoids deadlocks), in one transaction. `version` gives optimistic locking on top.
- A partial unique index on `transfer_item` allows a file in at most one active transfer.
- Indexes: `physical_file(cnr)` (plus a trigram index for partial search), `custody_event(physical_file_id, created_at)`. Partition `custody_event` by month.

## 6. API surface (first draft)

```
GET   /api/files/{cnr}                   status, current location, case details
GET   /api/files/{cnr}/timeline          ordered custody events
POST  /api/files/register                initial placement (single or bulk)
POST  /api/transfers                     CNRs, to_location, attention_of, remark
GET   /api/transfers/outgoing | incoming
GET   /api/transfers/{id}                detail, printable handover slip
POST  /api/transfers/{id}/confirm
GET   /api/locations/me
GET   /api/locations/{id}/destinations   allowed destinations per flow rules

GET/POST/PATCH  /api/admin/locations
GET/PUT         /api/admin/users/{id}/locations
GET/PUT         /api/admin/flow-rules
GET             /api/admin/reports/unconfirmed
POST            /api/admin/files/{cnr}/correct   compensating event, reason required
```

Screens: Login, Lookup with timeline, New transfer, Transfers (outgoing and incoming, detail, slip), Register files, Admin (locations, assignments, flow rules, unconfirmed report).

## 7. Security, hosting and accessibility (GIGW 3.0)

- External security audit and clearance (NIC, STQC or CERT-In empanelled) before production, repeated yearly. Build against OWASP Top 10 and ASVS.
- Keycloak provides MFA and brute-force protection. The app stores no passwords. Ask the court whether a login captcha is required.
- Database accepts connections only from the API host, over TLS. HTTPS with HSTS, secure httpOnly cookies, no server version banners, error pages that show no code.
- Logs kept 180 days. Off-site backups. Hosting in India.
- WCAG 2.1 Level AA. The timeline must read as an ordered text list for screen readers.

## 8. Build plan (vertical slices)

0. **Setup:** repo, Docker Compose, Alembic, demo `case_master` with generated CNRs, Keycloak login end to end, token validation, seeded realm export.
1. **Administration:** locations, staff assignments, flow rules with audit.
2. **Lookup and timeline:** CNR normalisation, custody events, timeline component.
3. **Registering files:** single, pasted list, CSV, with row-level errors. Bulk path uses `COPY` into staging.
4. **Transfers and receipts:** single, then batch. Batch numbers, flow-rule checks, handover slip, unconfirmed report.
5. **Hardening:** append-only enforcement, concurrency tests, load test at the planning volumes, WCAG checks, Playwright flows, pre-audit security review.
6. **Audit and go-live** (external).

**Release 2:** QR labels and scan-to-select (`html5-qrcode` or ZXing), reject and cancel, per-file confirmation, reminders and escalation, lost files, restricted visibility, reconciliation audits, supervisor role, linking appeals to lower-court records.

## 9. Conventions for code and answers

- Keep business rules in a service layer, not in route handlers. Route handlers validate input and call services.
- All writes that change a file's state happen in one transaction with the matching `custody_event`.
- Never expose database models directly in API responses. Use Pydantic schemas.
- Authorisation is checked server-side on every request. Never trust the front end for permissions.
- Use async SQLAlchemy throughout. Name migrations clearly. Never edit an applied migration.
- Tests cover the rules above first: flow rules, locking and concurrency, all-or-nothing batches, append-only enforcement, permission checks per role.
- Use plain, simple language in user-facing text. Dates and times are stored in UTC and shown in the court's local time.
- When I ask for code, give complete files for new modules and focused diffs for changes. State any assumption in one line.

## 10. Open items (waiting on the court)

- Confirm the real CNR format, and where the case table lives (same database or not), plus a read-only account.
- Keycloak details: realm and client setup, how roles are assigned, whether accounts come from the court's directory.
- Real list of locations, staff per location, and allowed movements.
- Hosting decision and the security auditor contact.
- Second interface language.
- Whether outside staff (for example a scanning vendor) get Keycloak accounts limited to one location.
- Whether the unconfirmed transfers report is for system admins only (assumed) or needs a supervisor role.
- Real file, staff and transfer volumes, to replace the planning assumptions.

## 11. Known risks to keep in mind

Filling the system with millions of existing files is a large manual job. With no QR labels, files are identified by typing, so show case details on every selection and receipt so mistakes are visible. Physical handovers can happen without the system being updated, which is why the unconfirmed transfers report exists. Security audit lead time and hosting limits can delay go-live.

# PRD — PARIS Compliance AI

## Original Problem Statement
Portfolio project targeting **Fleet Management Limited** (Andheri, Mumbai — Graduate Software Engineer role) that showcases maritime-domain awareness + modern web stack (React + FastAPI + MongoDB) + Generative AI (Claude Sonnet 4.6 via Emergent LLM key).

User choices:
- Project **b) AI Maritime Compliance Assistant**
- Design vibe: **Maritime professional** (deep navy + brass, radar cockpit feel)
- JWT-based auth (fleet_manager / captain / compliance_officer)
- Wow features: AI Risk Score · PDF Export · Live Ship Map · AI Chat · Analytics · Dark Mode
- File & Media storage integration (local disk)

## Architecture
- **Backend** — FastAPI, Motor MongoDB, PyJWT + bcrypt, `emergentintegrations.llm.chat.LlmChat` (claude-sonnet-4-6), pypdf + aiofiles for storage.
- **Frontend** — React 19, React Router 7, Tailwind, Recharts, react-simple-maps, lucide-react, sonner.
- **Auth** — httpOnly cookie + Bearer token fallback.
- **File storage** — local disk `/app/backend/uploads`, served through `/api/files/{id}` with 15MB cap and mime whitelist.

## User Personas
- Fleet Manager — global view, can add ships.
- Captain — inspects own vessel, uploads reports & evidence.
- Compliance Officer — read-only + upload.

## Core Requirements
1. JWT auth (register/login/logout/me).
2. Fleet dashboard: KPIs, world map (risk markers), fleet roster.
3. Ship detail: risk gauge, photo, certificates, inspection history, PDF export.
4. Upload inspection: paste text OR upload PDF → real Claude extraction with structured deficiencies + risk score.
5. Multi-turn AI chat with session history.
6. Analytics dashboard: category / severity / risk trend / top ports.
7. File & media storage: PDF reports (auto-analyzed), ship photos, certificates, deficiency evidence photos.

## Implemented (2026-01-11)
### v1 — MVP
- Full backend: auth, /ships, /reports, /chat, /analytics.
- Seed: 8 ships worldwide + 2 pre-analyzed PSC reports (10 deficiencies).
- Maritime UI: Chivo + Inter + JetBrains Mono, deep navy #060B19 + brass #D4AF37, grain overlay, radar pulse markers.
- Live world map + Claude Sonnet 4.6 integration (structured extraction + multi-turn chat).
- Print-to-PDF export.
- Testing agent: 100% pass.

### v1.1 — File & Media Storage
- Local disk storage backend (/api/files/upload, GET, DELETE, list).
- Auto PDF/txt → AI analysis pipeline (/api/reports/analyze-pdf using pypdf).
- Ship profile photos (/api/ships/{id}/photo).
- Statutory certificates attachment (/api/ships/{id}/certificates POST + DELETE).
- Per-deficiency evidence uploads (/api/reports/{id}/deficiencies/{i}/evidence).
- UI: dropzone PDF mode on /upload with source-file link; ship photo panel; certificate manager; evidence attach on each deficiency row.
- Testing agent: 14/14 backend + frontend 100% pass.

### v1.2 — Sign in with Google (Emergent-managed OAuth)
- Backend endpoint `POST /api/auth/google/session` — exchanges Emergent session_id for our own JWT.
- Upserts user by email; on first Google sign-in, creates row with `auth_provider="google"`, empty `password_hash`, default role `captain`.
- Session_id validated via Pydantic `constr(min_length=1)` — blank/whitespace fails fast at 422.
- Frontend: synchronous `location.hash.includes("session_id=")` check in `AppRouter` renders `AuthCallback` before any /me race; `AuthProvider` skips /me during callback.
- Google buttons on `/login` ("Continue with Google") and `/register` ("Sign up with Google") with proper multicolor Google icon and maritime styling.
- Testing agent: **10/10 backend (pytest with httpx mock) + 5/5 frontend** — 100% pass, no regressions to existing JWT flow.

## Prioritized Backlog
- **P2**: Role checks on photo/certificate/evidence mutation endpoints.
- **P2**: Deficiency close-out workflow (mark closed, evidence gated).
- **P2**: Streaming chat responses (SSE).
- **P3**: SendGrid alerts on critical deficiencies / expiring certs.
- **P3**: Public shareable ship-profile link for auditors.
- **P3**: SOLAS/MARPOL RAG regulation library.
- **P3**: Move to S3/Cloudinary when moving to prod.

## Next Tasks
1. Deficiency close-out (mark closed + evidence gating).
2. Role-based mutation guards on file/photo/cert endpoints.
3. Streaming chat.

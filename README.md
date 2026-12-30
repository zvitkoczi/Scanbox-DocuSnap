# Scanbox-DocuSnap

See [ARCHITECTURE.md](./ARCHITECTURE.md) for the full design. This file is a quick guide
for running it locally and for the current status. For installing the Home Assistant
add-on, see [DOCS.md](./DOCS.md).

## Installing the Home Assistant add-on

The `config.yaml` + `Dockerfile` + `run.sh` at the repo root define an installable Home
Assistant add-on ("Scanbox-DocuSnap"). Install: **Settings → Add-ons → Add-on Store → ⋮ →
Repositories**, add `https://github.com/zvitkoczi/Scanbox-DocuSnap`; the add-on then
appears in the store, ready to install and configure (see [DOCS.md](./DOCS.md) for what
each option means).

## Status (MVP)

Built and **tested** (20 automated backend tests, pytest + respx, see `backend/tests/`,
plus extensive live testing against a real Home Assistant instance, see below):

- Backend (FastAPI + SQLModel + SQLite): document and meter photo upload, listing, detail
  view, marking actions done, calling Home Assistant's `ai_task.generate_data`,
  `calendar.create_event`, and pushing sensor state.
- Frontend (React + TypeScript + Vite + Tailwind, PWA basics): Scan / Documents / Meters
  views, mobile-optimized, manually click-tested in a browser.

**Live-verified and configured against a real Home Assistant instance** (2026-12-30):

1. **Google Gemini integration** set up (the user pasted the API key themselves, not
   Claude), entity: `ai_task.google_ai_task_2` (model: `gemini-3.1-flash-lite`). Using Home
   Assistant's Developer Tools → Actions, with real `ai_task.generate_data` calls against a
   synthetic test invoice photo, confirmed: the `structure` schema, the `media-source://`
   image attachment, and the `text`/`number` selector fields all come back exactly in the
   shape `backend/app/ai_task.py` expects — **the document-analysis code works against this
   entity without any changes**.
2. **Local Calendar integration** created: `calendar.dokumentum_teendok` (the user's
   existing instance still uses this Hungarian-named entity; new installs default to
   `calendar.document_todo`, see the open question below). Live testing surfaced **two real
   bugs, both fixed**:
   - `end_date` is **exclusive** — a one-day event with `start_date == end_date` is
     rejected by Home Assistant. Fixed: `end_date = start_date + 1 day`.
   - Home Assistant **returns no event ID**, and this version has **no
     `calendar.delete_event` action at all** (confirmed via the action picker). Calendar
     sync is therefore **one-way** (create only) — marking an item done in the app does not
     remove the calendar event. This is a documented limitation, not a bug.
3. The Hailo-Ollama (`qwen3:1.7b`) add-on was started (it had been stopped, which caused
   the original "Failed to connect" error), but it's still a **text-only, non-vision**
   model — use the Gemini entity above for document/meter image analysis, not this one.
4. **A full upload through the real backend, live**: temporarily installed Python 3 inside
   the Home Assistant SSH add-on's container, copied the backend code over, and running it
   on the user's own Home Assistant host with a real long-lived access token (revoked again
   right after the test) **successfully completed a full document and meter upload**: the
   image was saved into Home Assistant's `/media`, Gemini read its content correctly, and
   the meter reading actually showed up in a `sensor.villanyora_allas` entity. Along the
   way it turned out the Supervisor token alone is **not enough** to reach the Core API
   unless the add-on config allows it (`homeassistant_api: true` — see ARCHITECTURE.md
   section 2). Everything from the test was cleaned up afterwards (Python 3 removed, test
   files deleted, test token revoked) — the **one thing left on purpose**: the
   `sensor.villanyora_allas` entity still shows the test photo's value, which the first
   real meter upload will overwrite.
5. **The add-on is actually installed and running on the user's Home Assistant, live**: the
   repository was made public (with the user's approval — Supervisor can only clone a
   public repo), added as an add-on repository, installed, configured
   (`ai_task.google_ai_task_2` in both AI Task fields), and started. All three views (Scan,
   Documents, Meters) work correctly through the Ingress web UI. This surfaced **two more
   real bugs, both fixed**:
   - The Vite build produced **absolute** (`/assets/...`) paths, which hit the domain root
     instead of the correct Ingress path prefix → 404. Fixed with `base: './'` in
     `vite.config.ts` (and the same fix for `manifest.json`'s `start_url`/`icons`).
   - The frontend's own API calls (`api.ts`, and `DocumentDetail`'s image `src`) also used
     **absolute** `/api/...` paths, with the same 404 effect → fixed by making them relative
     (`api/...`).
   - After each fix, the add-on was rebuilt, updated, and re-verified live.
6. **Renamed to Scanbox-DocuSnap and translated to English** (0.2.0): the app, the add-on
   config, the docs, and the UI were renamed/translated per the user's request (repo name,
   app name, README, and the rest of the codebase should be English, with the add-on feeling
   production-ready). Added `translations/en.yaml` so every configuration option shows clear
   help text in the add-on's own Configuration UI. Changing the add-on `slug` (`irattar` →
   `docusnap`) makes this a new add-on from Supervisor's point of view, so the old install
   was uninstalled and the new one installed, configured (same AI Task entity, and the
   already-existing `calendar.dokumentum_teendok` entity, not the new English default), and
   started — verified live, all English, no errors. The only intentional exception is the
   AI Task prompts/field descriptions in `ai_task.py`, which stay in Hungarian since the app
   analyzes the user's own Hungarian-language mail.

**Not yet tested**:

- Camera access inside the Home Assistant Ingress iframe on iOS Safari.
- An actual photo upload from a phone through the Ingress web UI (the GET-based document
  list works, but the automated browser couldn't drive the multipart upload because the
  camera input sits inside a nested iframe the automation tooling couldn't reach) — worth
  trying from your phone.

## Running locally

Backend:

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
AI_TASK_ENTITY_DOCUMENT=ai_task.google_ai_task_2 AI_TASK_ENTITY_METER=ai_task.google_ai_task_2 \
HA_URL=http://homeassistant.local:8123 HA_TOKEN=<long-lived-token> \
.venv/bin/uvicorn app.main:app --port 8010
```

(You create the `HA_TOKEN` yourself in your Home Assistant profile: Profile → scroll down →
Long-lived access tokens. This is also something you need to do yourself — Claude never
generates or supplies API keys/tokens.)

Tests:

```bash
cd backend
.venv/bin/pytest -q
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

The Vite dev server proxies `/api` to `http://127.0.0.1:8010` (see `vite.config.ts`), so
everything works at `http://localhost:5173` in the browser as long as the backend is also
running.

## Next steps

1. Try it from your phone: open Scanbox-DocuSnap from the Home Assistant sidebar or
   Settings → Apps, and photograph a real document or meter — this is the one part that
   couldn't be tested from here in an automated way.
2. If you want working deep links from calendar events, set `app_base_url` in the add-on's
   configuration (currently empty).
3. Optional: rename the existing `calendar.dokumentum_teendok` entity (or create a fresh
   `calendar.document_todo` one) if you'd like the calendar entity name to match the new
   English default.

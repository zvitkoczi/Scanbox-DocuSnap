# Document scanner and categorizer system — architecture plan

Status: **MVP implemented, packaged as a Home Assistant add-on ("Scanbox-DocuSnap"),
renamed/translated to English throughout, and actually installed/running on the user's
live Home Assistant instance (v0.2.0) — see [README.md](./README.md) for running it and
[DOCS.md](./DOCS.md) for installing it. The only remaining step is trying a real photo
upload from a phone.**

## 1. Goal and use cases

1. **Document intake**: a letter/bill/notice photographed on a phone → AI categorizes it,
   summarizes it (short + detailed), stores the photo and the extracted content, and
   determines whether it needs action. If it does, the system automatically creates a HA
   calendar event that links back to the document.
2. **Meter reading**: a photo of an electricity/gas/water meter → AI recognizes the meter
   type and the reading, stores it as a time series, and pushes it into a Home Assistant
   entity (Energy Dashboard / long-term statistics).
3. Replacing the previous solution (a small personal webpage → Dropbox + Google Sheet) with
   a standalone, professional, self-hosted system.

## 2. Hosting form: Home Assistant Add-on

The system runs as a **private Home Assistant add-on** on the Raspberry Pi 5, in a
Supervisor-managed Docker container, reached through **Ingress**.

This decision builds on the existing infrastructure:

- **Auth comes for free**: Ingress inherits Home Assistant's own login (and 2FA) — no need
  to build a separate auth layer. The Cloudflare Tunnel already publishes the HA frontend
  externally, and that keeps working unchanged; the add-on's UI shows up inside the HA menu.
- **Backups come for free**: the add-on's `/data` folder (SQLite + images) is automatically
  part of the HA snapshot/backup system the user already uses (this includes whatever
  external backup target is configured in HA's backup settings — no separate backup
  solution is needed).
- **Meter → entity integration is native**: through the Supervisor API (`SUPERVISOR_TOKEN`,
  `http://supervisor/core/api/...`), the add-on can directly create/update sensor entities,
  which then show up in the Energy Dashboard too.
- **Docker-native**, purely Supervisor-managed, not a direct docker-compose setup.

Risks to validate during implementation:
- Camera access (`<input type="file" capture>`) inside the Ingress iframe on iOS Safari —
  expected to work, but needs live testing.
- Requires an **aarch64** build (Pi 5).
- No automatic update channel, since it's not a public add-on — a dedicated add-on repo
  (a git repo added to HA) manages versions instead.

**Live-confirmed (2026-12-30)**: `SUPERVISOR_TOKEN` alone is **not enough** to reach the
Core API (`http://supervisor/core/api/...` returns 401 even with a token that is otherwise
correct) unless the add-on config allows it — this requires **`homeassistant_api: true`**
in the add-on's `config.yaml` (confirmed by testing in an add-on container that didn't have
this enabled, which got a 401; the same call worked fine with a real Core-level long-lived
token). This has to be set explicitly when packaging the add-on, or all Supervisor-API-based
AI Task / calendar / sensor calls will fail.

## 3. Components

```
┌─────────────────────────────────────────────────────────┐
│  Home Assistant (Supervisor, Ingress, Cloudflare Tunnel) │
│  ┌─────────────────────────────────────────────────┐    │
│  │  Add-on container (aarch64 Docker image)         │    │
│  │                                                   │    │
│  │  ┌───────────────┐      ┌─────────────────────┐ │    │
│  │  │  Frontend      │      │  Backend API        │ │    │
│  │  │  (PWA, React)  │◄────►│  (FastAPI, Python)  │ │    │
│  │  └───────────────┘      └──────────┬──────────┘ │    │
│  │                                     │             │    │
│  │                    ┌────────────────┼───────────┐ │    │
│  │                    ▼                ▼           ▼ │    │
│  │              ┌──────────┐    ┌───────────┐ ┌────────┐│    │
│  │              │ SQLite    │    │ Image      │ │AI layer││    │
│  │              │ (/data)   │    │ store (/data)│ │(adapter)│   │
│  │              └──────────┘    └───────────┘ └───┬────┘│    │
│  └─────────────────────────────────────────────────┼────┘    │
│                                                     │         │
└─────────────────────────────────────────────────────┼─────────┘
                                                        │
                          ┌─────────────────────────────┼───────────────┐
                          ▼                             ▼               ▼
                   Gemini API (cloud)         Ollama (local, Pi)    Supervisor API
                   — primary, multimodal       — optional fallback   (meter → HA
                   vision                        / offline mode        entity)
```

### 3.1 Backend — Python / FastAPI

Rationale: Gemini and most local VLMs (Ollama) have the most mature Python SDK/HTTP APIs,
and the image-processing pipeline (resize, thumbnail, EXIF handling) is also simple in
Python.

Main modules:
- `api/` — REST endpoints (upload, list, search, detail, meter history)
- `ai_task.py` — **HA AI Task client**: calls the `ai_task.generate_data` service through
  the Supervisor API, with an image attachment and a JSON schema. **There is no bespoke
  Gemini/Ollama client** — which AI service actually does the work is entirely Home
  Assistant's own configuration (which AI Task entity is picked); our side only configures
  the `entity_id` (which AI Task entity to target — this can even be different for the
  document task vs. the meter task).
- `storage.py` — file handling: images are written into **Home Assistant's shared
  `/media` folder** (add-on `map: media:rw`), so they can be passed to the AI Task as a
  media-source attachment (`media-source://media_source/local/...`); SQLite access (SQLite
  itself stays in the add-on's own `/data`).
- `ha_client.py` — generic Supervisor API client (creating/updating sensor entities for
  meter data, calling the AI Task service)
- `models.py` — the database schema for the structured AI output

### 3.2 Frontend — React + TypeScript + Vite, PWA

- Optimized for mobile (iPhone is the primary target), but responsive and fully usable on
  desktop too.
- Pages:
  - **Capture** — opens the camera (`capture="environment"`), a mode switch: *Document* /
    *Meter*, immediate processing status after upload.
  - **Document list** — search, filter by category / pending action, pagination.
  - **Document detail** — image, category, short + detailed summary, action indicator
    (can be checked off), original image download.
  - **Meter history** — per type (electricity/gas/water) chart + table, manual correction
    if the AI misread something.
  - **Settings** — AI backend selection (Gemini / local / auto-fallback), API key (if not
    coming from the add-on config).
- PWA manifest + service worker: "Add to Home Screen", handling an empty offline state
  (the processing itself can't work offline, but the UI still loads).

### 3.3 Data store — SQLite

`documents` table:
| field | type | notes |
|---|---|---|
| id | TEXT (uuid) | |
| created_at | DATETIME | |
| image_path | TEXT | `/data/images/...` |
| thumbnail_path | TEXT | |
| category | TEXT | category assigned by the AI |
| summary_short | TEXT | one-line summary |
| summary_long | TEXT | detailed summary |
| raw_extracted_text | TEXT | OCR/extracted text (if any) |
| action_required | BOOLEAN | whether action is needed |
| action_note | TEXT | what the action is, AI's suggestion |
| action_done | BOOLEAN | whether it's been checked off |
| ai_backend_used | TEXT | which AI Task entity processed it |
| ai_raw_response | TEXT | raw AI response, for debugging |
| due_date | DATE | deadline read by the AI (if any), null otherwise |
| calendar_event_created | BOOLEAN | whether a calendar event was successfully created (see 3.5 — no ID, because the HA API doesn't return one) |

`meter_readings` table:
| field | type | notes |
|---|---|---|
| id | TEXT (uuid) | |
| created_at | DATETIME | |
| image_path | TEXT | |
| meter_type | TEXT | electricity / gas / water |
| value | REAL | the reading |
| unit | TEXT | kWh / m³ |
| confidence | REAL | AI's confidence level |
| ha_entity_id | TEXT | which HA entity it was pushed to |
| corrected_manually | BOOLEAN | |

### 3.4 AI processing pipeline — Home Assistant AI Task

Since 2025, Home Assistant natively supports the **AI Task** entity type: any configured AI
integration (Google Generative AI/Gemini, Ollama, OpenAI, Anthropic, ...) can offer an AI
Task entity, which can be called with the `ai_task.generate_data` service, with an **image
attachment** and **structured output per a JSON schema**. This is exactly the layer our app
is built on — **we don't choose between Gemini and a local model; the user does, in Home
Assistant's own UI**, by picking which AI Task entity our configuration should target.

Flow:
1. Image upload → resize (max ~2000px) + EXIF orientation fix → saved into Home Assistant's
   shared `/media` folder (so it can be passed as a media-source reference).
2. Depending on the mode (document / meter), a **different instruction + different
   `structure` schema** goes into the `ai_task.generate_data` call, through the same client
   code.
3. The call targets an **AI Task entity chosen in the app's settings** (e.g.
   `ai_task.hailo_qwen3`, or a Gemini-backed entity if the user configures that in HA) — a
   different entity can be set for documents vs. meters, if one model is better at image
   recognition than the other.
4. Response: the `data` field holds the structured JSON per the requested schema (category +
   summaries + action item, or meter type + value).
5. For meters, a successful read is automatically pushed into the matching HA sensor entity
   via the Supervisor API (`state` = value, `unit_of_measurement`, `device_class:
   energy/gas/water`, `state_class: total_increasing` for long-term statistics).

**Live-verified (2026-12-30)**: the `Google Gemini` integration was set up, entity
`ai_task.google_ai_task_2` (model `gemini-3.1-flash-lite`). Using Home Assistant's Developer
Tools → Actions, with a real `ai_task.generate_data` call against a test invoice photo,
confirmed: the `structure` schema, the `media-source://` attachment, and the `text`/`number`
selector fields all come back exactly in the expected shape. Attachment support for the
Ollama/qwen3-based entity has not been checked (and that model isn't vision-capable anyway,
see below).

### 3.5 Action item → calendar integration

If the AI Task response has `action_required = true`, the backend automatically creates a
HA calendar event by calling the `calendar.create_event` service.

**Live-verified (2026-12-30)**, against a Local Calendar entity created for this purpose
(`calendar.dokumentum_teendok`), with real calls through Home Assistant's Developer Tools →
Actions — two important things came up, and the code was fixed accordingly:

- **`end_date` is exclusive**: a one-day event with `start_date == end_date` is rejected by
  HA ("Expected minimum event duration of 0:00:01"). The correct call uses
  `end_date = start_date + 1 day`.
- **No event ID, and no delete action either**: neither `calendar.create_event` nor
  `calendar.get_events` returns a `uid`/`event_id`, and this HA version has **no
  `calendar.delete_event` action** (confirmed in the action picker: "No matching actions
  found"). Calendar sync is therefore **one-way** (create only): when the user checks off
  the action item in the app (`action_done = true`), the `calendar_event_created` flag only
  records that an event existed, but the code doesn't delete the event left in the calendar
  — this is a deliberate, documented limitation, not a bug.

Details:
- **Target calendar**: a dedicated entity created with the Local Calendar integration
  (actually created as `calendar.dokumentum_teendok`; new installs default to
  `calendar.document_todo`, see the open question below).
- **Event content**: `summary` = category + one-line summary; `description` = detailed
  summary + a **deep link** to the document's detail page (`.../#/documents/{id}`, with the
  actual base URL coming from the add-on config — see open question).
- **Date**: if the AI can read a deadline (`due_date`) from the document, that's used;
  otherwise a nearby reminder date is used (default: +3 days).

## 4. Security

- The API is only reachable through Ingress (no port is exposed externally); HA proxies the
  port inside the container.
- Gemini API key: stored in the add-on's `options` (HA add-on config), never in the repo.
- The set of users is Home Assistant's own users — no separate permission layer, since
  family members' HA accounts already exist and this is an acceptable risk/complexity
  trade-off.

## 5. Open questions (with a suggested default until there's feedback)

| Question | Suggested default |
|---|---|
| How long to keep original photos | Keep indefinitely, but resized (not stored at the phone's native resolution) — plenty for readability, and keeps storage in check |
| Ollama model | The Hailo-Ollama add-on was started (it had been stopped, which caused the "Failed to connect" error), its API is alive with the `qwen3:1.7b` model. This is a **text-only, non-vision** model (confirmed from the project's own README: "a local LLM (Qwen3-1.7B) running on the accelerator"), so it can't currently be used for document/meter image recognition. **The plan therefore relies on the Gemini entity** (`ai_task.google_ai_task_2`, live-tested, see above) — Ollama only becomes an option for image processing once a vision variant (e.g. `qwen2.5vl`) is pulled onto the same host |
| Family members as separate users | Home Assistant's own users → no separate user management in the app for now |
| Which calendar receives action-item events | **Solved**: created `calendar.dokumentum_teendok` (Local Calendar integration), live-tested; new installs default to `calendar.document_todo` |
| Base URL for document deep links (in calendar event descriptions) | The Ingress URL isn't trivially stable/self-discoverable — ask for the public URL as an add-on config option (e.g. the Cloudflare Tunnel domain) until there's a better solution |

## 6. Implementation phases (suggested order)

1. **MVP**: backend + SQLite + Gemini adapter + a simple capture/list/detail UI, not yet an
   add-on, run in local Docker Compose during development.
2. **HA add-on packaging**: config.yaml/json, Dockerfile for aarch64, Ingress wiring,
   Supervisor API test.
3. **Meter reading use case**: a separate capture mode, meter AI schema, HA entity push.
4. **Wiring up a local AI fallback** (once the Ollama setup is confirmed).
5. **PWA polish**: manifest, icons, offline UX, live iOS camera test.

## 7. Repo structure (as built)

```
Scanbox-DocuSnap/
├── repository.yaml         # HA add-on repository manifest
├── config.yaml             # the "Scanbox-DocuSnap" add-on definition (HA looks for this at the repo root)
├── Dockerfile              # the full add-on image (frontend build + backend runtime)
├── run.sh                  # entrypoint: HA options.json → env vars
├── DOCS.md                 # add-on documentation (shown in HA's "Documentation" tab)
├── translations/en.yaml    # per-option help text shown in the add-on's Configuration UI
├── backend/
│   ├── app/
│   │   ├── api/            # documents.py, meters.py
│   │   ├── ai_task.py      # ai_task.generate_data call + schema
│   │   ├── calendar_sync.py
│   │   ├── meter_sync.py
│   │   ├── ha_client.py    # generic HA REST client
│   │   ├── storage.py
│   │   ├── models.py
│   │   ├── config.py
│   │   └── main.py
│   ├── tests/
│   └── Dockerfile          # backend only, for the local docker-compose.dev.yml
├── frontend/
│   ├── src/
│   └── public/
└── docker-compose.dev.yml  # for local development, without the add-on
```

Note: Supervisor scopes the add-on's Docker build context to **the add-on's own folder** —
since the backend/frontend code lives at the repo root (not in an `addon/` subfolder), the
add-on's own files (`config.yaml`, `Dockerfile`, `run.sh`) also live at the **repo root**
rather than in a separate folder, so the `Dockerfile`'s `COPY` instructions can reach them.

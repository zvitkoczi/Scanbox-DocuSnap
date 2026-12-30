# Dokumentum-szkennelő és kategorizáló rendszer — architektúra terv

Státusz: **MVP implementálva, HA add-onként ("Irattár") csomagolva, és ténylegesen telepítve/futtatva a felhasználó élő Home Assistant-ján (v0.1.2) — lásd [README.md](./README.md) a futtatáshoz és [DOCS.md](./DOCS.md) a telepítéshez. Az egyetlen hátralévő rész egy valódi, telefonos fotó-feltöltés kipróbálása.**

## 1. Cél és use case-ek

1. **Dokumentum befogadás**: telefonról lefotózott levél/számla/értesítő → AI kategorizálja, összefoglalja (rövid + részletes), eltárolja a képet és a kinyert tartalmat, megállapítja, van-e teendő vele. Ha van teendő, a rendszer automatikusan felvesz egy HA naptáreseményt is, ami visszalinkel a dokumentumra.
2. **Óraállás leolvasás**: villany-/gáz-/vízóra lefotózva → AI felismeri az óra típusát és a leolvasott értéket, eltárolja idősorként, és feltölti egy Home Assistant entitásba (Energy Dashboard / long-term statistics).
3. A korábbi megoldás (saját oldal → Dropbox + Google Sheet) kiváltása egy önálló, profi, önhosztolt rendszerrel.

## 2. Hosztolási forma: Home Assistant Add-on

A rendszer egy **privát Home Assistant add-onként** fut a Raspberry Pi 5-ön, Supervisor által menedzselt Docker konténerben, **Ingress**-en keresztül elérve.

Ez a döntés a meglévő infrastruktúrára épít:

- **Auth ingyen jön**: az Ingress a HA saját loginját (és 2FA-ját) örökli — nem kell saját auth-réteget építeni. A Cloudflare Tunnel már most a HA frontendet publikálja kifelé, ez változatlanul működik, az add-on UI-ja a HA menün belül jelenik meg.
- **Backup ingyen jön**: az add-on `/data` mappája (SQLite + képek) automatikusan benne van a HA snapshot/backup rendszerében, amit a felhasználó már használ (ide tartozik a külső backup cél is, amit a HA backup konfigurációjában állít be — nincs szükség külön backup-megoldásra).
- **Meter → entitás integráció natív**: a Supervisor API-n (`SUPERVISOR_TOKEN`, `http://supervisor/core/api/...`) keresztül az add-on közvetlenül létrehozhat/frissíthet sensor entitásokat, amik megjelennek az Energy Dashboardban is.
- **Docker-natív**, csak Supervisor-menedzselt, nem közvetlen docker-compose.

Kockázatok, amiket implementáció közben validálni kell:
- Kamera-hozzáférés (`<input type="file" capture>`) Ingress iframe-ben iOS Safarin — várhatóan működik, de élesben tesztelendő.
- **aarch64** build szükséges (Pi 5).
- Nincs automatikus update-csatorna, mert nem publikus add-on — saját add-on repo (git repo HA-hoz hozzáadva) kezeli a verziókat.

**Élőben megerősítve (2026-12-30)**: a `SUPERVISOR_TOKEN` önmagában **nem elég** a Core API eléréséhez (`http://supervisor/core/api/...` 401-et ad vissza még helyes tokennel is), ha az add-on config nem engedélyezi — ehhez az add-on `config.yaml`-jában **`homeassistant_api: true`** kell majd (ezt teszteltük egy olyan add-on konténerben, aminél ez nincs bekapcsolva, és 401-et kaptunk; egy valódi Core-szintű long-lived tokennel ugyanaz a hívás viszont működött). Ezt a leendő add-on csomagolásnál külön be kell állítani, különben a Supervisor API-n keresztüli AI Task / naptár / sensor hívások mind el fognak bukni.

## 3. Komponensek

```
┌─────────────────────────────────────────────────────────┐
│  Home Assistant (Supervisor, Ingress, Cloudflare Tunnel) │
│  ┌─────────────────────────────────────────────────┐    │
│  │  Add-on konténer (aarch64 Docker image)          │    │
│  │                                                   │    │
│  │  ┌───────────────┐      ┌─────────────────────┐ │    │
│  │  │  Frontend      │      │  Backend API        │ │    │
│  │  │  (PWA, React)  │◄────►│  (FastAPI, Python)  │ │    │
│  │  └───────────────┘      └──────────┬──────────┘ │    │
│  │                                     │             │    │
│  │                    ┌────────────────┼───────────┐ │    │
│  │                    ▼                ▼           ▼ │    │
│  │              ┌──────────┐    ┌───────────┐ ┌────────┐│    │
│  │              │ SQLite    │    │ Képtár    │ │AI réteg││    │
│  │              │ (/data)   │    │ (/data)   │ │(adapter)││   │
│  │              └──────────┘    └───────────┘ └───┬────┘│    │
│  └─────────────────────────────────────────────────┼────┘    │
│                                                     │         │
└─────────────────────────────────────────────────────┼─────────┘
                                                        │
                          ┌─────────────────────────────┼───────────────┐
                          ▼                             ▼               ▼
                   Gemini API (cloud)         Ollama (lokális, Pi)   Supervisor API
                   — elsődleges, vision        — opcionális fallback  (meter → HA
                   multimodal                   / offline-mód          entitás)
```

### 3.1 Backend — Python / FastAPI

Indoklás: a Gemini és a legtöbb lokális VLM (Ollama) Python SDK/HTTP API-ja a legkiforrottabb, a kép-feldolgozási pipeline (resize, thumbnail, EXIF-kezelés) is Pythonban egyszerű.

Fő modulok:
- `api/` — REST végpontok (upload, lista, keresés, részletek, meter history)
- `ai/` — **HA AI Task kliens** (`ha_ai_task.py`): a `ai_task.generate_data` service hívása a Supervisor API-n keresztül, kép-attachmenttel és JSON sémával. **Nincs saját Gemini/Ollama kliens** — melyik AI szolgáltatást használja, az teljes egészében a HA saját konfigurációjában (AI Task entitás kiválasztása) dől el, a mi oldalunkon csak az `entity_id` konfigurálható (melyik AI Task entitást célozzuk meg — ez lehet akár külön a dokumentum- és külön a meter-feladatra).
- `storage/` — fájlkezelés: a képeket a **HA megosztott `/media` mappájába** írjuk (add-on `map: media:rw`), hogy media-source hivatkozásként (`media-source://media_source/local/...`) átadhatók legyenek az AI Tasknak attachmentként; SQLite hozzáférés (SQLite marad az add-on saját `/data`-jában).
- `ha/` — Supervisor API kliens (sensor entitás létrehozás/frissítés meter-adatokhoz, AI Task service hívás)
- `models.py` — Pydantic sémák a strukturált AI-kimenethez

### 3.2 Frontend — React + TypeScript + Vite, PWA

- Mobilra optimalizált (iPhone elsődleges cél), de reszponzív, asztali géppel is teljes értékű.
- Oldalak:
  - **Capture** — kamera megnyitása (`capture="environment"`), mód-választó: *Dokumentum* / *Óraállás*, feltöltés után azonnali feldolgozási státusz.
  - **Dokumentumlista** — keresés, szűrés kategória / teendő szerint, lapozás.
  - **Dokumentum részletek** — kép, kategória, rövid + részletes összefoglaló, teendő jelzés (kipipálható), eredeti kép letöltése.
  - **Óraállás történet** — típusonként (villany/gáz/víz) grafikon + táblázat, manuális korrekció lehetősége (ha az AI rosszul olvasott).
  - **Beállítások** — AI backend választás (Gemini / lokális / auto-fallback), API kulcs (ha nem add-on configból jön).
- PWA manifest + service worker: "Add to Home Screen", offline üres állapot kezelése (maga a feldolgozás nem offline-képes, de az UI betöltődik).

### 3.3 Adattár — SQLite

`documents` tábla:
| mező | típus | megjegyzés |
|---|---|---|
| id | TEXT (uuid) | |
| created_at | DATETIME | |
| image_path | TEXT | `/data/images/...` |
| thumbnail_path | TEXT | |
| category | TEXT | AI által megállapított kategória |
| summary_short | TEXT | egysoros összefoglaló |
| summary_long | TEXT | részletes összefoglaló |
| raw_extracted_text | TEXT | OCR/kinyert szöveg (ha van) |
| action_required | BOOLEAN | van-e teendő |
| action_note | TEXT | mi a teendő, AI javaslat |
| action_done | BOOLEAN | kipipálva-e |
| ai_backend_used | TEXT | melyik AI Task entitás dolgozta fel |
| ai_raw_response | TEXT | nyers AI válasz, debug célra |
| due_date | DATE | AI által kiolvasott határidő (ha van), null ha nincs |
| calendar_event_created | BOOLEAN | sikerült-e naptáreseményt létrehozni (lásd 3.5 — nincs azonosító, mert a HA API nem ad vissza ilyet) |

`meter_readings` tábla:
| mező | típus | megjegyzés |
|---|---|---|
| id | TEXT (uuid) | |
| created_at | DATETIME | |
| image_path | TEXT | |
| meter_type | TEXT | electricity / gas / water |
| value | REAL | leolvasott érték |
| unit | TEXT | kWh / m³ |
| confidence | REAL | AI bizonyossági szint |
| ha_entity_id | TEXT | melyik HA entitásba ment |
| corrected_manually | BOOLEAN | |

### 3.4 AI feldolgozási pipeline — Home Assistant AI Task

A HA 2025 óta natívan támogatja az **AI Task** entitás-típust: tetszőleges konfigurált AI-integráció (Google Generative AI/Gemini, Ollama, OpenAI, Anthropic, ...) felkínálhat egy AI Task entitást, amit a `ai_task.generate_data` service-szel lehet meghívni, **kép-attachmenttel** és **JSON-séma szerinti strukturált kimenettel**. Ez pontosan az a réteg, amire a mi app-unk épít — **nem mi választunk Gemini vs. lokális modell közt, hanem a felhasználó, a HA saját UI-jában**, azzal, hogy melyik AI Task entitást jelöli ki a mi konfigurációnkban.

Folyamat:
1. Kép feltöltés → resize (max ~2000px) + EXIF-orientáció javítás → mentés a HA megosztott `/media` mappájába (hogy media-source referenciaként átadható legyen).
2. Mód szerint (dokumentum / óraállás) **más instrukció + más `structure` séma** megy a `ai_task.generate_data` hívásban, de ugyanazon a kliens-kódon keresztül.
3. A hívás célpontja egy **az app beállításaiban kiválasztott AI Task entitás** (pl. `ai_task.hailo_qwen3`, vagy egy Gemini-alapú entitás, ha a felhasználó azt konfigurálja a HA-ban) — külön entitás állítható be dokumentumhoz és külön óraálláshoz, ha az egyik modell jobb képfelismerésben, mint a másik.
4. Válasz: a `data` mezőben a kért séma szerinti strukturált JSON (kategória + összefoglalók + teendő, vagy óratípus + érték).
5. Óraállásnál sikeres feldolgozás után automatikus push a megfelelő HA sensor entitásba a Supervisor API-n keresztül (`state` = érték, `unit_of_measurement`, `device_class: energy/gas/water`, `state_class: total_increasing` a long-term statistics-hoz).

**Élőben leellenőrizve (2026-12-30)**: a `Google Gemini` integráció felállítva, entitás `ai_task.google_ai_task_2` (modell `gemini-3.1-flash-lite`). HA Fejlesztői eszközök → Akciók alatt, valódi `ai_task.generate_data` hívással, egy teszt-számla képpel igazolva: a `structure` séma, a `media-source://` attachment, a `text` és `number` szelektoros mezők mind pontosan a várt formában jönnek vissza. Az Ollama/qwen3-alapú entitás attachment-támogatása nincs ellenőrizve (és a modell amúgy sem vision-képes, lásd lent).

### 3.5 Teendő → Naptár integráció

Ha az AI Task válaszában `action_required = true`, a backend automatikusan létrehoz egy HA naptáreseményt a `calendar.create_event` service hívásával.

**Élőben leellenőrizve (2026-12-30)**, a `Dokumentum teendők` néven létrehozott Local Calendar entitáson (`calendar.dokumentum_teendok`), valódi hívásokkal HA Fejlesztői eszközök → Akciók alatt — két fontos dolog derült ki, és ennek megfelelően a kód is javítva lett:

- **`end_date` kizárólagos (exclusive)**: egynapos esemény `start_date == end_date` mellett a HA elutasítja ("Expected minimum event duration of 0:00:01"). A helyes hívás `end_date = start_date + 1 nap`.
- **Nincs esemény-azonosító, és nincs törlő action sem**: sem a `calendar.create_event`, sem a `calendar.get_events` nem ad vissza `uid`/`event_id`-t, és ebben a HA verzióban **nincs `calendar.delete_event` action** (megerősítve az action-választóban: "No matching actions found"). Emiatt a naptár-szinkron **egyirányú** (csak létrehozás): amikor a felhasználó kipipálja a teendőt az appban (`action_done = true`), a `calendar_event_created` flag csak jelzi, hogy volt-e esemény, de a naptárban maradó eseményt a kód nem törli — ez egy tudatos, dokumentált korlátozás, nem hiba.

Részletek:
- **Cél naptár**: dedikált, Local Calendar integrációval létrehozott entitás, `calendar.dokumentum_teendok` (ténylegesen létrehozva).
- **Esemény tartalma**: `summary` = kategória + egysoros összefoglaló; `description` = részletes összefoglaló + **mélylink** a dokumentum részletek oldalára (`.../#/documents/{id}`, a konkrét base URL-t add-on configból vesszük — lásd nyitott kérdés).
- **Dátum**: ha az AI ki tudja olvasni a dokumentumból a határidőt (`due_date`), azt használjuk; ha nincs ilyen adat, egy közeli emlékeztető dátumot adunk (alapértelmezés: +3 nap).

## 4. Biztonság

- API csak Ingress-en keresztül érhető el (nincs kifelé nyitott port), a konténeren belüli portot a HA proxyzza.
- Gemini API kulcs: add-on `options` (HA add-on config), nem kerül a repóba.
- A felhasználói kör a HA saját usereire épül — nincs külön jogosultsági réteg, mivel a család HA-fiókjai már léteznek, és ez a kockázat/komplexitás arányban elég.

## 5. Nyitott kérdések (alapértelmezett javaslattal, amíg nincs visszajelzés)

| Kérdés | Javasolt alapértelmezés |
|---|---|
| Eredeti fotók megőrzési ideje | Megőrzés korlátlan ideig, de resize-olva (nem a telefon natív felbontásában tároljuk) — ez bőven elég a tartalom olvashatóságához, és kordában tartja a tárhelyet |
| Ollama modell | A Hailo-Ollama add-on el lett indítva (korábban le volt állítva, ez okozta a "Failed to connect" hibát), API él a `qwen3:1.7b` modellel. Ez **szöveges, nem vision-képes** modell (megerősítve a projekt saját README-jéből: "a local LLM (Qwen3-1.7B) running on the accelerator"), ezért a dokumentum/óraállás-képfelismerésre jelenleg nem használható. **A terv ezért Gemini-entitásra áll** (`ai_task.google_ai_task_2`, élőben tesztelve, l. feljebb) — az Ollama csak akkor jöhet szóba képfeldolgozásra, ha egy vision-variánst (pl. `qwen2.5vl`) húznak fel ugyanarra a hostra |
| Family tagok külön felhasználóként | HA saját userei → nincs külön user-kezelés az appban egyelőre |
| Melyik naptár kapja a teendő-eseményeket | **Megoldva**: létrehozva a `calendar.dokumentum_teendok` (Local Calendar integráció), élőben tesztelve |
| Dokumentum-mélylink base URL-je (naptáresemény leírásában) | Ingress URL nem triviálisan stabil/önfelfedezhető — add-on config opcióként kérjük be a nyilvános URL-t (pl. a Cloudflare Tunnel domain + ismert útvonal), amíg nincs jobb megoldás |

## 6. Implementációs fázisok (javasolt sorrend)

1. **MVP**: backend + SQLite + Gemini adapter + egyszerű capture/lista/detail UI, még nem add-on, hanem helyi Docker Compose-ban futtatva fejlesztés közben.
2. **HA add-on csomagolás**: config.yaml/json, Dockerfile aarch64-re, Ingress bekötés, Supervisor API teszt.
3. **Óraállás use case**: külön capture-mód, meter AI-séma, HA entitás push.
4. **Lokális AI fallback bekötése** (ha megerősítésre kerül az Ollama setup).
5. **PWA finomhangolás**: manifest, ikonok, offline UX, iOS kamera-teszt élesben.

## 7. Repo-struktúra (megvalósítva)

```
Scanbox-DocuSnap/
├── repository.yaml         # HA add-on repository manifest
├── config.yaml             # az "Irattár" add-on definíciója (HA ezt keresi a gyökérben)
├── Dockerfile               # teljes add-on image (frontend build + backend runtime)
├── run.sh                  # entrypoint: HA options.json → env változók
├── DOCS.md                 # add-on dokumentáció (HA "Documentation" fül)
├── backend/
│   ├── app/
│   │   ├── api/            # documents.py, meters.py
│   │   ├── ai_task.py      # ai_task.generate_data hívás + séma
│   │   ├── calendar_sync.py
│   │   ├── meter_sync.py
│   │   ├── ha_client.py    # generikus HA REST kliens
│   │   ├── storage.py
│   │   ├── models.py
│   │   ├── config.py
│   │   └── main.py
│   ├── tests/
│   └── Dockerfile          # csak a backend, helyi docker-compose.dev.yml-hez
├── frontend/
│   ├── src/
│   └── public/
└── docker-compose.dev.yml  # helyi fejlesztéshez, add-on nélkül
```

Megjegyzés: a Supervisor az add-on Docker build contextjét **az add-on saját mappájára**
korlátozza — mivel a backend/frontend kód a repo gyökerében van (nem egy `addon/`
almappában), az add-on fájljai (`config.yaml`, `Dockerfile`, `run.sh`) is a **gyökérben**
vannak, nem egy külön mappában, hogy a `Dockerfile` COPY-utasításai elérjék őket.

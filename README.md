# Dokumentumkezelő (Irattár)

Lásd [ARCHITECTURE.md](./ARCHITECTURE.md) a teljes tervért. Ez a fájl a fejlesztői
futtatáshoz és a jelenlegi állapothoz ad gyors útmutatót. A HA add-on telepítéséhez
lásd [DOCS.md](./DOCS.md).

## HA add-on telepítése

A repó gyökerében lévő `config.yaml` + `Dockerfile` + `run.sh` egy telepíthető HA
add-ont ("Irattár") definiál. Telepítés: **Settings → Add-ons → Add-on Store → ⋮ →
Repositories**, add meg: `https://github.com/zvitkoczi/Scanbox-DocuSnap`, utána az
"Irattár" megjelenik a boltban, telepíthető és konfigurálható (lásd
[DOCS.md](./DOCS.md) a beállítási opciókért).

## Állapot (MVP)

Megvan és **tesztelve** (20 automata backend teszt, pytest + respx, lásd `backend/tests/`,
plusz kiterjedt élő tesztelés a te valódi Home Assistant-odon, lásd lent):

- Backend (FastAPI + SQLModel + SQLite): dokumentum és óraállás feltöltés, lista, részletek,
  teendő kipipálás, Home Assistant `ai_task.generate_data` hívás, `calendar.create_event`,
  sensor-állapot push.
- Frontend (React + TypeScript + Vite + Tailwind, PWA-alapok): Szkennelés / Dokumentumok /
  Óraállás nézetek, mobilra optimalizált, böngészőben manuálisan átkattintva működik.

**Élőben leellenőrizve és beállítva a te HA-don** (2026-12-30):

1. **Google Gemini integráció** felállítva (a kulcsodat te illesztetted be, nem én), entitás:
   `ai_task.google_ai_task_2` (modell: `gemini-3.1-flash-lite`). HA Fejlesztői eszközök →
   Akciók alatt, valódi `ai_task.generate_data` hívásokkal, egy szintetikus teszt-számla képpel
   igazoltuk: a `structure` séma, a `media-source://` kép-attachment, a `text` és `number`
   szelektoros mezők mind pontosan úgy jönnek vissza, ahogy `backend/app/ai_task.py` várja —
   **a dokumentum-elemzés kódja módosítás nélkül működik** ezzel az entitással.
2. **Local Calendar integráció** létrehozva: `calendar.dokumentum_teendok`. Élő teszt közben **két
   valós hibát találtunk és javítottunk** a kódban:
   - `end_date` **kizárólagos** — egynapos esemény `start_date == end_date` mellett a HA elutasítja.
     Javítva: `end_date = start_date + 1 nap`.
   - A HA **nem ad vissza esemény-azonosítót**, és **nincs is `calendar.delete_event` action** ebben
     a HA verzióban (megerősítve az action-választóban). A naptár-szinkron ezért **egyirányú**
     (csak létrehozás) — a teendő kipipálása az appban nem törli a naptáreseményt. Ez dokumentált
     korlátozás, nem hiba.
3. A Hailo-Ollama (`qwen3:1.7b`) add-on el lett indítva (korábban le volt állítva, ez okozta a
   "Failed to connect" hibát), de ez továbbra is **szöveges, nem vision-képes** modell — a
   dokumentum/óraállás-képfelismeréshez a fenti Gemini entitást használd, ne ezt.
4. **Teljes feltöltés a valódi backenden keresztül, élesben**: ideiglenesen feltelepítettem
   Python3-at a HA SSH add-on konténerébe, átmásoltam a backend kódját, és a te
   `homeassistant.local`-odon futtatva, egy valódi long-lived access tokennel (amit a teszt után
   rögtön törültem is) **sikeresen végigment a teljes dokumentum- és óraállás-feltöltés**: kép
   mentve a HA `/media`-jába, Gemini helyesen olvasta ki a tartalmát, a leolvasott óraállás
   ténylegesen megjelent egy `sensor.villanyora_allas` HA entitásban. Útközben kiderült, hogy a
   Supervisor-token önmagában **nem elég** a Core API eléréséhez, ha az add-on config nem
   engedélyezi (`homeassistant_api: true` kell majd a leendő add-onnak — lásd ARCHITECTURE.md
   2. szakasz). A teszt után mindent eltakarítottam (Python3 eltávolítva, teszt-fájlok törölve,
   a teszt-token visszavonva) — **csak egy dolog maradt szándékosan**: a `sensor.villanyora_allas`
   jelenleg a teszt-kép (18450 Ft) értékét mutatja, ezt az első valódi óraállás-feltöltés
   automatikusan felülírja majd.

5. **HA add-on csomagolás megírva** (`config.yaml`, `Dockerfile`, `run.sh`, `DOCS.md`,
   `repository.yaml`): a repo gyökere közvetlenül telepíthető add-on-forrásként. A
   `config.yaml` tartalmazza a korábban megtalált `homeassistant_api: true` beállítást
   (anélkül 401-et kapna a Core API-hívásoknál), a `map: - media:rw`-t a `/media`
   eléréséhez, és Ingress-t. **A tényleges Supervisor-buildet még nem teszteltük élesben**
   (az add-on telepítését a te HA-don neked kell elindítanod).

**Még nincs tesztelve**:

- Kamera-hozzáférés HA Ingress iframe-ben iOS Safarin.
- Az add-on tényleges Supervisor-buildje és telepítése élesben.

## Helyi futtatás

Backend:

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
AI_TASK_ENTITY_DOCUMENT=ai_task.google_ai_task_2 AI_TASK_ENTITY_METER=ai_task.google_ai_task_2 \
HA_URL=http://homeassistant.local:8123 HA_TOKEN=<long-lived-token> \
.venv/bin/uvicorn app.main:app --port 8010
```

(`HA_TOKEN`-t te hozod létre a HA profilodban: Profil → lapozz le → Long-lived access tokens.
Ezt is neked kell megtenned, API-kulcsot/tokent nem állítok elő vagy nem adok meg én.)

Tesztek:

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

A Vite dev szerver proxyzza a `/api`-t a `http://127.0.0.1:8010`-re (lásd `vite.config.ts`),
tehát a böngészőben a `http://localhost:5173` címen minden működik, amíg a backend is fut.

## Következő lépések

1. Az add-on telepítése a te HA-don (Settings → Add-ons → Repositories, lásd fent), és a
   build/indulás ellenőrzése élesben — ezt neked kell elindítanod a HA felületén.
2. Kamera-hozzáférés tesztelése iOS Safarin, Ingress mögött.

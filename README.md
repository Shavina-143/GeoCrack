# GeoCrack

**Landslide warning signs, reported by residents, checked by Gemini, decided by the GN officer.**

GeoCrack lets residents in landslide-prone areas of Sri Lanka photograph a warning sign (a crack, a leaning tree, new seepage, a bulging slope) and send it, with its location, to their Grama Niladhari (GN) officer, in Sinhala, Tamil or English. Gemini checks the photo for the warning signs listed by NBRO. Fixed rules based on NBRO rainfall thresholds set the level, and the GN officer confirms before anyone is alerted.

Built by team **Thun Gal** for DevFest Sri Lanka 2026, "AI Kasthiram".

- **Live app:** https://geocrack-816890332615.asia-south1.run.app
- **Track:** Government Digitalisation
- **Languages:** සිංහල · தமிழ் · English

> GeoCrack does not replace NBRO/NBRI warnings or evacuation orders. It never tells anyone that a place is safe.

---

## What it does

### For residents
- **Report a warning sign** with a photo (a coin beside it for scale), GPS location and an optional voice note.
- The app finds the **GN division** from the location using Survey Department boundaries, and shows which GN officer the report goes to.
- **Gemini checks the photo** for NBRO warning signs and photo quality. If the same spot was reported before, it **compares the two photos** to see whether a crack is getting wider.
- **Rainfall** (past 24/72 hours) and the latest **NBRI warning level** for the DS division are added. Fixed rules decide Level 1–3.
- The resident gets a clear message and next step in their own language, plus a reference number to track the report.
- **Also:** report a blocked road, a map, SOS, safe places and emergency numbers, official warnings for the area, and an assistant for questions.

### For GN officers
- An **inbox sorted by level** with the photo, signs found, crack comparison, rainfall and a short Gemini summary.
- The officer **confirms, changes or dismisses** the level. Residents are alerted **only after the officer confirms**.
- A road-hazard board, an overview of all reports with filters, follow-up photos, NBRI bulletin upload, and an assistant for drafting notes to the DS office.

### Reliability and safety
- **Every report is saved before the AI runs.** If Gemini is unavailable or out of quota, the report is kept and sent to the GN for manual review at a temporary Level 2 (amber: "AI Assessment Unavailable – Manual Verification Required").
- The AI **never sets the level** and **never approves a return home**. Fixed rules and the GN officer decide.
- Fixed safety messages in Sinhala and Tamil are **hand-written and checked**, not machine translated.
- **Photos, voice notes and locations are private.** They need a login to open, and each GN officer sees only their own area. The public map shows only GN-verified road hazards.
- National ID numbers are **never stored in full**. Only the last 4 characters are kept.
- The Gemini API key stays on the server and is never sent to the browser.

---

## Google AI used

| Product | What it does in GeoCrack |
|---|---|
| **Gemini API** | Checks photos for NBRO warning signs (structured JSON), compares two photos of the same crack, checks road-blockage photos, transcribes voice notes (Sinhala, Tamil, English and mixed), reads NBRI bulletin PDFs, writes short GN summaries, and translates notes people type. Backup models are used if the main model is busy. |
| **Grounding with Google Search** | Finds official Department of Meteorology, Irrigation Department and DMC warnings, plus landslide and road-closure news, each with a source link. News stays marked "not verified" until a GN confirms it. |
| **Agent Development Kit (ADK)** | The resident and GN officer assistants. They can only call small read-only tools over GeoCrack's own data. |
| **Google AI Studio** | Used to write and test the prompts and JSON schemas. |

---

## Architecture

```
Browser (React, phone or laptop)
        │  HTTPS / JSON
        ▼
Python FastAPI server (Google Cloud Run)
  ├─ Report pipeline: save first → GN division → Gemini photo check → rainfall + NBRI level → rules
  ├─ Alerts & incidents: GN confirms before residents are alerted
  ├─ Assistant: Google ADK agent
  └─ Background workers: warning feeds, retries, notification queue
        │
        ├─► Gemini API + Grounding with Google Search
        ├─► Open-Meteo (rainfall), NBRI warning feed + bulletin PDFs
        └─► Storage: private Cloud Storage bucket (reports, photos, voice notes)
```

See `GeoCrack-system-architecture.png` in the submission for the full diagram.

---

## Run it locally

You need **Python 3.12 or newer** (the live app uses 3.13) and a **Gemini API key** from [Google AI Studio](https://aistudio.google.com/apikey).

### 1. Get the code and install
```bash
git clone https://github.com/Shavina-143/GeoCrack.git
cd GeoCrack
python -m venv .venv
# Windows:  .venv\Scripts\activate
# Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Create a `.env` file in the project folder
```
GEMINI_API_KEY=your-key-here
GEMINI_MODEL=gemini-3.8-flash
OFFICER_PIN=choose-a-pin
```
Never commit `.env`. It is already in `.gitignore`.

### 3. Start the server
```bash
uvicorn api:app --port 8000
```
Open **http://localhost:8000**. The web app is already built in `web/dist`, so nothing else is needed.

- **Resident:** choose a language → "I live here" → sign up with a **made-up** NIC number for testing.
- **GN officer:** choose "I am a GN officer" and enter the `OFFICER_PIN` you set.
- **No GPS on a laptop?** Use "Pick on the map", or open "Demo places (for testing)".

Data is saved in the `data/` folder, which is created automatically and never committed.

### 4. (Optional) Change the web app
```bash
cd web
npm install
npm run dev      # development server; forwards /api to port 8000
npm run build    # rebuilds web/dist
```

### 5. (Optional) Run the tests
```bash
pytest
```

---

## Optional settings

| Variable | Purpose |
|---|---|
| `GEMINI_FALLBACK_MODELS` | Backup models if the main one is busy |
| `API_SECRET` | Sign-in secret (otherwise created in `data/`) |
| `TZ` | Set to `Asia/Colombo` on servers that run on UTC |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_TLS`, `GN_EMAIL_TO`, `APP_URL` | Optional email alerts to the GN officer |

---

## Deploy to Google Cloud Run

Step-by-step PowerShell commands are in **[`docs/DEPLOY.md`](docs/DEPLOY.md)**: storage bucket, secrets in Secret Manager, and the deploy command. Reports are kept in a private Cloud Storage bucket, so nothing is lost on restart.

---

## Project layout

| Path | What's in it |
|---|---|
| `api.py` | FastAPI server: all API routes, and serves the web app |
| `core/` | Pipeline, rules, Gemini calls, assessment and fallback, GN boundaries, warnings, languages |
| `web/src/` | React web app source |
| `web/dist/` | Built web app (served by `api.py`) |
| `data_static/` | GN and DS boundaries (Survey Department), Tamil GN names |
| `tools/` | Helper scripts: GN data packing, Tamil names, backup and bucket checks |
| `tests/` | Rule tests (`pytest`) |
| `docs/DEPLOY.md` | Cloud Run deployment guide |

---

## What works today and known limits

**Works:** the full resident-to-GN flow (photo → Gemini check → crack comparison → rainfall + NBRI level → rules → GN confirms → alert), voice notes, road hazards, map, SOS, official warnings and road news via Google Search, NBRI PDF reading, both assistants, all three languages, and saving reports when AI is unavailable.

**Limits:**
- Household SMS alerts are **simulated**. There are no real SMS messages yet.
- Some GN divisions use **demo households**, labelled as demo.
- Our labelled photo test set is small (12 photos). Gemini found a sign in all 7 photos that had one, but raised a medium/high sign on 2 of the 5 that had none. That is why the AI never sets the level on its own.
- On the free Gemini tier, heavy use can hit the daily quota. Reports are then sent to the GN for manual review.
- Laptops without GPS give an approximate location. The app warns about this and offers "Pick on the map".

## What's next
A pilot proposal with NBRI for a few GN divisions in Badulla or Kandy; a larger photo test set labelled by NBRI officers; real SMS and a USSD/phone option for people without smartphones; offline photo capture for storms; and reading Department of Meteorology and Irrigation Department data directly through an official API.

---

## Data sources
- **NBRO / NBRI:** landslide warning signs, rainfall thresholds and early-warning bulletins
- **Survey Department of Sri Lanka:** GN and DS division boundaries
- **Department of Meteorology, Irrigation Department, Disaster Management Centre:** official warnings (linked, with sources)
- **Open-Meteo:** rainfall forecasts

## AI tools used to build it
Claude (by Anthropic) was our main coding assistant: it helped write and debug the back end and front end and plan features. We read, tested and changed the code ourselves. Google AI Studio was used to test Gemini prompts and JSON formats. Google Antigravity was used as our editor.

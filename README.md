# GeoCrack

[![tests](https://github.com/Shavina-143/GeoCrack/actions/workflows/tests.yml/badge.svg)](https://github.com/Shavina-143/GeoCrack/actions/workflows/tests.yml)

**Landslide warning signs, reported by residents, checked by Gemini, decided by the GN officer.**

GeoCrack lets residents in landslide-prone areas of Sri Lanka photograph a warning sign (a crack, a leaning tree, new seepage, a bulging slope) and send it, with its location, to their Grama Niladhari (GN) officer, in Sinhala, Tamil or English. Gemini checks the photo for the warning signs listed by NBRI (the National Building Research Institute, formerly NBRO). Fixed rules based on NBRI's rainfall thresholds set the level. The person who reports sees their own result straight away; neighbours are alerted only after the GN officer confirms.

Built by team **Thun Gal** for DevFest Sri Lanka 2026, "AI Kasthiram".

- **Live app:** https://geocrack-816890332615.asia-south1.run.app
- **Track:** Government Digitalisation
- **Languages:** සිංහල · தமிழ் · English

> GeoCrack does not replace NBRI warnings or evacuation orders. It never tells anyone that a place is safe.

---

## What it does

### For residents
- **No sign-in for an emergency or a crack report.** The first screen has an Emergency button (in all three languages, before a language is even chosen) and Call 117; the next screen offers "Emergency" and "Report a crack" without an account. A person without an account may leave a call-back number. An account is only for following your reports and getting alerts.
- **Add to home screen and alerts on the phone:** GeoCrack installs like an app (it still opens when the network drops), and with Firebase Cloud Messaging a phone gets a notification **only when the GN officer confirms a warning** or sends a notice for that area.
- **Report a warning sign** with a photo, GPS location and an optional voice note. Before the camera opens, the app says how to take the photo safely: stay off the slope, put a coin beside the crack if it can be reached safely, and take it in daylight.
- **Pick on the map** shows the street address of the pin (OpenStreetMap) in a box the person can correct. It is sent to the officer as a note; the GN division always comes from the pin itself.
- The app finds the **GN division** from the location using Survey Department boundaries, and shows which GN officer the report goes to.
- **Gemini checks the photo** for NBRI warning signs and photo quality. If the same spot was reported before, it **compares the two photos** to see whether a crack is getting wider.
- **Rainfall** (past 24/72 hours) and the latest **NBRI warning level** for the DS division are added. Fixed rules decide Level 1–3. When the AI thinks a crack has **grown**, that is never Level 3 by itself: the officer gets both photos side by side near the top of the list and decides. Two different strong signs count only when the AI is at least 50% sure of each.
- The resident gets a clear message and next step in their own language, plus a reference number to track the report.
- **Status line on the home screen:** "No warnings for Hatton South · 8 mm of rain expected in the next 24 h · Keep watching for new cracks", or the highest warning and why. If nothing could be checked it says so in grey, never green.
- **Hazard watch:** one screen for landslide & rain, flood, and storm & cyclone. It shows the highest active level first, why (in plain words), the rain against NBRI's 75 / 100 / 150 mm lines, the next 24 hours of rain and wind, and the official warnings for the area.
- **Safety centres** opened by a GN officer, only within 15 km. If there are none, the app says so, gives 117, and links to schools and halls nearby on Google Maps, marked as not checked by a GN officer. Each centre shows **when an officer last checked it**; after 12 hours it says "not checked recently, call 117 first". An officer can open or close a centre only in their own DS division. Example centres are never used in a real warning.
- **Tell your neighbours:** a ready WhatsApp message with a link that opens the report form.
- **Felt a tremor?** Three taps (how strong, any damage, what they did) go only to the GN officer, who sees reports from the same division within an hour grouped as one event and decides whether to send a Tremor or Evacuation notice. The app never predicts earthquakes and never orders an evacuation itself. Added after the minor tremors near Badulla on 16 Dec 2026.
- **Latest DMC situation report** (for example Cyclone Kaani) with its source, the same in demo and live mode.
- **Demo mode** swaps in only the rain of Cyclone Ditwah's wettest day at that place, marked as demo everywhere it appears; official warnings stay live.
- **Ask for help**, including **"Someone from my home is missing"**: it goes only to that area's GN officer (top of their list, never public, no photos or ID numbers) and tells the family to call Police 119 or DMC 117 as well.
- **Also:** report a blocked road, a map, SOS, emergency numbers, and an assistant for questions. If Gemini is down, the assistant still answers its suggested questions from the app's own data.

### Drive Mode
- A phone on the windscreen sends one photo every 4 seconds while the car moves. The driver touches nothing.
- **Gemini** takes a quick look. No hazard: the photo is dropped and never saved. A hazard: it is reported with the photo, place and time.
- A stronger Gemini check and **Roar AI** then look at the same photo, and the app adds the rain, the NBRI level and nearby reports for the officer.
- One rockfall is **one card**, however many photos or phones see it.
- The officer's screen asks for news every 3 seconds. **Only after the officer confirms** do other drivers near it get a warning: **spoken first**, with a big picture that closes itself after 10 seconds. While the car moves there is no button on it. The distance stays in a small strip.
- For a test on a table, Drive Mode can play a video file. Those reports are marked as a test everywhere and never send a notification.

### For GN officers
- **One case at a time**, worst first, with the evidence and one main button.
- **Sign in with an officer ID and PIN** (or the PIN alone). The GN division comes from the officer's account, set by the admin on the server; it cannot be chosen in the browser.
- **Rain watch list** for every DS division, updated by itself: divisions expecting 75, 100 or 150 mm in the next 24 hours (NBRI's lines), with open crack reports first. A GN officer sees their own division and district. It is labelled as a forecast, not an NBRI warning. In demo mode it shows the wettest day of Cyclone Ditwah.
- An **inbox sorted by level** with the photo, signs found, crack comparison, rainfall and a short Gemini summary.
- The officer **confirms, changes or dismisses** the level. Residents are alerted **only after the officer confirms**.
- **Reports about one event are grouped:** open reports from one GN division less than 6 hours and less than 1 km apart show as one banner ("5 reports from Hatton South · 4 different people or phones · highest Level 2"), and the event more people report goes higher. Each report keeps its own card and status, so one fake cannot ride along with real ones.
- **Who sent it:** each card shows signals to help the GN check, never to decide: sent without an account, the same photo sent before, a photo **Google Cloud Vision** finds on the web, a low **Google reCAPTCHA** score, earlier dismissed reports from the same phone, and a call-back number.
- **QR posters:** an A4 page for each GN division (or a whole DS division at once) in three languages. The code opens the report form. The officer sees how many phones came from posters, WhatsApp and SMS links in the last 7 days: numbers only, with no phone number, name or internet address.
- **SMS preview:** the exact words, number of parts and cost of three messages (heavy rain, leave now, safety centres). **Nothing is sent**; real sending needs an agreement with the DMC. "Leave now" has no link, covers one GN division, names one real centre checked in the last 12 hours, and needs the NBRI or DMC approval written down. Links stop after 3 days.
- **Phone report:** for people without a smartphone or internet who call the GN or 117, the officer enters the report on the board (their own division only), marked as a phone report.
- A road-hazard board, an overview of all reports with filters, follow-up photos, NBRI bulletin upload, and an assistant for drafting notes to the DS office.

### Official warnings
- Read **directly from the Department of Meteorology's warning list** (meteo.gov.lk): official, no AI and no quota needed, with the **Department's own Sinhala and Tamil text** and its "what to do" advice.
- Matched to the person's area by district and DS division (e.g. "Haldummulla and Haputale in Badulla" applies to those DS divisions only). Sea-area warnings are listed but never shown as "for your area" on land.
- If meteo.gov.lk can't be reached, Gemini with Google Search finds the current official warnings instead, each with a source link.
- Landslide warnings come from **NBRI**. A notice counts for 24 hours after it was issued; after that the app says "No current NBRI warning" and when the last one was, instead of showing an old warning as current. Flood and cyclone pages link only to Sri Lankan government sources (Irrigation Department, DMC, Department of Meteorology).

### Reliability and safety
- **Every report is saved before the AI runs.** If Gemini is unavailable or out of quota, the report is kept and sent to the GN for manual review at a temporary Level 2 (amber: "AI Assessment Unavailable – Manual Verification Required").
- The AI **never sets the level** and **never approves a return home**. Fixed rules and the GN officer decide.
- Safety messages in Sinhala and Tamil are **fixed sentences**, never translated live. They were drafted with AI help, so they are marked as drafts in the code until native speakers have checked every line.
- **Photos, voice notes and locations are private.** They need a login to open, and each GN officer sees only their own area. The public map shows only GN-verified road hazards.
- **Speed:** the photo check asks Gemini for little "thinking", fetches rain and forecasts at the same time, and writes the officer's summary after the resident has the result. Each report records how long each step took, and the result card shows the total.
- **Floods of reports:** without an account, one phone can send 6 reports an hour (30 with an account; both can be changed). An **emergency is never limited**: the same phone pressing it again within 10 minutes is joined to its first emergency instead of alerting the GN twice. reCAPTCHA and the other signals only mark a report for the GN; they never hide it.
- Officer sessions end after 12 hours. **Wrong PINs are counted for each officer ID**: after 5 the sign-in waits 1 minute, then 5, then 15 at most. The officer's own phone is not locked out by someone else's guesses, and a supervisor sees every wrong try and can unlock. With no officer accounts set, officer sign-in is switched off.
- National ID numbers are **never stored in full**: the last 4 characters, and a fingerprint locked with a secret key (HMAC) that is kept outside the data. Without that key on the server only sign-up is switched off; emergencies and reports still work.
- **AI money has an order:** Drive Mode stops first (half of the day's limit), then the chat, then translations. The last 20% is only for residents' photos and official warnings. The officer sees a note at 80%.
- The Gemini API key stays on the server and is never sent to the browser. An optional backup key takes over if the first one runs out of quota.
- Each of these is checked by an automatic test on every push (see [Tests](#tests)).

---

## Google products used

| Product | What it does in GeoCrack |
|---|---|
| **Gemini API** | Checks photos for NBRI warning signs (structured JSON), compares two photos of the same crack, checks road-blockage photos, transcribes voice notes (Sinhala, Tamil, English and mixed), reads NBRI bulletin PDFs, writes short GN summaries, and translates notes people type. Backup models are used if the main model is busy. |
| **Grounding with Google Search** | Landslide and road-closure news, each with a source link, and official warnings when meteo.gov.lk can't be reached. News stays marked "not verified" until a GN confirms it. |
| **Agent Development Kit (ADK)** | The resident and GN officer assistants. They can only call small read-only tools over GeoCrack's own data. |
| **Vertex AI** | Optional: the same Gemini calls through the Google Cloud project instead of an AI Studio key (no free-tier daily cap; Cloud Run's own service account, no key). One setting, see [docs/GOOGLE_SETUP.md](docs/GOOGLE_SETUP.md). |
| **Google AI Studio** | Used to write and test the prompts and JSON schemas. |
| **Cloud Vision API** | Web detection: is this photo already on the web? Shown to the GN as a signal, never used to reject a report. |
| **reCAPTCHA** | Reports sent without an account get a score; a likely script is marked for the GN, never refused. |
| **Firebase Cloud Messaging** | Phone notifications of warnings the GN has confirmed and of GN notices, in the resident's language. |
| **Cloud Run, Cloud Build, Secret Manager, Cloud Storage** | Hosting, building from source, the Gemini keys and officer accounts, and the data and photos. |
| **Cloud Firestore** | Optional live copy of reports and alerts (without ID numbers or photos). |
| **Google Maps** | Walking directions to a safety centre, and nearby hospitals, schools and halls (plain links, no API key). |

---

## Other services

| Service | What it does in GeoCrack |
|---|---|
| **Roar AI** | A second, separate opinion on road photos. The officer sees whether the two AIs agree. Off until `ROAR_API_KEY` and `ROAR_BASE_URL` are set. |
| **MCP hazard service** (`mcp_server/`) | A small separate service that lets other AI assistants ask for officer-confirmed road hazards. Read only, no personal details. |

---

## Architecture

![GeoCrack system architecture](docs/architecture.png)

```
Browser (React, phone or laptop)
        │  HTTPS / JSON
        ▼
Python FastAPI server (Google Cloud Run)
  ├─ Report pipeline: save first → GN division → Gemini photo check → rainfall + NBRI level → rules
  ├─ Alerts & incidents: GN confirms before residents are alerted
  ├─ Officer accounts: area fixed per account, 12-hour sessions
  ├─ Assistant: Google ADK agent
  └─ Background workers: warning feeds, retries, notification queue
        │
        ├─► Gemini API + Grounding with Google Search
        ├─► Department of Meteorology warnings, NBRI warning feed + bulletin PDFs, Open-Meteo (rainfall)
        └─► Storage: private Cloud Storage bucket (reports, photos, voice notes)
```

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
OFFICER_ACCOUNTS={"gn-test": {"pin": "1234", "name": "Test GN", "gn": "Hatton South"}}
```
`OFFICER_ACCOUNTS` lists the GN officer accounts: an ID, a PIN, a name and the GN division the account may see (`"__all__"` for a supervisor who sees every division). Use test values only. Never commit `.env`; it is already in `.gitignore`.

### 3. Start the server
```bash
uvicorn api:app --port 8000
```
Open **http://localhost:8000**. The web app is already built in `web/dist`, so nothing else is needed.

- **Resident:** choose a language → "I live here" → sign up with a **made-up** NIC number for testing. The sign-up code is shown on screen (SMS is simulated).
- **GN officer:** choose "I am a GN officer" and enter an officer ID and PIN from `OFFICER_ACCOUNTS`.
- **No GPS on a laptop?** Use "Pick on the map", or open "Demo places (for testing)".

Data is saved in the `data/` folder, which is created automatically and never committed.

### 4. Change the web app
```bash
cd web
npm install
npm run dev      # development server; forwards /api to port 8000
npm run build    # rebuilds web/dist
```

### 5. Run the tests
```bash
pytest
```

---

## Tests

`pytest` runs **136 tests** in a few seconds, and GitHub Actions runs them on every push (badge at the top), together with a build of the web app. Gemini and the internet are replaced by fakes, so the tests are free, never touch real data and need no API key.

| File | What it checks |
|---|---|
| `tests/test_rules.py` | The NBRI-based level rules (26 tests) |
| `tests/test_met_feed.py` | Reading Department of Meteorology warnings: levels, the Department's own Sinhala and Tamil text, district and DS matching, sea warnings, expired warnings |
| `tests/test_warnings_age.py` | Old NBRI notices: a notice counts for 24 hours, a 25-hour-old one gives no warning, an unreadable date still warns |
| `tests/test_round2.py` | Safety centres within 15 km only, the typed address never changes the GN division, "someone is missing" goes to the top of that GN's list, the rain watch list, assistant answers without Gemini, the AI key status kept private, the DMC situation card (same in demo and live mode), demo mode changing only the rain, tremor reports grouped for the GN, GN notices starting on the officer's own division, and the faster photo check (timings, the officer summary written afterwards, low thinking with a fallback) |
| `tests/test_finals.py` | Final round: reports and emergencies without an account, the call-back number, the limit per phone (never for an emergency), a repeat emergency joined to the first, the same photo found again after resizing, Cloud Vision web matches and low reCAPTCHA scores shown to the GN (never refused), reports grouped per GN division, distance (1 km) and person, phone reports only in the officer's own division, phone notifications only after the GN confirms, and Gemini through Vertex AI |
| `tests/test_geocrack2.py` | Drive Mode, the second AI, the evidence for the officer, the MCP service, the daily AI limit and who stops first, and road photos copied from the web (also when they join another report) |
| `tests/test_reach.py` | SMS previews (parts, no example centre, approval, 3-day links), the QR code read back from the poster, one poster for every GN division, and visit counts that keep numbers only |
| `tests/test_security.py` | Officer sign-in (off with no accounts, wrong PIN, a name typed in the ID box, area from the account, waiting times and unlock, expired sessions), the secret key for NIC numbers, officers seeing only their own area, private photos, saving reports when Gemini is down, NIC privacy, no resident alert before the officer confirms, and the API key never appearing in a response |

---

## Evaluation

`eval/run_eval.py` asks Gemini the same questions the app asks about a labelled set of photos (`eval/labels.csv`) and writes the results to [`eval/results/summary.md`](eval/results/summary.md), with the model, date and number of photos at the top. Photos are sent at most 1280 px on the long side, as the app does.

```bash
python -m eval.run_eval
```

Latest run (2 Jan 2027, `gemini-3.8-flash`, 33 labelled photos: 5 our own, 10 from the web, 18 AI-generated, reported separately): Gemini found a sign in all 26 photos that had one (95% CI 87–100%, Wilson), named the right type in 22 of 26, and agreed with a person on photo quality 33/33, but raised a medium/high sign on 1 of the 3 photos with no sign. None of our own 5 photos shows a strong sign, so that result rests on web and AI-generated photos. We have only two before/after crack pairs: Gemini saw growth in both and named the kind of change correctly in one, so the crack-change check is not relied on yet. That is why the AI only describes what it sees, and the level is set by fixed rules and confirmed by the GN officer. The next step is a larger set of field photos labelled by NBRI officers.

**Cyclone Ditwah forecast test** (`eval/ditwah/`): using the real record of 140 DS divisions (92 reached Level 3) and the forecasts that were available a day ahead, a 100 mm-in-24-hours rule flagged 91 of the 92 red divisions before their red warning (95% CI 94–99.8%), a median of 32 hours ahead, and also flagged 32 of the 48 divisions that never went red. One storm only; not yet reviewed by NBRI.

---

## Optional settings

| Variable | Purpose |
|---|---|
| `OFFICER_PIN` | Older single-PIN setting: one demo supervisor account (`gn-demo-1`) that sees every division |
| `GEMINI_API_KEY_BACKUP` | A second Gemini key, ideally from another project, used if the first runs out of quota |
| `GEMINI_API_KEY` with commas | Several keys in one setting, `key1,key2,key3`; the app moves to the next when one runs out |
| `GEMINI_FALLBACK_MODELS` | Backup models if the main one is busy |
| `NIC_HASH_KEY` | Secret key (32 characters or more) for the fingerprints of NIC numbers. Needed on a server for sign-up; a laptop makes its own. Make it once and never change it ([docs/GO_LIVE.md](docs/GO_LIVE.md)) |
| `AI_DAY_LIMIT_USD` | The most to spend on paid Gemini calls in a day (default 5) |
| `GEOCRACK_PUBLIC_URL` | The address printed on posters (otherwise the address the page was opened on) |
| `GEOCRACK_SHORT_LINK` | An official short address for SMS links, when there is one |
| `API_SECRET` | Sign-in secret (otherwise created in `data/`) |
| `TZ` | Set to `Asia/Colombo` on servers that run on UTC |
| `GOOGLE_GENAI_USE_VERTEXAI`, `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION` | Gemini through Vertex AI instead of an API key (`true`, your project ID, `global`) |
| `VISION_WEB_CHECK` | `1` turns on the Cloud Vision web check of photos |
| `RECAPTCHA_SITE_KEY`, `RECAPTCHA_SECRET` | reCAPTCHA for reports sent without an account |
| `FIREBASE_API_KEY`, `FIREBASE_PROJECT_ID`, `FIREBASE_SENDER_ID`, `FIREBASE_APP_ID`, `FCM_VAPID_KEY` | Phone notifications with Firebase Cloud Messaging |
| `BIMSANNA_LIMIT_ANON`, `BIMSANNA_LIMIT_USER` | Reports an hour from one phone without / with an account (default 6 and 30) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_TLS`, `GN_EMAIL_TO`, `APP_URL` | Optional email alerts to the GN officer |

---

## Deploy to Google Cloud Run

Step-by-step PowerShell commands are in **[`docs/DEPLOY.md`](docs/DEPLOY.md)**: storage bucket, secrets in Secret Manager, and the deploy command. Reports are kept in a private Cloud Storage bucket, so nothing is lost on restart. Officer accounts (`OFFICER_ACCOUNTS`) and the Gemini key are stored as secrets, never in the code.

---

## Project layout

| Path | What's in it |
|---|---|
| `api.py` | FastAPI server: all API routes, officer accounts, and serves the web app |
| `core/` | Pipeline, rules, Gemini calls, assessment and fallback, GN boundaries, warnings (`met_feed.py`), label words (`labels.py`) |
| `web/src/` | React web app source |
| `web/dist/` | Built web app (served by `api.py`) |
| `data_static/` | GN and DS boundaries (Survey Department), Tamil GN names |
| `eval/` | Gemini evaluation: labels, runner and results |
| `tests/` | Automatic tests (`pytest`), run on every push by `.github/workflows/tests.yml` |
| `tools/` | Helper scripts: GN data packing, Tamil names, backup and bucket checks |
| `docs/` | Cloud Run deployment guide, Google services setup (`GOOGLE_SETUP.md`) and the architecture diagram |

---

## What works today and known limits

**Works:** the full resident-to-GN flow (photo → Gemini check → crack comparison → rainfall + NBRI level → rules → GN confirms → alert), voice notes, road hazards, map, SOS, Hazard watch, official Department of Meteorology warnings, road news via Google Search, NBRI PDF reading, both assistants, all three languages, officer accounts with fixed areas, and saving reports when AI is unavailable.

**Limits:**
- Household SMS alerts are **simulated** and the SMS screen is a **preview**. There are no real SMS messages yet.
- The Sinhala and Tamil words added on 2 January 2027 (SMS, posters, sign-in help) are drafts until a fluent speaker has read them.
- Some GN divisions use **demo households**, labelled as demo.
- Officer accounts are set by the admin on the server; there is no self sign-up for officers.
- Our labelled photo test set is small, and some test photos are from the web or AI-generated (reported separately). That is why the AI never sets the level on its own.
- The Department of Meteorology feed is the list its own website uses, not a published service; if it changes, GeoCrack falls back to Google Search.
- On the free Gemini tier, heavy use can hit the daily quota. Reports are then sent to the GN for manual review.
- Phone notifications need Firebase set up; on an iPhone they work only after GeoCrack is added to the home screen (iOS 16.4 or later).
- Signing in does not prove who someone is (the SMS code is simulated and ID numbers are not checked against government records). GeoCrack relies on the GN officer, grouped reports and the signals above instead.
- Laptops without GPS give an approximate location. The app warns about this and offers "Pick on the map".

## What's next
Real SMS through the DMC that names the safety centre, and an official short web address for it, with "I've arrived" and "I need help" replies; a pilot proposal with NBRI for a few GN divisions in Badulla or Kandy; a larger photo test set labelled by NBRI officers; a USSD/phone option for people without smartphones; offline photo capture for storms; and official data agreements with the Department of Meteorology and the Irrigation Department (river levels).

---

## Data sources
- **NBRI:** landslide warning signs, rainfall thresholds and early-warning bulletins
- **Survey Department of Sri Lanka:** GN and DS division boundaries
- **Department of Meteorology:** official weather warnings, read from meteo.gov.lk
- **Irrigation Department, Disaster Management Centre:** flood and disaster information (linked)
- **Open-Meteo:** rainfall and wind forecasts
- **OpenStreetMap (Nominatim):** the street address of a picked pin

## AI tools used to build it
Claude (by Anthropic) was our main coding assistant: it helped write and debug the back end and front end and plan features. We read, tested and changed the code ourselves. Google AI Studio was used to test Gemini prompts and JSON formats. Google Antigravity was used as our editor.

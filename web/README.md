# GeoCrack web app (React + Firebase)

The React app (this folder) is the new front end for residents and GN officers.
`api.py` in the main folder is a small Python API over the same `core/` code the Streamlit
app uses: the Gemini checks, the NBRI feed, the rain data, the alerts and the translations.
The Gemini key stays in `.env` on the laptop and never reaches the browser.

```
phone / laptop browser ──► React app (web/dist) ──► api.py (FastAPI) ──► core/ ──► Gemini, NBRI, Open-Meteo
                                                         └──► Cloud Firestore copy (optional, free)
```

## Run it (one terminal)

```powershell
cd Bimsanna\bimsanna
pip install -r requirements.txt
uvicorn api:app --port 8000
```
Open http://localhost:8000. `web/dist` is already built, so you don't need Node to run it.

## Share it (second terminal)

```powershell
cloudflared tunnel --url http://localhost:8000
```
Send the `https://….trycloudflare.com` link. It works on phones, and the location button
works because the link is https.

## Change the React code

```powershell
cd web
npm install          # first time only
npm run dev          # http://localhost:5173, live reload; api.py must be running on 8000
npm run build        # writes web/dist, which api.py serves
```

## Design (Dec 2026)

- `src/styles.css`: all colours and sizes are at the top. Red, amber, yellow and green are used only for danger levels.
- `src/ui.jsx`: the moving ground map (`Terrain`), the split name (`Wordmark`), the side panel and the sliding tab highlight.
- `src/icons.jsx`: every icon, from Lucide. No emoji in the interface.
- Fonts (Yaldevi for Sinhala and English, Noto Sans Tamil) are bundled, not loaded from Google.
- `motion` runs the animations. People who turn on "reduce motion" on their device get still screens.

## Firebase (free Spark plan)

**Hosting** (puts the React app on `https://<project>.web.app`):
1. Create a project at https://console.firebase.google.com (Analytics not needed).
2. Put the project ID in `.firebaserc`.
3. Run `npm install -g firebase-tools`, then `firebase login`.
4. Run `cd web && npm run build && cd ..`, then `firebase deploy --only hosting`.
5. The hosted app needs to know where the API is. Open it once as
   `https://<project>.web.app/?api=https://xxxx.trycloudflare.com`.
   It remembers the address; open the same link again when the tunnel link changes.

**Firestore** (a cloud copy of reports, alerts, road hazards and residents):
1. Go to Console → Build → Firestore Database → Create database (production mode).
2. Go to Project settings → Service accounts → Generate new private key. Save the file as
   `firebase-key.json` in the project folder. It is gitignored, so never commit it.
3. Add `FIREBASE_CREDENTIALS=firebase-key.json` to `.env`, then restart `uvicorn`.
4. Check http://localhost:8000/api/health, which shows `"firestore": {"enabled": true, ...}`.
5. Deploy the rules: `firebase deploy --only firestore:rules`. Browsers can't read the data;
   only the server key can.

Residents are copied with the masked NIC only: no NIC hash and no login token. Photos stay on
the laptop, because Cloud Storage needs the paid plan.

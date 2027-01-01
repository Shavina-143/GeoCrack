# Switching on the Google services (final round)

Every service below is **optional and off until you set it**. The app works the same without them, so do
them one at a time and test after each. Each step says how to undo it.

Our project: `involuted-forge-503307-s2` · project number `816890332615` · region `asia-south1` · service `geocrack`.
Run the commands in PowerShell in the project folder. Never paste a key or secret into a chat or into GitHub.

**First, find the service account Cloud Run uses** (you need it in steps 1, 2 and 4):

```powershell
gcloud run services describe geocrack --region asia-south1 --format="value(spec.template.spec.serviceAccountName)"
```

If it prints nothing, it is the default one: `816890332615-compute@developer.gserviceaccount.com`.
Below it is written as `SA`. Replace it with the real name.

---

## 1. Gemini through Vertex AI (no daily free-tier cap)

The AI runs on a project of its own, `geocrack-519318`, so its cost and credits are separate from the live site.

**On your computer (the live site does not change):**

```powershell
gcloud.cmd services enable aiplatform.googleapis.com --project=geocrack-519318 --account=OWNER_EMAIL
```

```powershell
gcloud.cmd auth application-default login --project=geocrack-519318
```

A browser opens: choose the Google account that owns `geocrack-519318`. Wait about 5 minutes after the first command, then:

```powershell
python tools/check_vertex.py
```

It must end with `READY`. To use it in the app on your computer, add these three lines to `.env`:
`GOOGLE_GENAI_USE_VERTEXAI=true`, `GOOGLE_CLOUD_PROJECT=geocrack-519318`, `GOOGLE_CLOUD_LOCATION=global`.

**Money (measured on 1 Jan 2027 with 7 road photos):** one quick look costs about $0.0006, so one phone in Drive Mode for an
hour (900 photos) is about $0.54. Each hazard that gets the stronger check adds about $0.006. A $10 a month budget alert named
"GeoCrack AI, 10 USD a month" is on for `geocrack-519318`, with emails at 50%, 90% and 100%. It does **not** stop the spending.

**On the live site (only when we decide to go live).** The first command is run by the owner of `geocrack-519318`, the second
by the owner of the live project:

```powershell
gcloud.cmd projects add-iam-policy-binding geocrack-519318 --member="serviceAccount:SA" --role="roles/aiplatform.user"
gcloud.cmd run services update geocrack --project=involuted-forge-503307-s2 --region asia-south1 --update-env-vars GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_PROJECT=geocrack-519318,GOOGLE_CLOUD_LOCATION=global
```

- **Test:** send one photo, then `https://…/api/health` shows `"gemini": "Vertex AI"`.
- If the log says a model is **not found**, set `GEMINI_MODEL` to one that Model Garden in the Cloud console lists, or undo.
- **Undo:** `gcloud.cmd run services update geocrack --project=involuted-forge-503307-s2 --region asia-south1 --update-env-vars GOOGLE_GENAI_USE_VERTEXAI=false`

## 2. Cloud Vision: is this photo already on the web?

```powershell
gcloud services enable vision.googleapis.com
gcloud run services update geocrack --region asia-south1 --update-env-vars VISION_WEB_CHECK=1
```

- First 1,000 checks a month are free, then about $3.50 per 1,000.
- **Test:** report a photo you downloaded from a news site. After a few seconds the GN card shows "Photo found online".
- If nothing appears and the logs show 403: `gcloud projects add-iam-policy-binding involuted-forge-503307-s2 --member="serviceAccount:SA" --role="roles/serviceusage.serviceUsageConsumer"`
- **Undo:** `--update-env-vars VISION_WEB_CHECK=0`

## 3. reCAPTCHA for reports sent without an account

1. Open <https://www.google.com/recaptcha/admin/create> (signed in with the Google account of the Cloud project).
2. Label `GeoCrack`, type **Score based (v3)**, domains: `geocrack-816890332615.asia-south1.run.app` and `localhost`.
3. Copy the **site key** (public) and the **secret key** (private).
4. Save the secret in Secret Manager (Console → Security → Secret Manager → Create secret, name `recaptcha-secret`, paste the secret key). Then:

```powershell
gcloud secrets add-iam-policy-binding recaptcha-secret --member="serviceAccount:SA" --role="roles/secretmanager.secretAccessor"
gcloud run services update geocrack --region asia-south1 --update-secrets RECAPTCHA_SECRET=recaptcha-secret:latest --update-env-vars RECAPTCHA_SITE_KEY=PASTE_SITE_KEY
```

- A low score only **marks** the report for the GN ("May be automated"). It never blocks a report or an emergency.
- **Undo:** `gcloud run services update geocrack --region asia-south1 --remove-env-vars RECAPTCHA_SITE_KEY`

## 4. Phone notifications (Firebase Cloud Messaging)

1. <https://console.firebase.google.com> → **Add project** → choose the existing Google Cloud project `involuted-forge-503307-s2` (the free Spark plan is enough).
2. Project settings → General → **Add app → Web** (name `GeoCrack`). Copy four values from the config it shows: `apiKey`, `projectId`, `messagingSenderId`, `appId`. They are public (they go to the browser).
3. Project settings → **Cloud Messaging** → Web configuration → Web Push certificates → **Generate key pair**. Copy the key.
4. Then:

```powershell
gcloud services enable fcm.googleapis.com
gcloud projects add-iam-policy-binding involuted-forge-503307-s2 --member="serviceAccount:SA" --role="roles/firebasecloudmessaging.admin"
gcloud run services update geocrack --region asia-south1 --update-env-vars FIREBASE_API_KEY=PASTE,FIREBASE_PROJECT_ID=involuted-forge-503307-s2,FIREBASE_SENDER_ID=PASTE,FIREBASE_APP_ID=PASTE,FCM_VAPID_KEY=PASTE
```

- **Test:** on an Android phone in Chrome, open the app → home page → **Turn on alerts** → Allow.
  On the officer side, confirm a warning for that GN division: the phone shows the notification.
  An iPhone needs GeoCrack added to the home screen first (Share → Add to Home Screen), iOS 16.4 or later.
- Notifications go out **only when the GN confirms a warning** or sends a GN notice. Never before.
- **Undo:** `gcloud run services update geocrack --region asia-south1 --remove-env-vars FCM_VAPID_KEY`

## 5. Uptime check (Cloud Monitoring, no code)

Console → Monitoring → **Uptime checks** → Create: protocol HTTPS, host `geocrack-816890332615.asia-south1.run.app`,
path `/api/health`, every 5 minutes, alert by email to the team. You get an email if the app stops answering.

## 6. On the demo day

- Judges may send many reports from one phone without an account. Raise the limit for the day:
  `gcloud run services update geocrack --region asia-south1 --update-env-vars BIMSANNA_LIMIT_ANON=30`
- Open the live site 5 minutes before you present (Cloud Run sleeps when nobody uses it).
- `https://…/api/health` shows which Google services are on: `"google": {"gemini": …, "photo_web_check": …, "recaptcha": …, "push": …}`.

After the competition: rotate the Gemini key, the reCAPTCHA secret and the officer PINs.

---

# New in GeoCrack 2.0

## SMS code at the first sign-in (Firebase Phone Auth)

Costs about $0.24 for each SMS to a Sri Lankan number. Do step 4 above first.

1. Firebase console → Authentication → Sign-in method → turn on **Phone**. The project must be on the Blaze plan.
2. Authentication → Settings → **SMS region policy** → allow only Sri Lanka. This stops people abroad from spending your money.
3. Authentication → Settings → **Authorised domains** → add the address of the live app.
4. For the demo, add a test number and code under Sign-in method → Phone → **Phone numbers for testing**. No SMS is sent for it.
5. `gcloud run services update geocrack --region asia-south1 --update-env-vars SMS_LOGIN=1`

- **Undo:** the same command with `SMS_LOGIN=0`. The code is then shown on the screen and marked as a simulation.

## Roar AI second opinion

Save the key in Secret Manager as `roar-key`, then:

```powershell
gcloud run services update geocrack --region asia-south1 --update-secrets ROAR_API_KEY=roar-key:latest --update-env-vars ROAR_BASE_URL=https://api.roar-ai.com/v1
```

- **Undo:** `gcloud run services update geocrack --region asia-south1 --remove-env-vars ROAR_BASE_URL`
- Tested on 1 January 2027 with the real service: 6 to 12 seconds and about $0.0016 for each photo. The key stops at $10 a month.

## Drive Mode settings (all optional)

| Setting | Default | Meaning |
|---|---|---|
| `DRIVE_EVERY_S` | 4 | seconds between photos |
| `DRIVE_MIN_CONFIDENCE` | 0.6 | how sure the quick look must be before it reports |
| `GEMINI_QUICK_MODELS` | `gemini-3.5-flash-lite,...` | models for the quick look |
| `GEMINI_TTS_MODELS` | `gemini-3.8-flash-tts,...` | models for the spoken warnings |

The free Gemini key allows about 20 checks a day, which is about one minute of Drive Mode. Switch on Vertex AI (step 1) before the demo.

## MCP hazard service

Its own small service, so it can never touch the app: `gcloud run deploy geocrack-mcp --source mcp_server --region asia-south1`.
The address for AI assistants ends in `/mcp`.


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

```powershell
gcloud services enable aiplatform.googleapis.com
gcloud projects add-iam-policy-binding involuted-forge-503307-s2 --member="serviceAccount:SA" --role="roles/aiplatform.user"
gcloud run services update geocrack --region asia-south1 --update-env-vars GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_PROJECT=involuted-forge-503307-s2,GOOGLE_CLOUD_LOCATION=global
```

- Uses the free-trial credits of the Cloud project instead of the AI Studio key's 20-a-day limit.
- **Test:** send one photo, then
  `gcloud run services logs read geocrack --region asia-south1 --limit 100 | Select-String "checked in|Gemini"`.
  `https://…/api/health` now shows `"gemini": "Vertex AI"`.
- If the log says a model is **not found**, that model name isn't offered on Vertex AI in `global` yet:
  set `GEMINI_MODEL` to one that is (Vertex AI console → Model Garden), or undo.
- **Undo:** `gcloud run services update geocrack --region asia-south1 --update-env-vars GOOGLE_GENAI_USE_VERTEXAI=false`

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

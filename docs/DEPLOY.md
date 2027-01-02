# Deploying GeoCrack to Cloud Run (persistent storage)

Updating the live app to version 2.0? Use [GO_LIVE.md](GO_LIVE.md) instead. This page is for a first installation.

GeoCrack keeps reports, road reports, residents, alerts, photos and voice notes in the `data/`
folder. On Cloud Run that folder is a **private Cloud Storage bucket mounted at `/workspace/data`**,
so nothing is lost when the server restarts or a new version is deployed.

| What | Where |
|---|---|
| Report / road report / user records (JSON) | `gs://BUCKET/*.json` |
| Original photos | `gs://BUCKET/photos/...` |
| Original voice notes | `gs://BUCKET/audio/...` |
| Gemini key, officer PIN, sign-in secret | Secret Manager (never in the code or the bucket) |

**One instance only** (`--max-instances 1`). Cloud Storage has no file locking (last write wins),
so two servers writing the same file could lose a change. One server keeps all writes in order.
Running several instances would need a database such as Firestore instead of files.

All commands are for **PowerShell**, run in the project folder.

## 0. Settings (change the first line)

```powershell
$PROJECT = "geocrack-devfest"          # your Google Cloud project id
$REGION  = "asia-south1"               # Mumbai, closest to Sri Lanka
$BUCKET  = "$PROJECT-geocrack-data"    # must be unique in the world
$SA      = "geocrack-run@$PROJECT.iam.gserviceaccount.com"
gcloud config set project $PROJECT
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com storage.googleapis.com secretmanager.googleapis.com iam.googleapis.com
```

Billing must be on for the project. Set a budget alert (Billing → Budgets & alerts).

## 1. Private bucket

```powershell
gcloud storage buckets create gs://$BUCKET --location=$REGION --uniform-bucket-level-access --public-access-prevention
```

`--public-access-prevention` makes it impossible to make files public by mistake.

## 2. Service account with only what it needs

```powershell
gcloud iam service-accounts create geocrack-run --display-name "GeoCrack Cloud Run"
gcloud storage buckets add-iam-policy-binding gs://$BUCKET --member="serviceAccount:$SA" --role="roles/storage.objectUser"
```

It can read and write objects in this one bucket, and nothing else in the project.

## 3. Secrets (typed once, never saved in a file in the project)

```powershell
$k = Read-Host "Gemini API key"; Set-Content -NoNewline -Path $env:TEMP\s.txt -Value $k
gcloud secrets create gemini-api-key --data-file="$env:TEMP\s.txt"
$p = Read-Host "Officer PIN"; Set-Content -NoNewline -Path $env:TEMP\s.txt -Value $p
gcloud secrets create officer-pin --data-file="$env:TEMP\s.txt"
Set-Content -NoNewline -Path $env:TEMP\s.txt -Value ([guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N"))
gcloud secrets create api-secret --data-file="$env:TEMP\s.txt"
Remove-Item $env:TEMP\s.txt
foreach ($s in "gemini-api-key","officer-pin","api-secret") { gcloud secrets add-iam-policy-binding $s --member="serviceAccount:$SA" --role="roles/secretmanager.secretAccessor" }
```

## 4. Move the existing data (optional: skip to start with an empty app)

```powershell
python tools\backup_data.py                     # inventory + backup zip + manifest, changes nothing
gcloud storage rsync --recursive data gs://$BUCKET
python tools\verify_bucket.py $BUCKET backups\manifest-<time>.json
```

Continue only when it prints **VERIFIED**. Keep `data\` and `backups\` on your laptop until the
deployed app shows your reports and photos (step 6).

## 5. Deploy

```powershell
gcloud run deploy geocrack --source . --region $REGION --service-account $SA `
  --allow-unauthenticated --execution-environment gen2 `
  --min-instances 0 --max-instances 1 --cpu 1 --memory 512Mi --no-cpu-throttling --timeout 300 `
  --add-volume "name=geodata,type=cloud-storage,bucket=$BUCKET" `
  --add-volume-mount "volume=geodata,mount-path=/workspace/data" `
  --set-secrets "GEMINI_API_KEY=gemini-api-key:latest,OFFICER_PIN=officer-pin:latest,API_SECRET=api-secret:latest" `
  --set-env-vars "GEMINI_MODEL=gemini-3.8-flash,TZ=Asia/Colombo"
```

Use the model name from your `.env`. If asked to create an Artifact Registry repository, answer **Y**.
`--min-instances 0` lets the app sleep when nobody uses it (the first page after that takes a few seconds);
peak memory is about 160-220 MB, so 512 MB is enough.

### Officer accounts (recommended)

`OFFICER_PIN` alone gives one demo supervisor account (`gn-demo-1`, sees every GN division).
For real officers, store their accounts as a secret; each account's GN division is fixed on the server:

```powershell
$acc = '{"gn-demo-1": {"pin": "CHOOSE-A-NEW-ONE", "name": "Demo supervisor", "gn": "__all__"}, "gn-hatton": {"pin": "CHOOSE", "name": "Hatton South GN", "gn": "Hatton South"}}'
Set-Content -NoNewline -Path $env:TEMP\s.txt -Value $acc
gcloud secrets create officer-accounts --data-file="$env:TEMP\s.txt"; Remove-Item $env:TEMP\s.txt
gcloud secrets add-iam-policy-binding officer-accounts --member="serviceAccount:$SA" --role="roles/secretmanager.secretAccessor"
```
Then add `OFFICER_ACCOUNTS=officer-accounts:latest` to `--set-secrets` in the deploy command.
Every PIN must be different (a PIN alone signs in to the one account it belongs to).

### Backup Gemini key (optional)

A second key, made in AI Studio with **"Create API key in new project"**, is used when the first one runs out of quota:
store it as secret `gemini-api-key-backup` (same three lines as above) and add
`GEMINI_API_KEY_BACKUP=gemini-api-key-backup:latest` to `--set-secrets`.

## 6. Check it really persists (do this once)

1. Open `https://<your-url>/api/health`: it must say `"persistent_storage": true`, and
   `"official_warnings": {"source": "met", ...}` once a warning page has been opened (Met Department feed reached).
2. Sign in as GN: your old reports (if you moved them) are on the Overview with their photos.
3. As a resident, send a crack report **with a photo and a voice note**. Note its GC number.
4. **Restart test:** `gcloud run services update geocrack --region $REGION --update-env-vars RESTART=1`
   (this starts a fresh server). Open the report again: photo and voice note still there.
5. **Redeploy test:** run the step 5 command again. Check the same report again.
6. Optional: `gcloud storage ls gs://$BUCKET/photos/` lists the photo files.

## Optional: email to the GN (free with a Gmail app password)

In-app notifications always work. To also email the GN when a report needs manual checking, add
(password as a secret, the rest as env vars):

```
SMTP_HOST=smtp.gmail.com  SMTP_PORT=587  SMTP_USER=you@gmail.com  SMTP_FROM=you@gmail.com
GN_EMAIL_TO=gn1@example.lk,gn2@example.lk  APP_URL=https://<your-url>
SMTP_PASSWORD -> secret "smtp-password" (a Gmail App Password, not your normal password)
```

The email has the report number and a link that needs GN sign-in; the photo is never attached.
SMS is not included: it needs a paid gateway (cost and sender registration must be settled first).

## Stop the charges after judging

```powershell
gcloud run services delete geocrack --region $REGION
```

The bucket keeps the data. Delete it too only if you are sure: `gcloud storage rm -r gs://$BUCKET`.

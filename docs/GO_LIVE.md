# Going live with GeoCrack 2.0

The old version keeps running until the very last command. Each part says how to test it and how to undo it.

| When | What | Who | Time |
|---|---|---|---|
| Tonight, 1 Jan | **Part 1.** A test copy in your own Google project, tried on real phones | You | 45 min |
| 2 Jan, before 11:00 | **Part 2.** The live app, next to the old version, then switch | You + teammate | 45 min |
| 2 Jan, 12:00 | Freeze. No more changes | Everyone | |

**2 January, 14:00:** Part 1 is done. The test copy is at <https://geocrack-877548960664.asia-south1.run.app>. All steps of the
phone test passed on a computer with a made-up camera and location (steps 3, 5 and 6 on a private copy with test accounts).
**Still to do: the same test on two real phones** (camera, location, loudspeaker, opening the app without signal) and one
officer sign-in. Demo mode is now off for visitors: to show the sample storm, sign in and switch it on in the account menu. The
times above have passed, so Part 2 needs a new decision from the team.

**The rule:** if the new version does not pass the phone test by 11:30 on 2 January, do not switch. Present from the test
copy of Part 1, or from the old live app.

**Why a test copy first?** A phone camera only works on an `https` address, so Drive Mode cannot be tried on a phone from the
laptop. It also shows that the new version starts on Google's servers, and it is a spare if your teammate cannot sign in.

Use PowerShell in the project folder, and **one window for a whole part** (the `$` names are forgotten when it closes).
Never paste a key, a PIN or a full settings page into a chat. The upload takes the files in this folder as they are, so first
check that this prints `geocrack-2-light`:

```powershell
git branch --show-current
```

---

## Before anything: a real spending limit (5 min, you)

There are no Google credits left, so Gemini is paid from your own billing account. The $10 email alert does not stop anything.
A **spend cap** does:

1. Google Cloud console → **Billing** → My Billing Account → **Budgets & alerts** → **Create new budget**.
2. Choose **Spend cap enforcement** (not "Alerts only"). Name: `GeoCrack AI stop`.
3. Project: `geocrack-519318`. Service: **Gemini Enterprise Agent Platform** (the new name of Vertex AI).
4. Amount: **20** USD. → Finish.

At $20 in a month Google pauses Gemini for this project, within minutes, so a little more may still be charged. Lifting it can
take up to an hour, so do not choose a very low number for the finale.

GeoCrack also has its own limit: it stops asking Gemini after about **$5 a day** (`AI_DAY_LIMIT_USD`) and officers then check
reports by hand. Drive Mode may use half of it (about 4.5 phone-hours), then it stops so that residents' photos still get checked. Roar AI stops at $10 a month.

---

## Part 1. The test copy (you, tonight)

Your own project `geocrack-519318`. The live app is not touched. Type your own Google address in the first line:

```powershell
$ME = "YOUR_GOOGLE_EMAIL"
```

**1.1 Switch on what it needs**

```powershell
gcloud.cmd services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com compute.googleapis.com --project=geocrack-519318 --account=$ME
```

**1.2 An identity for the app, and its permissions**

```powershell
$SA = "geocrack-run@geocrack-519318.iam.gserviceaccount.com"
```

```powershell
gcloud.cmd iam service-accounts create geocrack-run --display-name="GeoCrack" --project=geocrack-519318 --account=$ME
```

```powershell
gcloud.cmd projects add-iam-policy-binding geocrack-519318 --member="serviceAccount:$SA" --role="roles/aiplatform.user" --condition=None --account=$ME --format="value(etag)"
```

```powershell
gcloud.cmd projects add-iam-policy-binding geocrack-519318 --member="serviceAccount:877548960664-compute@developer.gserviceaccount.com" --role="roles/run.builder" --condition=None --account=$ME --format="value(etag)"
```

**1.3 A private place for reports and photos**

```powershell
gcloud.cmd storage buckets create gs://geocrack-519318-data --location=asia-south1 --uniform-bucket-level-access --public-access-prevention --project=geocrack-519318 --account=$ME
```

```powershell
gcloud.cmd storage buckets add-iam-policy-binding gs://geocrack-519318-data --member="serviceAccount:$SA" --role="roles/storage.objectUser" --project=geocrack-519318 --account=$ME --format="value(etag)"
```

**1.4 The secrets.** The last one asks you for an officer PIN: a new one, 4 digits or more. Use 6 or more where real people's details are saved.

```powershell
python tools/put_secret.py roar-key --env ROAR_API_KEY --project geocrack-519318 --account $ME --sa $SA
```

```powershell
python tools/put_secret.py api-secret --random --project geocrack-519318 --account $ME --sa $SA
```

```powershell
python tools/put_secret.py officer-pin --ask --project geocrack-519318 --account $ME --sa $SA
```

One more, new since 2 January. It locks the fingerprints of NIC numbers. **Make it once and never change it**: with a new one,
people who signed up before could not be recognised. Without it, new sign-ups are switched off; reports, emergencies and
officers still work.

```powershell
python tools/put_secret.py nic-hash-key --random --project geocrack-519318 --account $ME --sa $SA
```

**1.5 Put it online** (5 to 10 minutes; anyone with the address can open it)

```powershell
gcloud.cmd run deploy geocrack --source . --project=geocrack-519318 --region=asia-south1 --account=$ME --quiet --service-account=$SA --allow-unauthenticated --execution-environment=gen2 --min-instances=0 --max-instances=1 --cpu=1 --memory=1Gi --no-cpu-throttling --timeout=300 --add-volume="name=geodata,type=cloud-storage,bucket=geocrack-519318-data" --add-volume-mount="volume=geodata,mount-path=/workspace/data" --set-secrets="ROAR_API_KEY=roar-key:latest,API_SECRET=api-secret:latest,OFFICER_PIN=officer-pin:latest,NIC_HASH_KEY=nic-hash-key:latest" --set-env-vars="GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_PROJECT=geocrack-519318,GOOGLE_CLOUD_LOCATION=global,ROAR_BASE_URL=https://api.roar-ai.com/v1,AI_DAY_LIMIT_USD=5,BIMSANNA_LIMIT_ANON=30,VISION_WEB_CHECK=1,GEOCRACK_PUBLIC_URL=https://geocrack-877548960664.asia-south1.run.app,TZ=Asia/Colombo"
```

It ends with **Service URL**. Open that address with `/api/health` behind it. You want to see
`"persistent_storage":true`, `"gemini":"Vertex AI"` and `"roar_ai":{"on":true`.

**1.6 The phone test** (below). Officer sign-in: `gn-demo-1` and the PIN from 1.4.

- **Undo Part 1:** `gcloud.cmd run services delete geocrack --project=geocrack-519318 --region=asia-south1 --account=$ME`

### If it goes wrong

| You see | Do |
|---|---|
| `PERMISSION_DENIED` or "does not have permission" just after 1.1 or 1.2 | Wait 3 minutes and run the same line again |
| `already exists` | Fine. Go to the next line |
| "Build failed" | Open the log link it prints, copy the last 20 lines, ask Claude |
| "Container failed to start" | Cloud Run → geocrack → Logs, copy the red lines, ask Claude |

---

## The phone test (10 min, two phones and a laptop)

Do this on the test copy, and again on the `new` address in Part 2.

1. **Phone A:** open the address. The home page is light and readable. Change to Sinhala, Tamil, English.
2. **Phone A:** send an emergency report with a photo, without signing in. It says the GN officer has been alerted.
3. **Laptop:** sign in as officer. The report is there with its photo.
4. **Phone A:** start **Drive Mode**, allow camera and location. Point it at a photo of a blocked road on another screen.
   It reports by itself, usually in 3 to 6 seconds, now and then in about 10.
5. **Laptop:** the card shows what Gemini saw, and Roar AI's opinion about 20 seconds later. Press **Confirm**.
6. **Phone B:** Drive Mode at the same place. It warns with a voice. Try it in Sinhala. The very first time, Google needs up to
   30 seconds to make a voice, so the phone may use its own; after that the good voice is saved and plays at once.
7. **Phone A:** turn on flight mode, send a report with **Report Hazard** (not Emergency), turn flight mode off again. Within
   about 15 seconds the screen says the saved report was sent.
8. Run the restart line, then look for the report from step 2 again. It must still be there with its photo.

```powershell
gcloud.cmd run services update geocrack --project=geocrack-519318 --region=asia-south1 --account=$ME --update-env-vars="RESTART=1"
```

9. **Laptop:** sign in as the supervisor, open **Safety centres** and add one real place. Without a real centre the "leave now"
   SMS preview stays blocked, and that is on purpose.
10. **Laptop:** open **Posters**, print one (or show it on the screen). **Phone B:** scan it with the camera. The report form opens,
    and the count under "Posters" goes up by one (press Refresh after a few seconds).
11. **Laptop:** open **SMS preview**, choose "Safety centres", press Save, open the link on a phone. Then press End: the link says it has ended.

(Skip step 8 in Part 2. Delete or dismiss your test reports there, because they are saved with the real ones.)

---

## Part 2. The live app (you + teammate, 2 January before 11:00)

### 2.1 Access: choose A or B

**A. Your teammate is next to you (easiest).** They sign in themselves in the browser that opens, on your laptop:

```powershell
$LIVE = "TEAMMATE_GOOGLE_EMAIL"
```

```powershell
gcloud.cmd auth login $LIVE
```

**B. Your teammate is far away.** They never send you a password or a code. Instead they open the Google Cloud console →
project `involuted-forge-503307-s2` → **IAM** → **Grant access** → your Google address, with these roles:
**Cloud Run Source Developer**, **Service Usage Consumer**, **Service Account User**, **Secret Manager Admin**,
**Storage Object User**, **Logs Viewer**. Then you use your own address:

```powershell
$LIVE = "YOUR_GOOGLE_EMAIL"
```

### 2.2 Look, and write down the way back

```powershell
$ME = "YOUR_GOOGLE_EMAIL"
```

```powershell
$OLD = gcloud.cmd run services describe geocrack --project=involuted-forge-503307-s2 --region=asia-south1 --account=$LIVE --format="value(status.traffic[0].revisionName)"; "Old version: $OLD"
```

```powershell
$SA = gcloud.cmd run services describe geocrack --project=involuted-forge-503307-s2 --region=asia-south1 --account=$LIVE --format="value(spec.template.spec.serviceAccountName)"; if (-not $SA) { $SA = "816890332615-compute@developer.gserviceaccount.com" }; "App identity: $SA"
```

```powershell
$BUCKET = gcloud.cmd run services describe geocrack --project=involuted-forge-503307-s2 --region=asia-south1 --account=$LIVE --format="value(spec.template.spec.volumes[0].csi.volumeAttributes.bucketName)"; "Reports are in: $BUCKET"
```

**Write the old version's name on paper.** All three lines must show a name. If one is empty, stop and ask Claude.

### 2.3 A safety copy of the saved reports

It holds people's details, so it stays on your laptop (`backups/` never goes to Git).

```powershell
New-Item -ItemType Directory -Force backups\live-before-2.0 | Out-Null; gcloud.cmd storage rsync --recursive "gs://$BUCKET" backups\live-before-2.0 --project=involuted-forge-503307-s2 --account=$LIVE
```

### 2.4 The officer PIN

The PIN `gn-demo-1` used in our old guide and test files is on GitHub, so anyone can read it. Your teammate knows whether the
live app still uses it. If it does, change it. Your teammate opens Secret Manager in the console and looks which secret exists:

- `officer-pin`: run the line below and type a new PIN.
- `officer-accounts`: open it → **New version** → paste the same text with new PINs → **Add new version**.

```powershell
python tools/put_secret.py officer-pin --ask --project involuted-forge-503307-s2 --account $LIVE --sa $SA
```

### 2.5 Let the live app use Gemini and Roar AI

The first line gives the live app permission to use **your** project, so you pay for its Gemini use:

```powershell
gcloud.cmd projects add-iam-policy-binding geocrack-519318 --member="serviceAccount:$SA" --role="roles/aiplatform.user" --condition=None --account=$ME --format="value(etag)"
```

```powershell
python tools/put_secret.py roar-key --env ROAR_API_KEY --project involuted-forge-503307-s2 --account $LIVE --sa $SA
```

The secret key for NIC fingerprints (once, never change it; without it new sign-ups are off):

```powershell
python tools/put_secret.py nic-hash-key --random --project involuted-forge-503307-s2 --account $LIVE --sa $SA
```

### 2.6 Upload the new version next to the old one

`--no-traffic` means visitors still get the old version. Everything not named here (storage, PINs, keys) stays as it is.

```powershell
gcloud.cmd run deploy geocrack --source . --project=involuted-forge-503307-s2 --region=asia-south1 --account=$LIVE --quiet --no-traffic --tag=new --memory=1Gi --update-secrets="ROAR_API_KEY=roar-key:latest,NIC_HASH_KEY=nic-hash-key:latest" --update-env-vars="GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_PROJECT=geocrack-519318,GOOGLE_CLOUD_LOCATION=global,ROAR_BASE_URL=https://api.roar-ai.com/v1,AI_DAY_LIMIT_USD=5,BIMSANNA_LIMIT_ANON=30"
```

It prints an address that starts with `https://new---geocrack-`. Check `/api/health` there, then do the phone test there.

### 2.7 Switch (the only step visitors notice)

```powershell
gcloud.cmd run services update-traffic geocrack --project=involuted-forge-503307-s2 --region=asia-south1 --account=$LIVE --to-tags="new=100"
```

Open the normal address on a phone. If it still looks old, close the page and open it again.

### 2.8 Undo (about 1 minute, nothing is lost)

```powershell
gcloud.cmd run services update-traffic geocrack --project=involuted-forge-503307-s2 --region=asia-south1 --account=$LIVE --to-revisions="$OLD=100"
```

Reports sent in the meantime stay; the old version can read them.

### 2.9 Tidy up

- A: `gcloud.cmd auth revoke $LIVE` signs your teammate out of your laptop.
- B: after the finale your teammate removes your roles in IAM.

---

## Finale day, 3 January

- Open the live address on the laptop and both phones **10 minutes before** you present, and leave them open. The server sleeps
  when nobody uses it, and the first photo after it wakes takes about 13 seconds instead of 3.
- Play your demo once before the judges come (same hazard, same language), so its voice is already saved.
- Keep the test copy open in another tab as the spare.
- `/api/health` says "Vertex AI" and Roar AI "on".
- After the competition: remove the live app's permission on `geocrack-519318`, and change the PINs and keys.

## Still untested, so do not promise it

SMS login codes, push alerts to a locked phone, the MCP service, and the Sinhala and Tamil wording until a fluent speaker has
read and heard it. The AI test has 33 photos, and only 5 are our own, so always say the number of photos with any result.
The driver warning, the posters and the SMS preview were tried on a laptop with a fake GPS, not yet on a phone in a car.

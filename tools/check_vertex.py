"""Is Gemini on Vertex AI ready for GeoCrack? Run this after the two setup steps in docs/GOOGLE_SETUP.md.

    python tools/check_vertex.py

It asks each Gemini model we use one small question, through the app's own code, and costs less than 5 cents. It changes
nothing in the app: .env and the live site stay as they are. The spoken warnings it makes are kept in data/voices.
"""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
PROJECT = os.getenv("VERTEX_PROJECT", "geocrack-519318")
os.environ.update(GOOGLE_GENAI_USE_VERTEXAI="true", GOOGLE_CLOUD_PROJECT=PROJECT, GOOGLE_CLOUD_LOCATION="global")

HELP = [("default credentials were not found", "Do the sign-in step first (gcloud auth application-default login)."),
        ("reauthentication", "The sign-in has expired. Do the sign-in step again."),
        ("has not been used in project", "Vertex AI is not switched on yet, or was switched on less than 5 minutes ago."),
        ("service_disabled", "Vertex AI is not switched on yet, or was switched on less than 5 minutes ago."),
        ("billing", "Billing is not active on the project."),
        ("permission", f"This Google account may not use {PROJECT}. Sign in again with the account that owns it."),
        ("404", "This model name is not offered on Vertex AI."), ("429", "Too busy right now. Try again in a minute.")]


def why(e: Exception) -> str:
    s = f"{type(e).__name__}: {e}"
    return next((h for k, h in HELP if k in s.lower()), "") + f"  [{s[:160]}]"


def main() -> int:
    try:
        from core import ai, drive, voice
    except Exception as e:
        print("NOT READY.", why(e))
        return 1
    photo = lambda n: (ROOT / "eval" / "photos" / n).read_bytes()
    see = lambda r: f"{r['hazard_type']}, {round(float(r.get('confidence') or 0) * 100)}% sure"

    def quick(n):
        r = drive.quick_look(photo(n))
        return f"{see(r)} ({r['model']})"
    jobs = [("Quick look, road that dropped", lambda: quick("sign_05.jpg")),
            ("Quick look, ordinary path", lambda: quick("ok_04.jpg")),
            ("Stronger check, road that dropped", lambda: f"{see(ai.check_road_hazard(photo('sign_05.jpg')))} ({ai._active_model})"),
            *[(f"Spoken warning, {name}", lambda c=c: str(voice.get(c, "rocks_or_rockfall", "one_lane_blocked")))
              for c, name in (("si", "Sinhala"), ("ta", "Tamil"), ("en", "English"))]]

    def run(job):
        t = time.time()
        try:
            return job[0], True, job[1](), time.time() - t
        except Exception as e:
            return job[0], False, why(e), time.time() - t
    print(f"Project {PROJECT}, {ai.backend_name()}")
    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(run, jobs))
    for name, ok, text, s in results:
        print(f"{'OK    ' if ok else 'FAILED'} {name}: {text}  {s:.1f} s")
    good = all(r[1] for r in results)
    print("READY. Gemini on Vertex AI works for GeoCrack." if good else "NOT READY. Fix the first FAILED line, then run this again.")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())

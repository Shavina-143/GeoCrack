"""Save one secret in Google Secret Manager. It is never shown on the screen and never written to a file.

    python tools/put_secret.py roar-key    --env ROAR_API_KEY --project P --account YOU --sa SERVICE_ACCOUNT
    python tools/put_secret.py api-secret  --random           --project P --account YOU --sa SERVICE_ACCOUNT
    python tools/put_secret.py officer-pin --ask              --project P --account YOU --sa SERVICE_ACCOUNT

--env NAME   take the value from the .env file      --random   make a new long random value
--ask        you type it, hidden                    --sa       the service account that may read it
If the secret exists already, a new version is added. The app reads the newest one when it starts.
"""
import argparse
import getpass
import secrets
import shutil
import subprocess
import sys
from pathlib import Path


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("name")
    how = p.add_mutually_exclusive_group(required=True)
    how.add_argument("--env"), how.add_argument("--random", action="store_true"), how.add_argument("--ask", action="store_true")
    for a in ("--project", "--account", "--sa"):
        p.add_argument(a, required=True)
    a = p.parse_args()
    gcloud = shutil.which("gcloud.cmd") or shutil.which("gcloud")
    if not gcloud:
        sys.exit("gcloud was not found. Open a new PowerShell window and try again.")
    if "@" not in a.account or "@" not in a.sa:
        sys.exit("--account and --sa must not be empty. Run the lines that set $ME, $LIVE and $SA again in this window.")

    if a.env:
        from dotenv import dotenv_values
        value = (dotenv_values(Path(__file__).resolve().parent.parent / ".env").get(a.env) or "").strip()
        if not value:
            sys.exit(f"{a.env} is not in the .env file.")
    elif a.random:
        value = secrets.token_hex(32)
    else:
        value = getpass.getpass(f"Type the new value for {a.name} (nothing appears while you type): ").strip()
        if len(value) < 4 or value != getpass.getpass("Type it again: ").strip():
            sys.exit("Shorter than 4, or the two did not match. Nothing was saved.")

    def run(*args, data=None):
        return subprocess.run([gcloud, *args, f"--project={a.project}", f"--account={a.account}", "--quiet"],
                              input=data, capture_output=True)
    found = run("secrets", "describe", a.name, "--format=value(name)")
    if found.returncode and b"NOT_FOUND" not in found.stderr:
        sys.exit("Nothing was saved. Google says: " + found.stderr.decode(errors="replace").strip()[:400])
    step = ("secrets", "create", a.name) if found.returncode else ("secrets", "versions", "add", a.name)
    for args, data in ((( *step, "--data-file=-"), value.encode()),
                       (("secrets", "add-iam-policy-binding", a.name, f"--member=serviceAccount:{a.sa}",
                         "--role=roles/secretmanager.secretAccessor"), None)):
        r = run(*args, data=data)
        if r.returncode:
            sys.exit(f"Stopped at '{' '.join(args[:3])}'. Google says: " + r.stderr.decode(errors="replace").strip()[:400])
    print(f"OK. {a.name} is saved in {a.project} and the app may read it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

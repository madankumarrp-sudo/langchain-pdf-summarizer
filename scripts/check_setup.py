"""Validate the local development environment without exposing secrets.

Checks:
- Required values in .env
- Gemini API key validity
- Availability of the configured Gemini model
- Optional minimal Gemini generation call
- Git and GitHub CLI installation
- GitHub authentication and Git identity

Usage:
    python scripts/check_setup.py
    python scripts/check_setup.py --generate
    python scripts/check_setup.py --skip-github
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
TIMEOUT_SECONDS = 30


def load_env(path: Path) -> dict[str, str]:
    """Read simple KEY=VALUE lines, including quoted values and export prefixes."""
    values: dict[str, str] = {}
    if not path.exists():
        return values

    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[key] = value

    return values


def request_json(url: str, payload: dict | None = None, attempts: int = 3) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST" if payload is not None else "GET",
    )
    retryable_codes = {429, 500, 502, 503, 504}

    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            if exc.code in retryable_codes and attempt < attempts - 1:
                exc.close()
                time.sleep(2**attempt)
                continue
            raise


def redact(text: str, secret: str) -> str:
    return text.replace(secret, "[redacted]") if secret else text


def status(ok: bool, label: str, detail: str = "") -> bool:
    marker = "OK" if ok else "FAIL"
    suffix = f" - {detail}" if detail else ""
    print(f"[{marker}] {label}{suffix}")
    return ok


def warn(label: str, detail: str = "") -> None:
    suffix = f" - {detail}" if detail else ""
    print(f"[WARN] {label}{suffix}")


def check_command(command: str, args: list[str]) -> tuple[bool, str]:
    executable = shutil.which(command)
    if not executable:
        return False, f"{command} not found on PATH"

    try:
        result = subprocess.run(
            [executable, *args],
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)

    output = (result.stdout or result.stderr).strip()
    return result.returncode == 0, output


def check_gemini(api_key: str, model: str, generate: bool) -> bool:
    encoded_key = urllib.parse.quote(api_key, safe="")
    models_url = f"{GEMINI_API_BASE}/models?key={encoded_key}"

    try:
        response = request_json(models_url)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"[FAIL] Gemini API key - HTTP {exc.code}")
        print(redact(body, api_key))
        return False
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"[FAIL] Gemini API key - {exc}")
        return False

    models = {
        item.get("name", "").removeprefix("models/")
        for item in response.get("models", [])
        if item.get("name")
    }
    if not status(True, "Gemini API key is valid"):
        return False
    if not status(model in models, f"Configured model is available: {model}"):
        available = ", ".join(sorted(name for name in models if "gemini" in name))
        print(f"       Available Gemini models: {available}")
        return False

    if not generate:
        return True

    generation_url = (
        f"{GEMINI_API_BASE}/models/{urllib.parse.quote(model, safe='')}:generateContent"
        f"?key={encoded_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": "Reply with exactly the word OK."}]}],
        "generationConfig": {"maxOutputTokens": 16, "temperature": 0},
    }

    try:
        response = request_json(generation_url, payload)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        if exc.code in {429, 500, 502, 503, 504}:
            warn(
                "Gemini generation test skipped",
                f"HTTP {exc.code}; the key and model are valid but the model is "
                "temporarily unavailable",
            )
            return True
        print(f"[FAIL] Gemini generation test - HTTP {exc.code}")
        print(redact(body, api_key))
        return False
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"[FAIL] Gemini generation test - {exc}")
        return False

    candidates = response.get("candidates", [])
    parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
    text = "".join(part.get("text", "") for part in parts).strip()
    return status(bool(text), "Gemini generation test returned text", text[:80])


def check_github() -> bool:
    ok = True

    git_ok, git_output = check_command("git", ["--version"])
    ok = status(git_ok, "Git is installed", git_output) and ok

    gh_ok, gh_output = check_command("gh", ["--version"])
    gh_ok = status(gh_ok, "GitHub CLI is installed", gh_output.splitlines()[0] if gh_output else "")
    ok = ok and gh_ok

    if gh_ok:
        auth_ok, auth_output = check_command("gh", ["auth", "status"])
        ok = status(auth_ok, "GitHub CLI is authenticated", auth_output) and ok

    if git_ok:
        name_ok, name_output = check_command("git", ["config", "--get", "user.name"])
        email_ok, email_output = check_command("git", ["config", "--get", "user.email"])
        if name_ok and email_ok:
            status(True, "Git identity is configured", f"{name_output} <{email_output}>")
        else:
            warn("Git identity is not configured", "set user.name and user.email before committing")
            ok = False

    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--generate",
        action="store_true",
        help="send a minimal Gemini request to validate generation",
    )
    parser.add_argument(
        "--skip-github",
        action="store_true",
        help="skip Git and GitHub checks",
    )
    args = parser.parse_args()

    print(f"Project root: {ROOT}")
    print()

    if not ENV_FILE.exists():
        print("[FAIL] .env file is missing - copy .env.example to .env")
        return 1

    env_values = load_env(ENV_FILE)
    api_key = env_values.get("GEMINI_API_KEY", "").strip()
    model = env_values.get("GEMINI_MODEL", "").strip()

    ok = True
    ok = status(bool(api_key), "GEMINI_API_KEY is present") and ok
    ok = status(bool(model), "GEMINI_MODEL is present", model) and ok

    if not api_key or not model:
        return 1

    if api_key == "your_gemini_api_key_here":
        print("[FAIL] GEMINI_API_KEY is still the placeholder value")
        return 1

    ok = check_gemini(api_key, model, args.generate) and ok

    if not args.skip_github:
        print()
        ok = check_github() and ok

    print()
    if ok:
        print("Setup checks passed.")
        return 0

    print("Setup checks failed. Fix the items marked FAIL above.")
    return 1


if __name__ == "__main__":
    sys.exit(main())

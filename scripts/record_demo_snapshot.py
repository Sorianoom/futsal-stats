"""Record the API responses the static demo serves (frontend/src/lib/api/demo-snapshot.json).

Run it against a LOCAL stack loaded with `backend/scripts/demo_data.py`. For each demo persona
(the head coach and a player who plays the fantasy league) it opens every screen and tab in a
headless browser, keeps every API response it sees, and then asks the API directly for the detail
views that only open on a tap (match stats, round breakdowns, rivals' teams).

    uv run --with playwright python scripts/record_demo_snapshot.py \
        --web http://localhost:3000 --api http://localhost:8000 --chrome /usr/bin/google-chrome
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from playwright.sync_api import Page, Response, sync_playwright

OUT = Path(__file__).resolve().parents[1] / "frontend/src/lib/api/demo-snapshot.json"
PASSWORD = "Demo-Futsal-2026!"
PERSONAS = {
    "coach": (
        "mister@example.com",
        ["", "plantilla", "partido", "estadisticas", "convocatoria", "puntos", "entrenos", "fantasy"],
    ),
    "player": ("ivan.robles@example.com", ["fantasy", "estadisticas"]),
}


class Recorder:
    def __init__(self, api: str) -> None:
        self.api = api
        self.responses: dict[str, Any] = {}
        self.token = ""

    def keep(self, response: Response) -> None:
        url = urlparse(response.url)
        if url.netloc != urlparse(self.api).netloc or response.request.method == "OPTIONS":
            return
        try:
            payload = response.json()
        except Exception:  # noqa: BLE001 - binary or empty bodies are not needed
            return
        if payload.get("success"):
            path = url.path + (f"?{url.query}" if url.query else "")
            self.responses[f"{response.request.method} {path}"] = payload["data"]

    def fetch(self, path: str) -> Any:
        """GET straight from the API (detail views) and keep it as the browser would."""
        request = urllib.request.Request(self.api + path, headers={"Authorization": f"Bearer {self.token}"})
        try:
            with urllib.request.urlopen(request) as response:
                data = json.load(response)["data"]
        except urllib.error.HTTPError:
            return None
        self.responses[f"GET {path}"] = data
        return data

    def login(self, email: str) -> None:
        body = json.dumps({"email": email, "password": PASSWORD}).encode()
        request = urllib.request.Request(
            f"{self.api}/auth/login", data=body, headers={"content-type": "application/json"}
        )
        with urllib.request.urlopen(request) as response:
            self.token = json.load(response)["data"]["access_token"]


def settle(page: Page) -> None:
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(800)
    while page.locator("[data-slot=dialog-overlay]").count():  # welcome dialogs, pack opening…
        page.keyboard.press("Escape")
        page.wait_for_timeout(400)


def browse(page: Page, web: str, email: str, screens: list[str]) -> None:
    page.goto(f"{web}/login/")
    page.fill("input[type=email]", email)
    page.fill("input[type=password]", PASSWORD)
    page.keyboard.press("Enter")
    page.wait_for_timeout(2500)
    page.reload()  # records the session refresh the demo starts with
    settle(page)
    for screen in screens:
        page.goto(f"{web}/{screen}/" if screen else f"{web}/")
        settle(page)
        for tab in page.locator("[role=tab]").all():
            tab.click()
            settle(page)


def details(rec: Recorder) -> None:
    for match in rec.responses.get("GET /matches") or rec.fetch("/matches") or []:
        for suffix in ("", "/events", "/lineup-events", "/stats", "/stints"):
            rec.fetch(f"/matches/{match['id']}{suffix}")
    standings = rec.responses.get("GET /fantasy/standings") or rec.fetch("/fantasy/standings")
    if not standings or "rounds" not in standings:
        return
    rows = standings.get("rows") or standings.get("standings") or []
    participants = [r.get("participant_id") or r.get("id") for r in rows]
    for pid in filter(None, participants):
        rec.fetch(f"/fantasy/participants/{pid}")
    for round_ in standings["rounds"]:
        rec.fetch(f"/fantasy/rounds/{round_['match_id']}/me")
        for pid in filter(None, participants):
            rec.fetch(f"/fantasy/rounds/{round_['match_id']}/participants/{pid}")


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--web", default="http://localhost:3000")
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--chrome", help="Path to a Chrome binary (default: Playwright's Chromium)")
    args = parser.parse_args()
    for url in (args.web, args.api):
        if urlparse(url).hostname not in {"localhost", "127.0.0.1"}:
            print("Record only from a local stack with demo data", file=sys.stderr)
            return 1

    personas: dict[str, dict[str, Any]] = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.chrome) if args.chrome else p.chromium.launch()
        for name, (email, screens) in PERSONAS.items():
            rec = Recorder(args.api)
            page = browser.new_context(viewport={"width": 1180, "height": 820}).new_page()
            page.on("response", rec.keep)
            browse(page, args.web, email, screens)
            page.context.close()
            rec.login(email)
            details(rec)
            personas[name] = rec.responses
            print(f"{name}: {len(rec.responses)} responses")
        browser.close()

    snapshot = {"captured_on": date.today().isoformat(), "personas": personas}
    OUT.write_text(json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"→ {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Record the API responses the static demo serves (frontend/src/lib/api/demo-snapshot.json).

Run it against a LOCAL stack loaded with `backend/scripts/demo_data.py`: it opens every screen as
the head coach in a headless browser and keeps every API response it sees.

    uv run --with playwright python scripts/record_demo_snapshot.py \
        --web http://localhost:3000 --api http://localhost:8000 \
        --email coach@example.com --password '<password>' --chrome /usr/bin/google-chrome
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from playwright.sync_api import Response, sync_playwright

OUT = Path(__file__).resolve().parents[1] / "frontend/src/lib/api/demo-snapshot.json"
SCREENS = ["", "plantilla", "partido", "estadisticas", "fantasy", "convocatoria", "puntos", "entrenos"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--web", default="http://localhost:3000")
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--chrome", help="Path to a Chrome binary (default: Playwright's Chromium)")
    args = parser.parse_args()
    for url in (args.web, args.api):
        if urlparse(url).hostname not in {"localhost", "127.0.0.1"}:
            print("Record only from a local stack with demo data", file=sys.stderr)
            return 1

    api = urlparse(args.api)
    responses: dict[str, Any] = {}

    def keep(response: Response) -> None:
        url = urlparse(response.url)
        if url.netloc != api.netloc or response.request.method == "OPTIONS":
            return
        try:
            payload = response.json()
        except Exception:  # noqa: BLE001 - binary or empty bodies are not needed
            return
        if payload.get("success"):
            path = url.path + (f"?{url.query}" if url.query else "")
            responses[f"{response.request.method} {path}"] = payload["data"]

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.chrome) if args.chrome else p.chromium.launch()
        page = browser.new_context(viewport={"width": 1180, "height": 820}).new_page()
        page.on("response", keep)
        page.goto(f"{args.web}/login/")
        page.fill("input[type=email]", args.email)
        page.fill("input[type=password]", args.password)
        page.keyboard.press("Enter")
        page.wait_for_timeout(2500)
        page.reload()  # records the session refresh the demo starts with
        page.wait_for_load_state("networkidle")
        for screen in SCREENS:
            page.goto(f"{args.web}/{screen}/" if screen else f"{args.web}/")
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(1000)
        matches = next((v for k, v in responses.items() if k == "GET /matches"), [])
        for match in matches:
            page.goto(f"{args.web}/partido/?id={match['id']}")
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(1000)
        browser.close()

    OUT.write_text(json.dumps({"captured_on": date.today().isoformat(), "responses": responses},
                              ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(responses)} responses → {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Fill a LOCAL database with a fictional team so the app can be tried and screenshotted.

Everything here is invented: players, rivals and results. It talks to a running API over HTTP, the
same way the frontend does, so it exercises the real validation and the real point rules.

    uv run python scripts/demo_data.py --api http://localhost:8000 \
        --email mister@example.com --password '<head coach password>'

Create the head coach first with `uv run python -m app.cli create-user ... --role head_coach`.
Never point it at production: it refuses any API that is not on localhost.
"""

from __future__ import annotations

import argparse
import random
import sys
import uuid
from datetime import date, timedelta
from typing import Any
from urllib.parse import urlparse

import httpx

PLAYERS = [
    # (name, alias, dorsal, position)
    ("Álvaro Prieto", None, 1, "goalkeeper"),
    ("Sergio Lozano", "Lozi", 13, "goalkeeper"),
    ("Iván Robles", None, 4, "field"),
    ("Daniel Ortega", "Dani", 5, "field"),
    ("Pablo Navas", None, 6, "field"),
    ("Javier Molina", "Javi", 7, "field"),
    ("Rubén Castillo", None, 8, "field"),
    ("Hugo Serrano", None, 9, "field"),
    ("Marcos Vidal", None, 10, "field"),
    ("Adrián Cano", None, 11, "field"),
    ("Óscar Méndez", None, 14, "field"),
    ("Raúl Fuentes", None, 17, "field"),
]

# (days before today, rival, our goals, their goals)
MATCHES = [
    (52, "Atlético Alhambra", 4, 2),
    (38, "Sierra Nevada F.S.", 2, 2),
    (24, "Real Darro", 5, 3),
    (10, "Vega Alta C.D.", 1, 3),
]
UPCOMING = [(4, "Genil Futsal"), (18, "Albaicín F.S.")]

PART = 20 * 60


class Api:
    def __init__(self, base: str, email: str, password: str) -> None:
        self.client = httpx.Client(base_url=base, timeout=20)
        token = self.call("POST", "/auth/login", {"email": email, "password": password})[
            "access_token"
        ]
        self.client.headers["Authorization"] = f"Bearer {token}"

    def call(self, method: str, path: str, body: object | None = None) -> dict[str, Any]:
        response = self.client.request(method, path, json=body)
        payload = response.json()
        if not payload.get("success"):
            raise SystemExit(f"{method} {path} → {response.status_code}: {payload.get('error')}")
        data: dict[str, Any] = payload["data"]
        return data


def play_match(
    api: Api, match_id: str, squad: list[dict[str, Any]], ours: int, theirs: int, rng: random.Random
) -> None:
    keepers = [p["id"] for p in squad if p["position"] == "goalkeeper"]
    field = [p["id"] for p in squad if p["position"] == "field"]
    seq = iter(range(1, 10_000))
    events: list[dict[str, Any]] = []
    lineup: list[dict[str, Any]] = []

    def event(kind: str, part: int, t: int, player: str | None) -> None:
        events.append(
            {
                "id": str(uuid.uuid4()),
                "seq": next(seq),
                "kind": kind,
                "part": part,
                "t": t,
                "player_id": player,
            }
        )

    goal_times = sorted(rng.sample(range(60, 2 * PART - 60), ours + theirs))
    our_goals = set(rng.sample(goal_times, ours))
    for part in (1, 2):
        keeper = keepers[part - 1]
        on_court = [keeper, *rng.sample(field, 4)]
        lineup.append(
            {
                "id": str(uuid.uuid4()),
                "seq": next(seq),
                "payload": {"type": "part_started", "part": part, "starters": list(on_court)},
            }
        )
        offset = 0 if part == 1 else PART
        windows = [*range(0, PART, 150), PART]  # rolling subs every 2:30
        for start, end in zip(windows, windows[1:], strict=False):
            # Everything in this window happens with the players on court right now.
            for _ in range(2):
                kind = rng.choice(["shot", "shot", "steal", "turnover", "key_action", "foul"])
                event(kind, part, rng.randint(start + 1, end - 1), rng.choice(on_court[1:]))
            event("save", part, rng.randint(start + 1, end - 1), keeper)
            for gt in [g - offset for g in goal_times if start <= g - offset < end]:
                if gt + offset in our_goals:
                    scorer, assist = rng.sample(on_court[1:], 2)
                    event("goal", part, gt, scorer)
                    event("assist", part, gt, assist)
                else:
                    event("rival_goal", part, gt, None)
            if end < PART:
                out = rng.choice(on_court[1:])
                incoming = rng.choice([p for p in field if p not in on_court])
                on_court[on_court.index(out)] = incoming
                lineup.append(
                    {
                        "id": str(uuid.uuid4()),
                        "seq": next(seq),
                        "payload": {
                            "type": "substituted",
                            "t": end,
                            "player_out": out,
                            "player_in": incoming,
                        },
                    }
                )
        lineup.append(
            {
                "id": str(uuid.uuid4()),
                "seq": next(seq),
                "payload": {"type": "part_ended", "t": PART},
            }
        )
    events.sort(key=lambda e: (e["part"], e["t"]))
    api.call("POST", f"/matches/{match_id}/sync", {"events": events, "lineup_events": lineup})
    api.call("POST", f"/matches/{match_id}/finalize")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    if urlparse(args.api).hostname not in {"localhost", "127.0.0.1"}:
        print("Demo data only goes into a local API (localhost)", file=sys.stderr)
        return 1
    rng = random.Random(args.seed)
    api = Api(args.api, args.email, args.password)
    today = date.today()

    squad = [
        api.call("POST", "/players", {"name": n, "alias": a, "dorsal": d, "position": pos})
        for n, a, d, pos in PLAYERS
    ]
    print(f"{len(squad)} players")

    for days in range(56, 0, -7):  # two trainings a week for eight weeks
        for offset in (5, 3):
            held = today - timedelta(days=days - offset + 7)
            if held >= today:
                continue
            session = api.call(
                "POST", "/sessions", {"kind": "training", "held_on": held.isoformat()}
            )
            records = []
            for p in squad:
                status = rng.choices(
                    ["attended", "late", "justified", "unjustified"], [85, 6, 7, 2]
                )[0]
                records.append(
                    {
                        "player_id": p["id"],
                        "status": status,
                        "notified": status == "justified",
                        "minutes_late": rng.randint(6, 14) if status == "late" else 0,
                    }
                )
            api.call("PUT", f"/sessions/{session['id']}/attendance", {"records": records})
    print("trainings and attendance")

    # A few infractions this week so the points screen has something to show.
    field_players = [p for p in squad if p["position"] == "field"]
    for code, player in zip(
        ["L-a", "L-c", "G-d", "L-a"], rng.sample(field_players, 4), strict=True
    ):
        api.call(
            "POST",
            "/movements/infractions",
            {"player_id": player["id"], "infraction_code": code, "occurred_on": today.isoformat()},
        )
    print("infractions")

    for days, rival, ours, theirs in MATCHES:
        match = api.call(
            "POST",
            "/matches",
            {"held_on": (today - timedelta(days=days)).isoformat(), "opponent": rival},
        )
        play_match(api, match["id"], squad, ours, theirs, rng)
        mvp = rng.choice([p["id"] for p in squad if p["position"] == "field"])
        api.call("PUT", f"/matches/{match['id']}/mvp", {"player_id": mvp})
    for days, rival in UPCOMING:
        api.call(
            "POST",
            "/matches",
            {"held_on": (today + timedelta(days=days)).isoformat(), "opponent": rival},
        )
    print(f"{len(MATCHES)} played matches, {len(UPCOMING)} upcoming")

    # One match today with the first half in play, to try the live panel.
    live = api.call(
        "POST", "/matches", {"held_on": today.isoformat(), "opponent": "Genil Futsal B"}
    )
    keeper = next(p["id"] for p in squad if p["position"] == "goalkeeper")
    outfield = [p["id"] for p in field_players]
    on_court = [keeper, *outfield[:4]]
    seq = iter(range(1, 100))

    def ev(kind: str, t: int, player: str | None) -> dict[str, Any]:
        return {
            "id": str(uuid.uuid4()),
            "seq": next(seq),
            "kind": kind,
            "part": 1,
            "t": t,
            "player_id": player,
        }

    lineup = [
        {
            "id": str(uuid.uuid4()),
            "seq": next(seq),
            "payload": {"type": "part_started", "part": 1, "starters": on_court},
        }
    ]
    events = [
        ev("shot", 40, on_court[1]),
        ev("steal", 95, on_court[2]),
        ev("goal", 130, on_court[3]),
        ev("assist", 130, on_court[1]),
        ev("save", 200, keeper),
        ev("foul", 260, on_court[4]),
    ]
    lineup.append(
        {
            "id": str(uuid.uuid4()),
            "seq": next(seq),
            "payload": {
                "type": "substituted",
                "t": 300,
                "player_out": on_court[4],
                "player_in": outfield[5],
            },
        }
    )
    events += [
        ev("shot", 340, outfield[5]),
        ev("goal", 410, outfield[5]),
        ev("rival_goal", 480, None),
    ]
    api.call("POST", f"/matches/{live['id']}/sync", {"events": events, "lineup_events": lineup})
    print("1 match in play")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

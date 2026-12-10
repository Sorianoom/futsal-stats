"""Simulate eight weeks of a fictional team in a LOCAL database, for the demo and screenshots.

Everything is invented: players, rivals, results and fantasy managers. The script drives the real
API in-process (no server needed) and moves the app's clock forward day by day, so the fantasy
league goes through real market days, bids, lineups and settled rounds, exactly as it would live.

    export DATABASE_URL=postgresql+asyncpg://futsal:futsal@localhost:54329/futsal
    export JWT_SECRET=$(python -c "import secrets; print(secrets.token_urlsafe(48))")
    uv run alembic upgrade head && uv run python -m app.db.seed
    uv run python scripts/demo_data.py

It refuses to run against a database that is not on localhost. Every demo account uses the
password printed at the end.
"""

from __future__ import annotations

import asyncio
import random
import sys
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from urllib.parse import urlparse

from httpx import ASGITransport, AsyncClient

from app.api.deps import get_now, get_rng
from app.cli import run_create_user
from app.config import get_settings
from app.domain.roles import Role
from app.main import create_app

PASSWORD = "Demo-Futsal-2026!"
HEAD_COACH = "mister@example.com"
ASSISTANT = "segundo@example.com"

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
# Players with an account (they play the fantasy league) and the staff's fantasy accounts.
PLAYER_ACCOUNTS = [
    "Iván Robles",
    "Daniel Ortega",
    "Pablo Navas",
    "Javier Molina",
    "Hugo Serrano",
    "Marcos Vidal",
    "Adrián Cano",
    "Raúl Fuentes",
]
STAFF_FANTASY = ["Míster", "Segundo"]

SEASON_DAYS = 56
# (days before today, rival, our goals, their goals); one more today with the first half in play.
PLAYED = [
    (52, "Atlético Alhambra", 4, 2),
    (45, "Sierra Nevada F.S.", 2, 2),
    (38, "Real Darro", 5, 3),
    (31, "Vega Alta C.D.", 1, 3),
    (24, "Cartuja F.S.", 3, 1),
    (17, "Zaidín Sport", 6, 4),
    (10, "Los Ogíjares", 2, 0),
    (3, "Alpujarra C.F.", 3, 3),
]
LIVE_RIVAL = "Genil Futsal B"
UPCOMING = [(7, "Albaicín F.S."), (14, "Atarfe Indoor")]
TRAINING_WEEKDAYS = (1, 3)  # Tuesday and Thursday
INFRACTIONS = ["L-a", "L-c", "G-d", "L-b", "L-a"]
PART = 20 * 60
SQUAD_TARGET = (5, 6)  # managers stop short of the 7-player limit so the bank keeps players


@dataclass
class Clock:
    now: datetime


@dataclass
class Manager:
    name: str
    email: str
    token: str = ""


def slug(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return plain.lower().replace(" ", ".")


class Api:
    def __init__(self, http: AsyncClient) -> None:
        self.http = http

    async def login(self, email: str) -> str:
        data = await self.call("POST", "/auth/login", None, {"email": email, "password": PASSWORD})
        token: str = data["access_token"]
        return token

    async def call(self, method: str, path: str, token: str | None, body: Any = None) -> Any:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        response = await self.http.request(method, path, json=body, headers=headers)
        if response.status_code == 204:
            return None
        payload = response.json()
        if not payload.get("success"):
            raise SystemExit(f"{method} {path} → {response.status_code}: {payload.get('error')}")
        return payload["data"]

    async def maybe(self, method: str, path: str, token: str, body: Any = None) -> Any:
        """Like `call`, but a refused action (no money, squad full…) is just skipped."""
        headers = {"Authorization": f"Bearer {token}"}
        response = await self.http.request(method, path, json=body, headers=headers)
        return response.json().get("data") if response.status_code < 400 else None


def at(day: date, hour: int) -> datetime:
    """An hour of that day in UTC (Madrid is UTC+1 in winter)."""
    return datetime.combine(day, time(hour), tzinfo=UTC)


def match_events(
    squad: list[dict[str, Any]], ours: int, theirs: int, rng: random.Random, halves: int = 2
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """A plausible match: rolling subs every 2:30 and actions by whoever is on court."""
    keepers = [p["id"] for p in squad if p["position"] == "goalkeeper"]
    field_ids = [p["id"] for p in squad if p["position"] == "field"]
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

    part_length = PART if halves == 2 else PART // 2  # today's match is 10 minutes in
    goal_times = sorted(rng.sample(range(60, halves * part_length - 60), ours + theirs))
    our_goals = set(rng.sample(goal_times, ours))
    for part in range(1, halves + 1):
        keeper = keepers[(part - 1) % len(keepers)]
        on_court = [keeper, *rng.sample(field_ids, 4)]
        lineup.append(
            {
                "id": str(uuid.uuid4()),
                "seq": next(seq),
                "payload": {"type": "part_started", "part": part, "starters": list(on_court)},
            }
        )
        offset = (part - 1) * PART
        windows = [*range(0, part_length, 150), part_length]
        for start, end in zip(windows, windows[1:], strict=False):
            for _ in range(rng.randint(2, 4)):
                kind = rng.choice(
                    ["shot", "shot", "shot", "steal", "steal", "turnover", "key_action", "foul"]
                )
                event(kind, part, rng.randint(start + 1, end - 1), rng.choice(on_court[1:]))
            for _ in range(rng.randint(0, 2)):
                event("save", part, rng.randint(start + 1, end - 1), keeper)
            if rng.random() < 0.06:
                event("yellow", part, rng.randint(start + 1, end - 1), rng.choice(on_court[1:]))
            for gt in [g - offset for g in goal_times if start <= g - offset < end]:
                if gt + offset in our_goals:
                    scorer, assist = rng.sample(on_court[1:], 2)
                    event("goal", part, gt, scorer)
                    if rng.random() < 0.75:
                        event("assist", part, gt, assist)
                else:
                    event("rival_goal", part, gt, None)
            if end < part_length:
                out = rng.choice(on_court[1:])
                incoming = rng.choice([p for p in field_ids if p not in on_court])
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
        if halves == 2:
            lineup.append(
                {
                    "id": str(uuid.uuid4()),
                    "seq": next(seq),
                    "payload": {"type": "part_ended", "t": PART},
                }
            )
    events.sort(key=lambda e: (e["part"], e["t"]))
    return events, lineup


async def fantasy_day(api: Api, managers: list[Manager], rng: random.Random) -> None:
    """Each manager checks the market, bids for what their squad is missing and now and then puts
    a player up for sale, so the market always has bank and manager listings."""
    for m in managers:
        team = await api.call("GET", "/fantasy/me", m.token)
        squad = team.get("squad", [])
        if len(squad) >= SQUAD_TARGET[0] and rng.random() < 0.12:
            sold = rng.choice(squad)
            price = sold["value"] + rng.randint(1, 8) * 250
            await api.maybe(
                "POST", f"/fantasy/copies/{sold['copy_id']}/listing", m.token, {"min_price": price}
            )
        if len(squad) >= rng.choice(SQUAD_TARGET) or rng.random() < 0.4:
            continue
        owned = {c["player_id"] for c in squad}
        has_keeper = any(c["position"] == "goalkeeper" for c in squad)
        listings = [
            x
            for x in (await api.call("GET", "/fantasy/market", m.token))["listings"]
            if x["player_id"] not in owned
        ]
        wanted = (
            listings
            if has_keeper
            else [x for x in listings if x["position"] == "goalkeeper"] or listings
        )
        if not wanted:
            continue
        pick = rng.choice(wanted)
        amount = min(
            team["me"]["balance"], max(pick["min_bid"], pick["value"]) + rng.randint(0, 6) * 250
        )
        if amount >= pick["min_bid"]:
            await api.maybe(
                "PUT", f"/fantasy/market/{pick['listing_id']}/bid", m.token, {"amount": amount}
            )


async def set_lineups(api: Api, managers: list[Manager], rng: random.Random) -> None:
    for m in managers:
        squad = (await api.call("GET", "/fantasy/me", m.token)).get("squad", [])
        keepers = [c["copy_id"] for c in squad if c["position"] == "goalkeeper"]
        fields = [c["copy_id"] for c in squad if c["position"] == "field"]
        rng.shuffle(fields)
        chosen = fields[:4]
        if not chosen:
            continue
        await api.maybe(
            "PUT",
            "/fantasy/lineup",
            m.token,
            {
                "goalkeeper_copy_id": keepers[0] if keepers else None,
                "field_copy_ids": chosen + [None] * (4 - len(chosen)),
                "captain_copy_id": rng.choice(chosen),
            },
        )


async def create_accounts(api: Api, coach: str, squad: list[dict[str, Any]]) -> list[Manager]:
    by_name = {p["name"]: p for p in squad}
    managers: list[Manager] = []
    invitations = [
        (name, f"{slug(name)}@example.com", f"/players/{by_name[name]['id']}/invitation", None)
        for name in PLAYER_ACCOUNTS
    ] + [
        (
            name,
            f"fantasy.{slug(name)}@example.com",
            "/fantasy-accounts/invitation",
            {"display_name": name},
        )
        for name in STAFF_FANTASY
    ]
    for name, email, path, body in invitations:
        invite = await api.call("POST", path, coach, body)
        accept = {"token": invite["token"], "email": email, "password": PASSWORD}
        await api.call("POST", "/auth/invitations/accept", None, accept)
        managers.append(Manager(name, email))
    return managers


async def training(
    api: Api, coach: str, day: date, squad: list[dict[str, Any]], rng: random.Random
) -> None:
    session = await api.call(
        "POST", "/sessions", coach, {"kind": "training", "held_on": day.isoformat()}
    )
    records = []
    for p in squad:
        status = rng.choices(["attended", "late", "justified", "unjustified"], [85, 6, 7, 2])[0]
        records.append(
            {
                "player_id": p["id"],
                "status": status,
                "notified": status == "justified",
                "minutes_late": rng.randint(6, 14) if status == "late" else 0,
            }
        )
    await api.call("PUT", f"/sessions/{session['id']}/attendance", coach, {"records": records})


async def simulate(rng: random.Random, clock: Clock) -> None:
    app = create_app()
    app.dependency_overrides[get_now] = lambda: clock.now
    app.dependency_overrides[get_rng] = lambda: rng
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://demo") as http:
        api = Api(http)
        today = date.today()
        start = today - timedelta(days=SEASON_DAYS)
        clock.now = at(start, 8)
        coach = await api.login(HEAD_COACH)

        squad = [
            await api.call(
                "POST", "/players", coach, {"name": n, "alias": a, "dorsal": d, "position": p}
            )
            for n, a, d, p in PLAYERS
        ]
        managers = await create_accounts(api, coach, squad)

        played = {
            today - timedelta(days=days): (rival, ours, theirs)
            for days, rival, ours, theirs in PLAYED
        }
        match_ids = {}
        for day, (rival, _, _) in sorted(played.items()):
            created = await api.call(
                "POST", "/matches", coach, {"held_on": day.isoformat(), "opponent": rival}
            )
            match_ids[day] = created["id"]
        live = await api.call(
            "POST", "/matches", coach, {"held_on": today.isoformat(), "opponent": LIVE_RIVAL}
        )
        for days, rival in UPCOMING:
            held_on = (today + timedelta(days=days)).isoformat()
            await api.call("POST", "/matches", coach, {"held_on": held_on, "opponent": rival})

        await api.call("POST", "/fantasy/league", coach)
        print(f"{len(squad)} players, {len(managers)} fantasy managers, league from {start}")

        for offset in range(SEASON_DAYS + 1):
            day = start + timedelta(days=offset)
            clock.now = at(day, 8)
            for m in managers:  # access tokens are short-lived: log in again every morning
                m.token = await api.login(m.email)
            coach, assistant = await api.login(HEAD_COACH), await api.login(ASSISTANT)
            await fantasy_day(api, managers, rng)
            if day.weekday() in TRAINING_WEEKDAYS and day < today:
                await training(api, coach, day, squad, rng)
            if day in played or day == today:
                clock.now = at(day, 15)
                await set_lineups(api, managers, rng)
            if day in played:
                clock.now = at(day, 17)
                _, ours, theirs = played[day]
                events, lineup = match_events(squad, ours, theirs, rng)
                match = match_ids[day]
                await api.call(
                    "POST",
                    f"/matches/{match}/sync",
                    assistant,
                    {"events": events, "lineup_events": lineup},
                )
                await api.call("POST", f"/matches/{match}/finalize", coach)
                mvp = rng.choice([p["id"] for p in squad if p["position"] == "field"])
                await api.call("PUT", f"/matches/{match}/mvp", coach, {"player_id": mvp})

        # Today: a few infractions this week and the first half of today's match in play.
        field_players = [p for p in squad if p["position"] == "field"]
        for code, player in zip(
            INFRACTIONS, rng.sample(field_players, len(INFRACTIONS)), strict=True
        ):
            body = {
                "player_id": player["id"],
                "infraction_code": code,
                "occurred_on": today.isoformat(),
            }
            await api.call("POST", "/movements/infractions", coach, body)
        clock.now = at(today, 17)
        events, lineup = match_events(squad, 2, 1, rng, halves=1)
        await api.call(
            "POST",
            f"/matches/{live['id']}/sync",
            assistant,
            {"events": events, "lineup_events": lineup},
        )
        print(f"{len(PLAYED)} played matches, 1 in play, {len(UPCOMING)} upcoming")


async def create_users() -> None:
    url = get_settings().migrations_database_url
    for email, role in ((HEAD_COACH, Role.HEAD_COACH), (ASSISTANT, Role.ASSISTANT_COACH)):
        await run_create_user(url, email, role, PASSWORD)


def main() -> int:
    host = urlparse(get_settings().database_url.replace("+asyncpg", "")).hostname
    if host not in {"localhost", "127.0.0.1"}:
        print("Demo data only goes into a local database (localhost)", file=sys.stderr)
        return 1
    asyncio.run(create_users())
    asyncio.run(simulate(random.Random(7), Clock(datetime.now(UTC))))
    print(
        f"Log in as {HEAD_COACH}, {ASSISTANT} or ivan.robles@example.com: {PASSWORD}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

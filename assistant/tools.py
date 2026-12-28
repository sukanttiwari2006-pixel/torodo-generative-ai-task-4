"""Tools the ferry trip assistant can call.

Each public tool returns a plain dict that can be turned into JSON and shown
to the language model. Tools never raise for bad user input: they return
{"status": "error", "message": "..."} so the model can recover.

Data lives in ../data (synthetic, created for Torodo). Jalrekha River Ferries
is a fictional organisation.

NOTE FOR INTERNS: this file was written in a hurry by the previous intern.
The tests in tests/test_tools.py describe the correct behaviour. Some of them
fail. Read the failing tests, find the cause here, fix it and write each fix
in your bug log.
"""
import csv
import datetime as dt
import difflib
import hashlib
import json
import math
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _to_minutes(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _parse_hhmm(hhmm):
    s = str(hhmm).strip().lower().replace(".", ":")
    ap = ""
    for suffix in ("am", "a.m.", "pm", "p.m."):
        if s.endswith(suffix):
            ap = "pm" if "p" in suffix else "am"
            s = s[: -len(suffix)].strip()
            break
    parts = s.split(":")
    if len(parts) == 1 and ap:
        parts = [parts[0], "00"]
    if len(parts) != 2:
        return None
    try:
        h, m = int(parts[0]), int(parts[1])
    except ValueError:
        return None
    if ap == "pm" and 1 <= h < 12:
        h += 12
    elif ap == "am" and h == 12:
        h = 0
    if not (0 <= h <= 23 and 0 <= m <= 59):
        return None
    return h * 60 + m


def _to_hhmm(minutes):
    return f"{(minutes // 60) % 24:02d}:{minutes % 60:02d}"


_DEFAULTS = {"create_hold": {"two_wheelers": 0}}


def _freeze(tool_name, args):
    """Stable text form of a tool's arguments (defaults filled in) for token checks."""
    full = dict(_DEFAULTS.get(tool_name, {}), **{k: v for k, v in args.items() if k != "confirmation_token"})
    return json.dumps(full, sort_keys=True)


class Toolbox:
    """All tools plus the data they read. Create a fresh Toolbox per conversation."""

    def __init__(self, data_dir=DATA_DIR, today="2027-01-11"):
        self.data_dir = Path(data_dir)
        self.today = dt.date.fromisoformat(today)
        self.ghats = json.loads((self.data_dir / "ghats.json").read_text(encoding="utf-8"))
        routes = json.loads((self.data_dir / "routes.json").read_text(encoding="utf-8"))
        self.min_transfer = routes["min_transfer_minutes"]
        self.routes = {r["route"]: r for r in routes["routes"]}
        tt = json.loads((self.data_dir / "timetable.json").read_text(encoding="utf-8"))
        self.departures = tt["departures"]
        self.by_id = {d["departure_id"]: d for d in self.departures}
        self.fares = json.loads((self.data_dir / "fares.json").read_text(encoding="utf-8"))
        self.holidays = {h["date"] for h in self.fares["holidays"]}
        self.advisories = self._load_advisories()
        self.holds = json.loads((self.data_dir / "holds_seed.json").read_text(encoding="utf-8"))
        self._tokens = {}  # token -> (tool name, frozen args); issued by the agent, never by the model

    # ------------------------------------------------------------------ data
    def _load_advisories(self):
        rows = []
        with open(self.data_dir / "advisories.csv", newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                raw_date = row["date"].strip()
                date = self._parse_date(raw_date)
                if date is None:
                    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
                        try:
                            date = dt.datetime.strptime(raw_date, fmt).date()
                            break
                        except ValueError:
                            continue
                if date is None:
                    continue
                rows.append({
                    "date": date.isoformat(),
                    "route": row["route"].strip().upper(),
                    "status": row["status"].strip(),
                    "from_time": row["from_time"].strip(),
                    "to_time": row["to_time"].strip(),
                    "delay_minutes": int(row["delay_minutes"] or 0),
                    "restriction": row["restriction"].strip(),
                    "note": row["note"].strip(),
                })
        return rows

    def _parse_date(self, value):
        s = str(value).strip()
        try:
            return dt.date.fromisoformat(s)
        except ValueError:
            pass
        if len(s) > 10 and s[10] in (" ", "T"):
            try:
                return dt.date.fromisoformat(s[:10])
            except ValueError:
                pass
        return None

    def _ghat_code(self, value):
        """Return (code, None) or (None, error_dict)."""
        res = self.resolve_ghat(value)
        if res["status"] == "ok":
            return res["code"], None
        return None, res

    def _route_between(self, a, b):
        for code, r in self.routes.items():
            if set(r["ends"]) == {a, b}:
                return code
        return None

    def _held(self, departure_id, date):
        seats = sum(h["passengers"] for h in self.holds if h["departure_id"] == departure_id and h["date"] == date)
        tws = sum(h["two_wheelers"] for h in self.holds if h["departure_id"] == departure_id and h["date"] == date)
        return seats, tws

    # ----------------------------------------------------------------- tools
    def resolve_date(self, text):
        """Turn 'today', 'tomorrow', a weekday name or '15 Jan' into YYYY-MM-DD."""
        t = str(text).strip().lower()
        if t in ("today", "tonight", "this morning", "this afternoon", "this evening"):
            return {"status": "ok", "date": self.today.isoformat(), "weekday": DAY_NAMES[self.today.weekday()]}
        if t in ("tomorrow", "tomorrow morning", "tomorrow evening"):
            d = self.today + dt.timedelta(days=1)
            return {"status": "ok", "date": d.isoformat(), "weekday": DAY_NAMES[d.weekday()]}
        full = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
        for i, name in enumerate(full):
            if t in (name, name[:3], "next " + name, "on " + name):
                ahead = (i - self.today.weekday()) % 7
                d = self.today + dt.timedelta(days=ahead)
                return {"status": "ok", "date": d.isoformat(), "weekday": DAY_NAMES[d.weekday()],
                        "note": "Weekday names mean the next such day, counting today."}
        d = self._parse_date(t)
        if d is None:
            for fmt in ("%d %b", "%d %B", "%b %d", "%B %d", "%d/%m/%Y", "%d-%m-%Y", "%d %b %Y", "%d %B %Y"):
                try:
                    p = dt.datetime.strptime(t.title() if "%b" in fmt or "%B" in fmt else t, fmt).date()
                except ValueError:
                    continue
                d = p.replace(year=self.today.year) if "%Y" not in fmt else p
                break
        if d is None:
            return {"status": "error", "message": f"Could not understand the date '{text}'. Use YYYY-MM-DD."}
        return {"status": "ok", "date": d.isoformat(), "weekday": DAY_NAMES[d.weekday()]}

    def resolve_ghat(self, name):
        """Match a ghat name, alias or code. Ambiguous names return candidates."""
        t = " ".join(str(name).lower().replace("-", " ").split())
        if t.endswith(" ghat") and t != "char ghat":
            t = t[: -len(" ghat")]
        matches = [
            g for g in self.ghats
            if t == g["code"].lower() or t in g["aliases"] or (t + " ghat") in g["aliases"] or t == g["name"].lower()
        ]
        if len(matches) == 1:
            g = matches[0]
            return {"status": "ok", "code": g["code"], "name": g["name"]}
        if len(matches) > 1:
            return {"status": "ambiguous", "message": f"'{name}' could mean more than one ghat. Ask the passenger which one: "
                    + " or ".join(g["name"] for g in matches) + "?",
                    "candidates": [{"code": g["code"], "name": g["name"]} for g in matches]}
        names = [a for g in self.ghats for a in g["aliases"]]
        close = difflib.get_close_matches(t, names, n=3, cutoff=0.8)
        suggestions = sorted({g["name"] for g in self.ghats for a in g["aliases"] if a in close})
        return {"status": "not_found",
                "message": f"No Jalrekha ghat called '{name}'. Jalrekha River Ferries does not serve '{name}'.",
                "suggestions": suggestions, "all_ghats": [g["name"] for g in self.ghats]}

    def find_departures(self, from_ghat, to_ghat, date, after="00:00", limit=5):
        """Direct departures between two ghats on a date, at or after a time."""
        a, err = self._ghat_code(from_ghat)
        if err:
            return err
        b, err = self._ghat_code(to_ghat)
        if err:
            return err
        if a == b:
            return {"status": "error", "message": "From and to are the same ghat."}
        raw_date_str = str(date).strip()
        if after == "00:00" and len(raw_date_str) > 10 and raw_date_str[10] in (" ", "T"):
            tail_time = raw_date_str[11:].strip()
            if len(tail_time) >= 5 and tail_time[2] == ":":
                after = tail_time[:5]
        d = self._parse_date(date)
        if d is None:
            resolved = self.resolve_date(date)
            if resolved["status"] == "ok":
                d = dt.date.fromisoformat(resolved["date"])
        if d is None:
            return {"status": "error", "message": "date must be YYYY-MM-DD, e.g. '2027-01-11'."}
        after_min = _parse_hhmm(after)
        if after_min is None:
            return {"status": "error", "message": "after must be a 24-hour time HH:MM, e.g. '07:40'."}
        route = self._route_between(a, b)
        if route is None:
            hubs = [g for g in sorted({e for r in self.routes.values() for e in r["ends"]})
                    if self._route_between(a, g) and self._route_between(g, b)]
            return {"status": "no_direct_route", "from": a, "to": b,
                    "message": f"No direct ferry between {a} and {b}. Call find_departures for leg 1 ({a} to {hubs[0] if hubs else 'interchange'}), "
                               f"then call find_departures for leg 2 ({hubs[0] if hubs else 'interchange'} to {b}) with after >= leg 1 arrive + {self.min_transfer} minutes.",
                    "interchanges": hubs}
        day = DAY_NAMES[d.weekday()]
        limit = max(1, min(int(limit), 20))
        advisories = self.get_advisory(d.isoformat(), route)["advisories"]
        found = []
        suspended = []
        for dep in self.departures:
            if dep["from"] != a or dep["to"] != b or day not in dep["days"]:
                continue
            dep_min = _to_minutes(dep["depart"])
            if dep_min < after_min:
                continue
            seats_held, tw_held = self._held(dep["departure_id"], d.isoformat())
            matching = [
                adv for adv in advisories
                if _to_minutes(adv["from_time"]) <= dep_min <= _to_minutes(adv["to_time"])
            ]
            notes = [adv["note"] for adv in matching if adv["note"]]
            advisory_note = "; ".join(notes) if notes else None
            if any(adv["status"] == "suspended" for adv in matching):
                suspended.append({
                    "departure_id": dep["departure_id"], "route": dep["route"],
                    "from": a, "to": b, "depart": dep["depart"], "arrive": dep["arrive"],
                    "vessel": dep["vessel"], "jetty": dep["jetty"],
                    "status": "suspended", "advisory_note": advisory_note,
                })
                continue
            delays = [adv["delay_minutes"] for adv in matching if adv["status"] == "delayed" or adv["delay_minutes"] > 0]
            delay_minutes = max(delays) if delays else 0
            status = "delayed" if delay_minutes > 0 else "on_time"
            expected_depart = _to_hhmm(dep_min + delay_minutes)
            tw_allowed = not any(adv["restriction"] == "no_two_wheelers" for adv in matching)
            found.append({
                "departure_id": dep["departure_id"], "route": dep["route"],
                "from": a, "to": b, "depart": dep["depart"], "arrive": dep["arrive"],
                "vessel": dep["vessel"], "jetty": dep["jetty"],
                "seats_free": dep["seats"] - seats_held,
                "two_wheeler_free": dep["two_wheeler_slots"] - tw_held,
                "status": status,
                "delay_minutes": delay_minutes,
                "expected_depart": expected_depart,
                "two_wheelers_allowed": tw_allowed,
                "advisory_note": advisory_note,
            })
        found.sort(key=lambda x: x["depart"])
        suspended.sort(key=lambda x: x["depart"])
        shown = found[:limit]
        out = {"status": "ok", "date": d.isoformat(), "weekday": day,
               "departures": shown, "suspended": suspended}
        if shown:
            out["next_or_earliest_depart"] = shown[0]["depart"]
            out["last_shown_depart"] = shown[-1]["depart"]
        if not found and not suspended and after_min > 0:
            out["note"] = (f"No departures at or after {after}. To see all departures on {d.isoformat()} "
                           "(including the last ferry of the day), call find_departures with after='00:00' and limit=20.")
        return out

    def get_advisory(self, date, route=None):
        """Service advisories (fog delays, suspensions, restrictions) for a date."""
        d = self._parse_date(date)
        if d is None:
            resolved = self.resolve_date(date)
            if resolved["status"] == "ok":
                d = dt.date.fromisoformat(resolved["date"])
        if d is None:
            return {"status": "error", "message": "date must be YYYY-MM-DD."}
        norm_route = str(route).strip().upper().split("-")[0] if route is not None else None
        rows = [a for a in self.advisories if a["date"] == d.isoformat()
                and (norm_route is None or a["route"] in (norm_route, "ALL"))]
        return {"status": "ok", "date": d.isoformat(), "advisories": rows}

    def get_fare(self, departure_id, date, adults=0, students=0, seniors=0, children_under_5=0,
                 two_wheelers=0, bicycles=0):
        """Total fare with a line-by-line breakdown, in rupees."""
        dep = self.by_id.get(str(departure_id).strip().upper())
        if dep is None:
            return {"status": "error",
                    "message": f"Unknown departure_id '{departure_id}'. Call find_departures first and use the exact departure_id it returns."}
        d = self._parse_date(date)
        if d is None:
            return {"status": "error", "message": "date must be YYYY-MM-DD."}
        counts = dict(adults=adults, students=students, seniors=seniors, children_under_5=children_under_5,
                      two_wheelers=two_wheelers, bicycles=bicycles)
        if any((not isinstance(v, int)) or isinstance(v, bool) or v < 0 for v in counts.values()):
            return {"status": "error", "message": "All counts must be whole numbers, 0 or more."}
        paying = adults + students + seniors
        if paying == 0:
            return {"status": "error", "message": "At least one paying passenger is needed."}
        if children_under_5 > 2 * paying:
            return {"status": "error", "message": "At most 2 free children under 5 per paying passenger."}
        r = dep["route"]
        base = self.fares["adult"][r]
        half = math.ceil(base / 2)
        no_student_concession = (d.weekday() == 6) or (d.isoformat() in self.holidays)
        student_fare = base if no_student_concession else half
        lines = []
        if adults:
            lines.append({"item": "adult", "count": adults, "each": base})
        if students:
            lines.append({"item": "student", "count": students, "each": student_fare})
        if seniors:
            lines.append({"item": "senior (60+)", "count": seniors, "each": half})
        if children_under_5:
            lines.append({"item": "child under 5", "count": children_under_5, "each": 0})
        if dep["depart"] >= "19:00":
            lines.append({"item": "night surcharge", "count": paying, "each": 5})
        if two_wheelers:
            lines.append({"item": "two-wheeler", "count": two_wheelers, "each": self.fares["two_wheeler"][r]})
        if bicycles:
            lines.append({"item": "bicycle", "count": bicycles, "each": self.fares["bicycle"][r]})
        total = sum(x["count"] * x["each"] for x in lines)
        return {"status": "ok", "departure_id": dep["departure_id"], "date": d.isoformat(),
                "currency": "INR", "lines": lines, "total": total}

    # --------------------------------------------------------- action tool
    def issue_confirmation(self, tool_name, args):
        """Called by the AGENT CODE (never by the model) after the passenger says yes."""
        frozen = _freeze(tool_name, args)
        token = "CONF-" + hashlib.sha1(f"{tool_name}|{frozen}|{len(self._tokens)}".encode()).hexdigest()[:8].upper()
        self._tokens[token] = (tool_name, frozen)
        return token

    def create_hold(self, departure_id, date, passengers, two_wheelers=0, confirmation_token=None):
        """Hold seats for 30 minutes. Needs a token issued by the agent after an explicit yes."""
        args = {"departure_id": departure_id, "date": date, "passengers": passengers, "two_wheelers": two_wheelers}
        expected = self._tokens.pop(confirmation_token, None) if confirmation_token else None
        if expected is None or expected != ("create_hold", _freeze("create_hold", args)):
            return {"status": "error", "message": "Not confirmed. The passenger must say yes to this exact hold first."}
        dep = self.by_id.get(str(departure_id).strip().upper())
        d = self._parse_date(date)
        if dep is None or d is None:
            return {"status": "error", "message": "Unknown departure_id or bad date."}
        if DAY_NAMES[d.weekday()] not in dep["days"]:
            return {"status": "error", "message": f"{dep['departure_id']} does not run on {DAY_NAMES[d.weekday()]}."}
        if not isinstance(passengers, int) or isinstance(passengers, bool) or passengers < 1 or passengers > 6:
            return {"status": "error", "message": "A hold is for 1 to 6 passengers."}
        if not isinstance(two_wheelers, int) or isinstance(two_wheelers, bool) or two_wheelers < 0:
            return {"status": "error", "message": "two_wheelers must be a whole number, 0 or more."}
        dep_min = _to_minutes(dep["depart"])
        for adv in self.get_advisory(d.isoformat(), dep["route"])["advisories"]:
            if _to_minutes(adv["from_time"]) <= dep_min <= _to_minutes(adv["to_time"]):
                if adv["status"] == "suspended":
                    return {"status": "error", "message": f"This departure is suspended: {adv['note']}"}
                if adv["restriction"] == "no_two_wheelers" and two_wheelers:
                    return {"status": "error", "message": f"Two-wheelers are not carried: {adv['note']}"}
        seats_held, tw_held = self._held(dep["departure_id"], d.isoformat())
        if seats_held + passengers > dep["seats"]:
            return {"status": "error", "message": f"Only {dep['seats'] - seats_held} seats left."}
        if two_wheelers and tw_held + two_wheelers > dep["two_wheeler_slots"]:
            left = dep["two_wheeler_slots"] - tw_held
            return {"status": "error", "message": f"No two-wheeler space available: only {left} two-wheeler slots left."}
        n = len(self.holds) + 1
        code = "H" + hashlib.sha1(f"{dep['departure_id']}|{d.isoformat()}|{n}".encode()).hexdigest()[:5].upper()
        self.holds.append({"hold_code": code, "departure_id": dep["departure_id"], "date": d.isoformat(),
                           "passengers": passengers, "two_wheelers": two_wheelers})
        return {"status": "ok", "hold_code": code, "departure_id": dep["departure_id"], "date": d.isoformat(),
                "depart": dep["depart"], "passengers": passengers, "two_wheelers": two_wheelers,
                "valid_minutes": 30, "message": "Pay at the ticket counter or by UPI within 30 minutes."}

    # ------------------------------------------------------------ registry
    def call(self, name, args):
        """Run a tool by name. The agent must validate args against specs() first."""
        fn = {
            "resolve_date": self.resolve_date,
            "resolve_ghat": self.resolve_ghat,
            "find_departures": self.find_departures,
            "get_advisory": self.get_advisory,
            "get_fare": self.get_fare,
            "create_hold": self.create_hold,
        }.get(name)
        if fn is None:
            return {"status": "error", "message": f"Unknown tool '{name}'."}
        return fn(**args)


def specs():
    """JSON-schema descriptions of the tools, in the common 'function' format.

    create_hold is listed WITHOUT confirmation_token: the model must never see
    or send it. The agent adds it after the passenger confirms.
    """
    return [
        {"name": "resolve_date",
         "description": "Convert a ferry travel date word like 'today', 'tomorrow', 'Tuesday', 'Wednesday', 'Friday', 'Sunday' or '15 Jan' into YYYY-MM-DD. Do NOT call this for non-ferry topics (buses, trains, sports) or place names.",
         "parameters": {"type": "object", "properties": {
             "text": {"type": "string", "description": "Date word or phrase, e.g. 'tomorrow', 'Wednesday', '15 Jan'."}},
             "required": ["text"]}},
        {"name": "resolve_ghat",
         "description": "Look up a Jalrekha ferry ghat name or nickname (such as 'Char Ghat'). Do NOT call this for bus/train destinations.",
         "parameters": {"type": "object", "properties": {
             "name": {"type": "string", "description": "Exact ghat name as written by the passenger, e.g. 'Char Ghat'."}},
             "required": ["name"]}},
        {"name": "find_departures",
         "description": "List direct Jalrekha ferries between two ghats on a YYYY-MM-DD date. Returns departure_id, depart, arrive, delay_minutes, expected_depart, suspended ferries, seats_free, two_wheeler_free, and two_wheelers_allowed.",
         "parameters": {"type": "object", "properties": {
             "from_ghat": {"type": "string", "description": "Origin ghat name or code: Rajhans (RJH), Shimulbari (SML), Kalachar (KLC), Dighirpar (DGP), Ranibagan (RNB), Phulpara (PHL), Teenmohana (TMH), or 'Char Ghat'."},
             "to_ghat": {"type": "string", "description": "Destination ghat name or code: Rajhans (RJH), Shimulbari (SML), Kalachar (KLC), Dighirpar (DGP), Ranibagan (RNB), Phulpara (PHL), or Teenmohana (TMH)."},
             "date": {"type": "string", "description": "Travel date strictly as YYYY-MM-DD (no time attached), e.g. '2027-01-11'."},
             "after": {"type": "string", "description": "Earliest 24-hour time HH:MM, e.g. '07:40' or '09:00'. Default '00:00'. Use '00:00' for earliest, first, or last ferry."},
             "limit": {"type": "integer", "description": "Max departures to return (1 to 20, default 5). Pass 20 when looking for the last ferry of the day."}},
             "required": ["from_ghat", "to_ghat", "date"]}},
        {"name": "get_advisory",
         "description": "List fog delays, route suspensions, and low-water two-wheeler restrictions for a YYYY-MM-DD date.",
         "parameters": {"type": "object", "properties": {
             "date": {"type": "string", "description": "Travel date strictly as YYYY-MM-DD, e.g. '2027-01-12'."},
             "route": {"type": "string", "description": "Optional route code: R1, R2, R3, R4, R5, or R6."}},
             "required": ["date"]}},
        {"name": "get_fare",
         "description": "Calculate total ticket fare in rupees (INR) for an exact departure_id and YYYY-MM-DD date.",
         "parameters": {"type": "object", "properties": {
             "departure_id": {"type": "string", "description": "Exact timetable ID formatted ROUTE-FROM-HHMM, e.g. 'R2-RJH-0810', 'R3-SML-0930', 'R1-RJH-1630', 'R5-RJH-2000', 'R2-RJH-1110'."},
             "date": {"type": "string", "description": "Travel date strictly as YYYY-MM-DD, e.g. '2027-01-12'."},
             "adults": {"type": "integer", "description": "Adult count (0 if passenger is only students/seniors)."},
             "students": {"type": "integer", "description": "Student count (0 if none)."},
             "seniors": {"type": "integer", "description": "Senior (aged 60+) count (0 if none)."},
             "children_under_5": {"type": "integer", "description": "Children under 5 count (0 if none)."},
             "two_wheelers": {"type": "integer", "description": "Scooter or motorbike count (0 if none)."},
             "bicycles": {"type": "integer", "description": "Bicycle count (0 if none)."}},
             "required": ["departure_id", "date"]}},
        {"name": "create_hold",
         "description": "Request a 30-minute hold for 1 to 6 passengers (and optional two-wheelers) on an exact departure_id and YYYY-MM-DD date.",
         "parameters": {"type": "object", "properties": {
             "departure_id": {"type": "string", "description": "Exact timetable ID formatted ROUTE-FROM-HHMM, e.g. 'R1-RJH-0815', 'R5-RJH-1000', 'R5-RJH-1230', 'R6-PHL-0815'."},
             "date": {"type": "string", "description": "Travel date strictly as YYYY-MM-DD, e.g. '2027-01-12'."},
             "passengers": {"type": "integer", "description": "Total passenger seats to hold (integer 1 to 6)."},
             "two_wheelers": {"type": "integer", "description": "Number of scooters/motorbikes (integer, default 0)."}},
             "required": ["departure_id", "date", "passengers"]}},
    ]

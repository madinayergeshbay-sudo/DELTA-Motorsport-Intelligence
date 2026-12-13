from functools import lru_cache
from pathlib import Path
import json
import time

import requests
import pandas as pd
import fastf1


ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / ".cache"
CACHE_DIR.mkdir(exist_ok=True)

fastf1.Cache.enable_cache(str(CACHE_DIR))

BASE_URL = "https://api.jolpi.ca/ergast/f1"

CODES = {
    "Race": "R",
    "Qualifying": "Q",
    "Practice 1": "FP1",
    "Practice 2": "FP2",
    "Practice 3": "FP3",
    "Free Practice 1": "FP1",
    "Free Practice 2": "FP2",
    "Free Practice 3": "FP3",
    "Sprint": "S",
    "Sprint Qualifying": "SQ",
    "Sprint Shootout": "SS"
}


def records(df):
    return json.loads(
        pd.DataFrame(df).to_json(
            orient="records",
            date_format="iso"
        )
    )


def fetch_races(path):

    rows = []
    offset = 0
    deadline = time.monotonic() + 120

    while True:

        remaining = deadline - time.monotonic()

        if remaining <= 0:
            raise TimeoutError(
                "Jolpica data request timed out."
            )

        response = requests.get(
            f"{BASE_URL}/{path.strip('/')}/",
            params={
                "limit": 100,
                "offset": offset,
                "format": "json"
            },
            timeout=min(15, remaining)
        )

        response.raise_for_status()

        data = response.json()["MRData"]

        rows.extend(
            data["RaceTable"]["Races"]
        )

        limit = int(data["limit"])
        total = int(data["total"])

        if limit <= 0:
            break

        offset += limit

        if offset >= total:
            break

        time.sleep(0.3)

    return rows


def seconds(value):

    if value is None:
        return None

    try:
        result = 0

        for part in str(value).split(":"):
            result = result * 60 + float(part)

        return result

    except (ValueError, TypeError):
        return None


@lru_cache(maxsize=8)
def get_schedule(year):

    raw = fetch_races(str(year))

    schedule = []

    for race in raw:

        circuit = race["Circuit"]
        location = circuit["Location"]

        sessions = []

        session_keys = [
            ("FirstPractice", "Practice 1"),
            ("SecondPractice", "Practice 2"),
            ("ThirdPractice", "Practice 3"),
            ("SprintShootout", "Sprint Shootout"),
            ("SprintQualifying", "Sprint Qualifying"),
            ("Sprint", "Sprint"),
            ("Qualifying", "Qualifying")
        ]

        for field, name in session_keys:

            if field in race:

                session = race[field]

                sessions.append((
                    session.get("date", ""),
                    session.get("time", ""),
                    name
                ))

        sessions.append((
            race.get("date", ""),
            race.get("time", ""),
            "Race"
        ))

        sessions.sort()

        event = {
            "RoundNumber": int(race["round"]),
            "EventName": race["raceName"],
            "Country": location["country"],
            "Location": location["locality"],
            "CircuitName": circuit["circuitName"],
            "EventDate": race["date"]
        }

        for i, (_, _, name) in enumerate(
            sessions, start=1
        ):
            event[f"Session{i}"] = name

        schedule.append(event)

    return schedule


def find_round(year, grand_prix):

    query = str(grand_prix).strip().casefold()

    schedule = get_schedule(year)

    for race in schedule:

        if query == str(race["RoundNumber"]):
            return race

        if query == race["EventName"].casefold():
            return race

    for race in schedule:

        names = [
            race.get("EventName", ""),
            race.get("Country", ""),
            race.get("Location", ""),
            race.get("CircuitName", "")
        ]

        if any(
            query in str(name).casefold()
            for name in names
        ):
            return race

    raise ValueError(
        f"Grand Prix not found: {grand_prix}"
    )


def get_sessions(year, grand_prix):

    event = find_round(year, grand_prix)

    sessions = []

    for i in range(1, 8):

        name = event.get(f"Session{i}")

        if name in CODES:

            sessions.append({
                "name": name,
                "code": CODES[name]
            })

    return sessions


@lru_cache(maxsize=3)
def load_session(
    year,
    grand_prix,
    code,
    telemetry=False
):

    event = find_round(year, grand_prix)

    session = fastf1.get_session(
        year,
        event["RoundNumber"],
        CODES.get(code, code)
    )

    session.load(
        laps=True,
        telemetry=telemetry,
        weather=False,
        messages=False
    )

    if session.laps.empty:
        raise ValueError(
            "No recorded lap data."
        )

    return session


@lru_cache(maxsize=8)
def jolpica_race(year, grand_prix):

    event = find_round(year, grand_prix)

    path = f"{year}/{event['RoundNumber']}"

    raw_results = fetch_races(
        f"{path}/results"
    )

    if not raw_results:
        raise ValueError(
            "Race results unavailable."
        )

    drivers = {}
    results = []

    for race in raw_results:

        for item in race.get("Results", []):

            driver = item["Driver"]

            code = driver.get(
                "code",
                driver["driverId"]
            )

            team = item["Constructor"]["name"]

            drivers[driver["driverId"]] = (
                code,
                team
            )

            results.append({
                "Abbreviation": code,
                "FullName": (
                    driver["givenName"]
                    + " "
                    + driver["familyName"]
                ),
                "TeamName": team,
                "Position": int(item["position"]),
                "GridPosition": int(item["grid"]),
                "Points": float(item["points"]),
                "Status": item["status"]
            })

    laps = []

    for race in fetch_races(f"{path}/laps"):

        for lap in race.get("Laps", []):

            for timing in lap["Timings"]:

                code, team = drivers.get(
                    timing["driverId"],
                    (timing["driverId"], None)
                )

                laps.append({
                    "Driver": code,
                    "Team": team,
                    "LapNumber": int(lap["number"]),
                    "LapTimeSeconds": seconds(
                        timing["time"]
                    ),
                    "Position": int(
                        timing["position"]
                    ),
                    "Compound": None,
                    "TyreLife": None,
                    "Stint": None
                })

    pitstops = []
    pitstop_error = None

    try:

        for race in fetch_races(
            f"{path}/pitstops"
        ):

            for stop in race.get("PitStops", []):

                code, _ = drivers.get(
                    stop["driverId"],
                    (stop["driverId"], None)
                )

                pitstops.append({
                    "Driver": code,
                    "Lap": int(stop["lap"]),
                    "Stop": int(stop["stop"]),
                    "Duration": seconds(
                        stop.get("duration")
                    )
                })

    except (requests.RequestException, TimeoutError) as e:

        pitstop_error = str(e)

    valid = [
        lap for lap in laps
        if lap["LapTimeSeconds"] is not None
    ]

    fastest = min(
        valid,
        key=lambda x: x["LapTimeSeconds"],
        default={}
    )

    return {
        "source": "Jolpica F1",
        "event": event["EventName"],
        "year": year,
        "session": "R",
        "round": event["RoundNumber"],
        "circuit_name": event["CircuitName"],
        "location": {
            "country": event["Country"],
            "locality": event["Location"]
        },
        "fastest_driver": fastest.get("Driver"),
        "fastest_lap": fastest.get("LapTimeSeconds"),
        "drivers": sorted({
            x["Abbreviation"] for x in results
        }),
        "laps": laps,
        "results": results,
        "pitstops": pitstops,
        "pitstop_error": pitstop_error,
        "circuit": [],
        "telemetry_available": False
    }


@lru_cache(maxsize=8)
def get_race_data(
    year,
    grand_prix,
    session_type
):

    code = CODES.get(
        session_type,
        session_type
    )

    # Race: Jolpica API
    if code == "R":

        return jolpica_race(
            year,
            grand_prix
        )

    # Practice, Qualifying and Sprint: FastF1
    session = load_session(
        year,
        grand_prix,
        code
    )

    df = session.laps.copy()

    for column in [
        "LapTime",
        "Sector1Time",
        "Sector2Time",
        "Sector3Time"
    ]:

        if column in df.columns:

            df[column + "Seconds"] = (
                df[column].dt.total_seconds()
            )

    columns = [
        "Driver",
        "Team",
        "LapNumber",
        "LapTimeSeconds",
        "Position",
        "Compound",
        "TyreLife",
        "Stint",
        "Sector1TimeSeconds",
        "Sector2TimeSeconds",
        "Sector3TimeSeconds",
        "SpeedI1",
        "SpeedI2",
        "SpeedFL",
        "SpeedST",
        "IsAccurate",
        "TrackStatus"
    ]

    available = [
        c for c in columns
        if c in df.columns
    ]

    result_columns = [
        "Abbreviation",
        "FullName",
        "TeamName",
        "Position",
        "GridPosition",
        "Points",
        "Status"
    ]

    available_results = [
        c for c in result_columns
        if c in session.results.columns
    ]

    pitstops = []

    if "PitInTime" in df.columns:

        pit_laps = df[
            df["PitInTime"].notna()
        ]

        for _, lap in pit_laps.iterrows():

            pitstops.append({
                "Driver": str(lap["Driver"]),
                "Lap": int(lap["LapNumber"])
                if pd.notna(lap["LapNumber"])
                else None,
                "Compound": str(lap.get("Compound"))
                if pd.notna(lap.get("Compound"))
                else None
            })

    return {
        "source": "FastF1",
        "event": str(
            session.event["EventName"]
        ),
        "year": year,
        "session": code,
        "round": int(
            session.event["RoundNumber"]
        ),
        "circuit_name": str(
            session.event["Location"]
        ),
        "laps": records(df[available]),
        "results": records(
            session.results[available_results]
        ),
        "pitstops": pitstops,
        "drivers": sorted(
            df["Driver"]
            .dropna()
            .unique()
            .tolist()
        ),
        "circuit": [],
        "telemetry_available": None
    }


@lru_cache(maxsize=6)
def get_telemetry(
    year,
    grand_prix,
    session_type,
    driver
):

    session = load_session(
        year,
        grand_prix,
        session_type,
        telemetry=True
    )

    lap = (
        session.laps
        .pick_drivers(driver.upper())
        .pick_fastest()
    )

    if lap is None or pd.isna(lap["LapTime"]):

        raise ValueError(
            "No valid lap for this driver."
        )

    df = lap.get_telemetry()

    if df.empty:

        raise ValueError(
            "Telemetry unavailable."
        )

    columns = [
        "Distance",
        "Speed",
        "RPM",
        "Throttle",
        "Brake",
        "nGear",
        "DRS",
        "X",
        "Y",
        "Z"
    ]

    available = [
        c for c in columns
        if c in df.columns
    ]

    return {
        "source": "FastF1",
        "driver": driver.upper(),
        "year": year,
        "event": str(
            session.event["EventName"]
        ),
        "session": CODES.get(
            session_type,
            session_type
        ),
        "lap_number": int(lap["LapNumber"]),
        "lap_time": float(
            lap["LapTime"].total_seconds()
        ),
        "telemetry": records(df[available])
    }
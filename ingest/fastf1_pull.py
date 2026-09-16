import fastf1
from fastf1.exceptions import RateLimitExceededError
import pandas as pd
from ingest.db import (
    get_connection,
    get_or_create_circuit,
    get_or_create_driver_team_season,
    get_or_create_race,
    get_or_create_session,
    get_or_create_team,
    get_or_create_driver,
    insert_result,
    insert_lap,
    insert_pit_stop,
    insert_weather
)
import os
import math

# Enable caching for FastF1
CACHE_DIR = os.path.join(os.path.dirname(__file__), '..', 'cache')
fastf1.Cache.enable_cache(CACHE_DIR)

YEARS = [2022, 2023, 2024, 2025]

VALID_COMPOUNDS = {'SOFT', 'MEDIUM', 'HARD', 'INTERMEDIATE', 'WET'}

def pull_session(year, event, session_type):
    # Get the session data from FastF1
    session = fastf1.get_session(year, event, session_type)
    session.load(laps=True, telemetry=False, weather=True, messages=False)

    # Connect to the database
    conn = get_connection()

    # Get or create the circuit in the database
    circuit_id = get_or_create_circuit(
        conn,
        name=session.event.Location,
        country=session.event.Country,
        location=session.event.Location
    )

    race_id = get_or_create_race(
        conn,
        season=int(session.event.year),
        round=int(session.event.RoundNumber),
        circuit_id=circuit_id,
        name=session.event.EventName,
        event_date=session.event.EventDate.date()
    )

    session_id = get_or_create_session(
        conn,
        race_id=race_id,
        session_type=session_type,
        session_date=session.date
    )

    # Insert session-level weather, aggregated from the time-series weather data.
    # Some sessions have no weather data available from FastF1 at all - skip rather
    # than insert NaNs into NOT NULL columns.
    weather = session.weather_data
    if weather.empty:
        print(f"  No weather data available for {session.event.EventName} {session_type}, skipping weather insert")
    else:
        insert_weather(
            conn,
            session_id=session_id,
            air_temp_c=float(weather['AirTemp'].mean()),
            track_temp_c=float(weather['TrackTemp'].mean()),
            humidity_pct=to_int_or_none(weather['Humidity'].mean()),
            is_raining=bool((weather['Rainfall'] == True).any())
        )


    # Insert session results, and build a code -> driver_id map for the laps pass below
    driver_ids_by_code = {}
    for _, row in session.results.iterrows():
        team_id = get_or_create_team(conn, row['TeamName'])
        driver_id = get_or_create_driver(
            conn,
            code=row['Abbreviation'],
            driver_number=to_int_or_none(row['DriverNumber']),
            first_name=row['FirstName'],
            last_name=row['LastName']
        )
        driver_ids_by_code[row['Abbreviation']] = driver_id
        insert_result(
            conn,
            session_id=session_id,
            driver_id=driver_id,
            grid_position=to_int_or_none(row['GridPosition']),
            finish_position=to_int_or_none(row['Position']),
            points=row['Points'],
            status=row['Status']
        )
        get_or_create_driver_team_season(
            conn,
            driver_id=driver_id,
            team_id=team_id,
            season=int(session.event.year)
        )

    # Insert laps, and derive pit stops per driver from PitInTime/PitOutTime pairs
    for code, driver_laps in session.laps.groupby('Driver'):
        driver_id = driver_ids_by_code.get(code)
        if driver_id is None:
            continue

        driver_laps = driver_laps.sort_values('LapNumber')
        pending_pit_in = None  # (lap_number, PitInTime) awaiting the following out-lap

        for _, lap in driver_laps.iterrows():
            lap_number = to_int_or_none(lap['LapNumber'])

            insert_lap(
                conn,
                session_id=session_id,
                driver_id=driver_id,
                lap_number=lap_number,
                lap_time_ms=to_ms_or_none(lap['LapTime']),
                sector1_ms=to_ms_or_none(lap['Sector1Time']),
                sector2_ms=to_ms_or_none(lap['Sector2Time']),
                sector3_ms=to_ms_or_none(lap['Sector3Time']),
                compound=normalize_compound(lap['Compound']),
                tyre_life=to_int_or_none(lap['TyreLife']),
                stint_number=to_int_or_none(lap['Stint']),
                position=to_int_or_none(lap['Position']),
                track_status=lap['TrackStatus'] if pd.notna(lap['TrackStatus']) else None,
                is_pit_out_lap=bool(pd.notna(lap['PitOutTime'])),
                is_pit_in_lap=bool(pd.notna(lap['PitInTime'])),
                is_accurate=bool(lap['IsAccurate'])
            )

            # A pit stop spans two laps: the in-lap (PitInTime set) and the following out-lap
            # (PitOutTime set). Duration is the gap between those two timestamps, recorded
            # against the in-lap's lap number.
            if pending_pit_in is not None and pd.notna(lap['PitOutTime']):
                in_lap_number, pit_in_time = pending_pit_in
                duration_ms = to_ms_or_none(lap['PitOutTime'] - pit_in_time)
                if duration_ms is not None:
                    insert_pit_stop(
                        conn,
                        session_id=session_id,
                        driver_id=driver_id,
                        lap_number=in_lap_number,
                        duration_ms=duration_ms
                    )
                pending_pit_in = None

            if pd.notna(lap['PitInTime']):
                pending_pit_in = (lap_number, lap['PitInTime'])

    conn.close()
    return session_id

# Helper function to convert a value to an integer or return None if it's NaN
def to_int_or_none(val):
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return None
    return int(val)

# Helper function to convert a pandas Timedelta to milliseconds, or None if it's missing (NaT)
def to_ms_or_none(td):
    if pd.isna(td):
        return None
    return int(td.total_seconds() * 1000)

# Normalize FastF1 compound strings to the values allowed by laps.compound's CHECK constraint
def normalize_compound(compound):
    if compound in VALID_COMPOUNDS:
        return compound
    return 'UNKNOWN'

if __name__ == "__main__":

    # Pulling sessions from the ground effect era 2022-2025
    pulled = []
    failed = []

    rate_limited = False
    for year in YEARS:
        if rate_limited:
            break

        try:
            events = fastf1.get_event_schedule(year)
        except RateLimitExceededError:
            print(f"Rate limit hit fetching {year} schedule, stopping run")
            break

        events = events[events['RoundNumber'] > 0] # Skip pre-season testing
        for _, event in events.iterrows():
            label = f"{year} Round {event['RoundNumber']}: {event['EventName']}"
            print(f"Pulling {label}...")
            try:
                pull_session(year, event['RoundNumber'], 'R')
                print("  OK")
                pulled.append(label)
            except RateLimitExceededError:
                print(f"  Rate limit hit, stopping run (already-pulled races are cached, safe to rerun later)")
                failed.append(label)
                rate_limited = True
                break
            except Exception as e:
                print(f"  FAILED: {e}")
                failed.append(label)

    print(f"\nDone: {len(pulled)} pulled, {len(failed)} failed")
    if failed:
        print("Failed:")
        for f in failed:
            print(f"  - {f}")

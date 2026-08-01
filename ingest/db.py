import psycopg2
from dotenv import load_dotenv
import os

def get_connection():
    load_dotenv()  # Load environment variables from .env file
    
    conn = psycopg2.connect(
        host="localhost",
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"]
    )
    return conn


def get_or_create_circuit(conn, name, country, location):
    cur = conn.cursor()
    # Check if the circuit already exists
    cur.execute("SELECT circuit_id FROM circuits WHERE name = %s", (name,))
    row = cur.fetchone()
    if row:
        return row[0] # Return the existing circuit_id
    
    # If not, insert the new circuit
    cur.execute(
        "INSERT INTO circuits (name, country, location) VALUES (%s, %s, %s) RETURNING circuit_id",
        (name, country, location)
    )
    new_id = cur.fetchone()[0] # Grabs the result of the RETURNING clause of our statement above
    conn.commit()
    return new_id


def get_or_create_team(conn, name):
    cur = conn.cursor()
    
    cur.execute("SELECT team_id FROM teams WHERE name = %s", (name,))
    row = cur.fetchone()
    if row:
        return row[0] 
    
    cur.execute( "INSERT INTO teams (name) VALUES (%s) RETURNING team_id", (name,))
    new_id = cur.fetchone()[0]
    conn.commit()
    return new_id


def get_or_create_driver(conn, code, driver_number, first_name, last_name):
    cur = conn.cursor()

    cur.execute("SELECT driver_id FROM drivers WHERE code = %s", (code,))
    row = cur.fetchone()
    if row:
        return row[0]
    
    cur.execute(
        "INSERT INTO drivers (code, driver_number, first_name, last_name) VALUES (%s, %s, %s, %s) RETURNING driver_id",
        (code, driver_number, first_name, last_name)
    )
    new_id = cur.fetchone()[0]
    conn.commit()
    return new_id

def get_or_create_race(conn, season, round, circuit_id, name, event_date):
    cur = conn.cursor()
    
    cur.execute("SELECT race_id FROM races WHERE season = %s AND round = %s", (season, round))
    row = cur.fetchone()
    if row:
        return row[0]
    
    cur.execute(
        "INSERT INTO races (season, round, circuit_id, name, event_date) VALUES (%s, %s, %s, %s, %s) RETURNING race_id",
        (season, round, circuit_id, name, event_date)
    )
    new_id = cur.fetchone()[0]
    conn.commit()
    return new_id

def get_or_create_session(conn, race_id, session_type, session_date):
    cur = conn.cursor()
    
    cur.execute("SELECT session_id FROM sessions WHERE race_id = %s AND session_type = %s", (race_id, session_type))
    row = cur.fetchone()
    if row:
        return row[0]
    
    cur.execute(
        "INSERT INTO sessions (race_id, session_type, session_date) VALUES (%s, %s, %s) RETURNING session_id",
        (race_id, session_type, session_date)
    )
    new_id = cur.fetchone()[0]
    conn.commit()
    return new_id   

def get_or_create_driver_team_season(conn, driver_id, team_id, season):
    cur = conn.cursor()

    cur.execute("SELECT 1 FROM driver_team_season WHERE driver_id = %s AND season = %s", (driver_id, season))
    if cur.fetchone():
        return

    cur.execute(
        "INSERT INTO driver_team_season (driver_id, team_id, season) VALUES (%s, %s, %s)",
        (driver_id, team_id, season)
    )
    conn.commit()

def insert_result(conn, session_id, driver_id, grid_position, finish_position, points, status):
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM results WHERE session_id = %s AND driver_id = %s", (session_id, driver_id))
    if cur.fetchone():
        return
    cur.execute(
        "INSERT INTO results (session_id, driver_id, grid_position, finish_position, points, status) VALUES (%s, %s, %s, %s, %s, %s)",
        (session_id, driver_id, grid_position, finish_position, points, status)
    )
    conn.commit()

def insert_lap(conn, session_id, driver_id, lap_number, lap_time_ms, sector1_ms, sector2_ms, sector3_ms, compound, tyre_life, stint_number, position, track_status, is_pit_out_lap, is_pit_in_lap, is_accurate):
    cur = conn.cursor()

    cur.execute("SELECT 1 FROM laps WHERE session_id = %s AND driver_id = %s AND lap_number = %s", (session_id, driver_id, lap_number))
    if cur.fetchone():
        return
    
    cur.execute(
        "INSERT INTO laps (session_id, driver_id, lap_number, lap_time_ms, sector1_ms, sector2_ms, sector3_ms, compound, tyre_life, stint_number, position, track_status, is_pit_out_lap, is_pit_in_lap, is_accurate) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (session_id, driver_id, lap_number, lap_time_ms, sector1_ms, sector2_ms, sector3_ms, compound, tyre_life, stint_number, position, track_status, is_pit_out_lap, is_pit_in_lap, is_accurate)
    )

    conn.commit()

def insert_pit_stop(conn, session_id, driver_id, lap_number, duration_ms):
    cur = conn.cursor()

    cur.execute("SELECT 1 FROM pit_stops WHERE session_id = %s AND driver_id = %s AND lap_number = %s", (session_id, driver_id, lap_number))
    if cur.fetchone():
        return
    
    cur.execute(
        "INSERT INTO pit_stops (session_id, driver_id, lap_number, duration_ms) VALUES (%s, %s, %s, %s)",
        (session_id, driver_id, lap_number, duration_ms)
    )

    conn.commit()

def insert_weather(conn, session_id, air_temp_c, track_temp_c, humidity_pct, is_raining):
    cur = conn.cursor()

    cur.execute("SELECT 1 FROM weather WHERE session_id = %s", (session_id,))
    if cur.fetchone():
        return

    cur.execute(
        "INSERT INTO weather (session_id, air_temp_c, track_temp_c, humidity_pct, is_raining) VALUES (%s, %s, %s, %s, %s)", 
        (session_id, air_temp_c, track_temp_c, humidity_pct, is_raining)
    )

    conn.commit()


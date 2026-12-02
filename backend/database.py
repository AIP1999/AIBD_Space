import sqlite3
from pathlib import Path

DB_PATH = Path("aidb_space.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS rockets (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                full_name TEXT,
                family TEXT,
                manufacturer TEXT,
                country_code TEXT,
                active INTEGER DEFAULT 1,
                reusable INTEGER DEFAULT 0,
                description TEXT,
                image_url TEXT,
                height_m REAL,
                diameter_m REAL,
                launch_mass_t REAL,
                leo_capacity_kg INTEGER,
                gto_capacity_kg INTEGER,
                launch_cost_usd TEXT,
                maiden_flight TEXT,
                total_launches INTEGER DEFAULT 0,
                successful_launches INTEGER DEFAULT 0,
                failed_launches INTEGER DEFAULT 0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS launches (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                rocket_id INTEGER,
                rocket_name TEXT,
                agency TEXT,
                net_date TEXT,
                status_name TEXT,
                status_abbrev TEXT,
                is_upcoming INTEGER DEFAULT 0,
                pad_name TEXT,
                location_name TEXT,
                orbit TEXT,
                mission_description TEXT,
                image_url TEXT,
                webcast_url TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (rocket_id) REFERENCES rockets(id)
            );

            CREATE INDEX IF NOT EXISTS idx_launches_upcoming ON launches(is_upcoming, net_date);
            CREATE INDEX IF NOT EXISTS idx_launches_rocket ON launches(rocket_id);
            CREATE INDEX IF NOT EXISTS idx_rockets_name ON rockets(name);
            """
        )

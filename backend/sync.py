import os
import httpx
from database import get_connection

BASE_URL = (os.getenv("LL2_BASE_URL") or "https://lldev.thespacedevs.com/2.3.0").strip().strip("\"'")


def _extract_image(obj: dict | None) -> str | None:
    if not obj or not isinstance(obj, dict):
        return None
    return obj.get("image_url") or obj.get("thumbnail_url")


def _extract_country(manufacturer: dict | None) -> str:
    if not manufacturer:
        return "N/A"
    countries = manufacturer.get("country") or []
    if isinstance(countries, list) and countries:
        return countries[0].get("alpha_3_code") or countries[0].get("name", "N/A")
    return manufacturer.get("country_code") or "N/A"


async def sync_rockets(client: httpx.AsyncClient, limit: int = 50) -> int:
    url = f"{BASE_URL}/launcher_configurations/"
    params = {"mode": "detailed", "limit": limit, "ordering": "-total_launch_count"}
    resp = await client.get(url, params=params, timeout=30.0)
    resp.raise_for_status()
    items = resp.json().get("results", [])

    with get_connection() as conn:
        for r in items:
            mfr = r.get("manufacturer") or {}
            families = r.get("families") or []
            family_name = families[0].get("name") if families else r.get("family", "")

            conn.execute(
                """
                INSERT INTO rockets (
                    id, name, full_name, family, manufacturer, country_code,
                    active, reusable, description, image_url,
                    height_m, diameter_m, launch_mass_t, leo_capacity_kg, gto_capacity_kg,
                    launch_cost_usd, maiden_flight,
                    total_launches, successful_launches, failed_launches, updated_at
                ) VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP
                )
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    full_name=excluded.full_name,
                    family=excluded.family,
                    manufacturer=excluded.manufacturer,
                    country_code=excluded.country_code,
                    active=excluded.active,
                    reusable=excluded.reusable,
                    description=excluded.description,
                    image_url=excluded.image_url,
                    height_m=excluded.height_m,
                    diameter_m=excluded.diameter_m,
                    launch_mass_t=excluded.launch_mass_t,
                    leo_capacity_kg=excluded.leo_capacity_kg,
                    gto_capacity_kg=excluded.gto_capacity_kg,
                    launch_cost_usd=excluded.launch_cost_usd,
                    maiden_flight=excluded.maiden_flight,
                    total_launches=excluded.total_launches,
                    successful_launches=excluded.successful_launches,
                    failed_launches=excluded.failed_launches,
                    updated_at=CURRENT_TIMESTAMP
                """,
                (
                    r["id"],
                    r.get("name", "Unknown"),
                    r.get("full_name"),
                    family_name,
                    mfr.get("name", "Unknown"),
                    _extract_country(mfr),
                    1 if r.get("active") else 0,
                    1 if r.get("reusable") else 0,
                    r.get("description") or "",
                    _extract_image(r.get("image")),
                    r.get("length"),
                    r.get("diameter"),
                    r.get("launch_mass"),
                    r.get("leo_capacity"),
                    r.get("gto_capacity"),
                    r.get("launch_cost"),
                    r.get("maiden_flight"),
                    r.get("total_launch_count") or 0,
                    r.get("successful_launches") or 0,
                    r.get("failed_launches") or 0,
                ),
            )
    return len(items)


async def sync_launches(client: httpx.AsyncClient, upcoming: bool, limit: int = 30) -> int:
    endpoint = "upcoming" if upcoming else "previous"
    url = f"{BASE_URL}/launches/{endpoint}/"
    params = {"mode": "detailed", "limit": limit}
    resp = await client.get(url, params=params, timeout=30.0)
    resp.raise_for_status()
    items = resp.json().get("results", [])

    with get_connection() as conn:
        for l in items:
            rocket_cfg = (l.get("rocket") or {}).get("configuration") or {}
            status = l.get("status") or {}
            pad = l.get("pad") or {}
            location = pad.get("location") or {}
            mission = l.get("mission") or {}
            orbit = (mission.get("orbit") or {}).get("abbrev") or "N/A"
            agency = (l.get("launch_service_provider") or {}).get("name", "Unknown")

            vid_urls = l.get("vid_urls") or []
            webcast = vid_urls[0].get("url") if vid_urls else None

            conn.execute(
                """
                INSERT INTO launches (
                    id, name, rocket_id, rocket_name, agency, net_date,
                    status_name, status_abbrev, is_upcoming,
                    pad_name, location_name, orbit, mission_description,
                    image_url, webcast_url, updated_at
                ) VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP
                )
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    rocket_id=excluded.rocket_id,
                    rocket_name=excluded.rocket_name,
                    agency=excluded.agency,
                    net_date=excluded.net_date,
                    status_name=excluded.status_name,
                    status_abbrev=excluded.status_abbrev,
                    is_upcoming=excluded.is_upcoming,
                    pad_name=excluded.pad_name,
                    location_name=excluded.location_name,
                    orbit=excluded.orbit,
                    mission_description=excluded.mission_description,
                    image_url=excluded.image_url,
                    webcast_url=excluded.webcast_url,
                    updated_at=CURRENT_TIMESTAMP
                """,
                (
                    l["id"],
                    l.get("name", "Unnamed Mission"),
                    rocket_cfg.get("id"),
                    rocket_cfg.get("full_name") or rocket_cfg.get("name") or "Unknown",
                    agency,
                    l.get("net"),
                    status.get("name", "Unknown"),
                    status.get("abbrev", "TBD"),
                    1 if upcoming else 0,
                    pad.get("name", "Unknown Pad"),
                    location.get("name", "Unknown Location"),
                    orbit,
                    mission.get("description") or "",
                    _extract_image(l.get("image")),
                    webcast,
                ),
            )
    return len(items)


async def run_full_sync() -> dict:
    async with httpx.AsyncClient(headers={"User-Agent": "AIDB-Space-TMA/1.0"}) as client:
        rockets_count = await sync_rockets(client, limit=50)
        upcoming_count = await sync_launches(client, upcoming=True, limit=30)
        previous_count = await sync_launches(client, upcoming=False, limit=30)
    return {
        "rockets": rockets_count,
        "upcoming_launches": upcoming_count,
        "previous_launches": previous_count,
    }

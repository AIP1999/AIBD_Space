from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from database import get_connection, init_db
from sync import run_full_sync

scheduler = AsyncIOScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    try:
        stats = await run_full_sync()
        print(f"[SYNC] Первичная загрузка завершена: {stats}")
    except Exception as e:
        print(f"[SYNC] Ошибка при старте (данные возьмутся из кэша): {e}")

    scheduler.add_job(run_full_sync, "interval", minutes=60, id="ll2_sync")
    scheduler.start()
    yield
    scheduler.shutdown()


app = FastAPI(title="AIDB Space API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/api/launches")
def get_launches(
    type: str = Query("upcoming", pattern="^(upcoming|previous|all)$"),
    search: str | None = None,
    limit: int = Query(30, ge=1, le=100),
):
    query = "SELECT * FROM launches WHERE 1=1"
    params: list = []

    if type == "upcoming":
        query += " AND is_upcoming = 1"
        order = "ORDER BY net_date ASC"
    elif type == "previous":
        query += " AND is_upcoming = 0"
        order = "ORDER BY net_date DESC"
    else:
        order = "ORDER BY net_date DESC"

    if search:
        query += " AND (name LIKE ? OR rocket_name LIKE ? OR agency LIKE ?)"
        like = f"%{search}%"
        params.extend([like, like, like])

    query += f" {order} LIMIT ?"
    params.append(limit)

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/rockets")
def get_rockets(
    search: str | None = None,
    active: bool | None = None,
    reusable: bool | None = None,
):
    query = "SELECT * FROM rockets WHERE 1=1"
    params: list = []

    if search:
        query += " AND (name LIKE ? OR full_name LIKE ? OR manufacturer LIKE ? OR family LIKE ?)"
        like = f"%{search}%"
        params.extend([like, like, like, like])
    if active is not None:
        query += " AND active = ?"
        params.append(1 if active else 0)
    if reusable is not None:
        query += " AND reusable = ?"
        params.append(1 if reusable else 0)

    query += " ORDER BY total_launches DESC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/rockets/{rocket_id}")
def get_rocket_detail(rocket_id: int):
    with get_connection() as conn:
        rocket = conn.execute("SELECT * FROM rockets WHERE id = ?", (rocket_id,)).fetchone()
        if not rocket:
            raise HTTPException(status_code=404, detail="Ракета не найдена")

        launches = conn.execute(
            "SELECT * FROM launches WHERE rocket_id = ? ORDER BY net_date DESC LIMIT 15",
            (rocket_id,),
        ).fetchall()

    result = dict(rocket)
    result["launches"] = [dict(l) for l in launches]
    return result

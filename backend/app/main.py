from uuid import uuid4
from contextlib import asynccontextmanager
from starlette.routing import Route

from fastapi import Depends, FastAPI, HTTPException
from psycopg.errors import UniqueViolation

from .mcp_server import mcp, mcp_http, PathCORSMiddleware
from .commerce_routes import router as commerce_router
from .agent.routes import router as chat_router
from .database import get_db
from .schemas import EvalProfile, Login, Profile, Signup, TokenResponse
from .security import DUMMY_HASH, create_token, get_current_user, hasher, unauthorized

@asynccontextmanager
async def lifespan(app):
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy Genie", version="0.4.0", lifespan=lifespan)
app.add_middleware(PathCORSMiddleware)


app.include_router(commerce_router)
app.include_router(chat_router)


@app.get("/api/health")
def health(conn=Depends(get_db)):
    conn.execute("SELECT 1").fetchone()
    return {"status": "ok", "database": "connected"}


@app.post("/api/auth/signup", status_code=201, response_model=TokenResponse)
def signup(data: Signup, conn=Depends(get_db)):
    try:
        user = conn.execute(
            """INSERT INTO twiggy.users
               (email, password_hash, city, address, diet, allergens, budget, delivery_lat, delivery_lng)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
            (str(data.email).lower(), hasher.hash(data.password), data.city,
             data.address, data.diet, data.allergens, data.budget, data.delivery_lat, data.delivery_lng),
        ).fetchone()
        conn.commit()
    except UniqueViolation:
        conn.rollback()
        raise HTTPException(409, "Email already registered")
    return {"token": create_token(user["id"])}


@app.post("/api/auth/login", response_model=TokenResponse)
def login(data: Login, conn=Depends(get_db)):
    user = conn.execute(
        """SELECT id, password_hash FROM twiggy.users
           WHERE email = %s AND NOT is_eval_user""", (str(data.email).lower(),)
    ).fetchone()
    # Always run a password verification, even for nonexistent accounts.
    valid = hasher.verify(data.password, user["password_hash"] if user else DUMMY_HASH)
    if user is None or not valid:
        raise unauthorized()
    return {"token": create_token(user["id"])}


@app.get("/api/profile")
def profile(user=Depends(get_current_user)):
    return user


@app.put("/api/profile")
def update_profile(data: Profile, user=Depends(get_current_user), conn=Depends(get_db)):
    # Lock the same user row used by commerce transactions. Old clients may
    # omit coordinates; preserve them only when city/address are unchanged.
    current = conn.execute(
        "SELECT city,address,delivery_lat,delivery_lng FROM twiggy.users WHERE id=%s FOR UPDATE",
        (user["id"],),
    ).fetchone()
    if {"delivery_lat", "delivery_lng"} & data.model_fields_set:
        lat, lng = data.delivery_lat, data.delivery_lng
    elif current["city"] == data.city and current["address"] == data.address:
        lat, lng = current["delivery_lat"], current["delivery_lng"]
    else:
        lat, lng = None, None
    updated = conn.execute(
        """UPDATE twiggy.users
           SET city=%s, address=%s, diet=%s, allergens=%s, budget=%s,
               delivery_lat=%s, delivery_lng=%s
           WHERE id=%s
           RETURNING id,email,city,address,diet,allergens,budget,delivery_lat,delivery_lng""",
        (data.city, data.address, data.diet, data.allergens, data.budget, lat,lng,user["id"]),
    ).fetchone()
    conn.commit()
    return updated


@app.post("/api/eval/token", response_model=TokenResponse)
def eval_token(data: EvalProfile, conn=Depends(get_db)):
    # The required public contract creates a new isolated, passwordless test user.
    # Never let callers choose an existing user's email or ID.
    user = conn.execute(
        """INSERT INTO twiggy.users (email,city,diet,allergens,budget,is_eval_user)
           VALUES (%s,%s,%s,%s,%s,TRUE) RETURNING id""",
        (f"eval-{uuid4()}@example.invalid", data.city, data.diet, data.allergens, data.budget),
    ).fetchone()
    conn.commit()
    return {"token": create_token(user["id"])}


# Exact ASGI route: the SDK receives /mcp unchanged, with no doubled path or redirect.
app.router.routes.append(Route("/mcp", endpoint=mcp_http, methods=["GET", "POST", "DELETE"]))

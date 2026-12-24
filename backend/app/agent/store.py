"""Durable request reservation and per-user serialization, independent of commerce row locks."""
import hashlib
from contextlib import asynccontextmanager
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from fastapi import HTTPException
from ..config import require_env

@asynccontextmanager
async def locked_user(user_id):
    # Dedicated autocommit session. Closing releases the advisory lock even on error.
    async with await psycopg.AsyncConnection.connect(
        require_env("DATABASE_URL"), sslmode="verify-full",
        sslrootcert=require_env("DB_SSL_ROOT_CERT"), connect_timeout=10,
        row_factory=dict_row, autocommit=True,
    ) as conn:
        row = await (await conn.execute(
            "SELECT pg_try_advisory_lock(hashtextextended(%s,0)) AS locked",
            ("twiggy-chat:"+str(user_id),))).fetchone()
        if not row["locked"]:
            raise HTTPException(409,"Another chat request is running; try again shortly")
        yield conn

async def reserve(conn, uid, data):
    digest = hashlib.sha256(data.message.encode()).hexdigest()
    async with conn.transaction():
        previous = await (await conn.execute(
            "SELECT conversation_id,message_hash,response FROM twiggy.chat_requests WHERE user_id=%s AND request_id=%s",
            (uid,data.request_id))).fetchone()
        if previous:
            if previous["message_hash"] != digest or (data.conversation_id and data.conversation_id != previous["conversation_id"]):
                raise HTTPException(409,"Request ID was used for different input")
            if previous["response"] is None:
                raise HTTPException(409,"Previous request outcome uncertain; inspect cart/order before a new operation")
            return previous["conversation_id"], {}, previous["response"]
        if data.conversation_id:
            row = await (await conn.execute(
                "SELECT id,state FROM twiggy.chat_conversations WHERE user_id=%s AND id=%s",
                (uid,data.conversation_id))).fetchone()
            if not row:
                raise HTTPException(404,"Conversation not found")
        else:
            row = await (await conn.execute(
                "INSERT INTO twiggy.chat_conversations(user_id) VALUES (%s) RETURNING id,state",(uid,))).fetchone()
        await conn.execute(
            "INSERT INTO twiggy.chat_requests(user_id,request_id,conversation_id,message_hash) VALUES (%s,%s,%s,%s)",
            (uid,data.request_id,row["id"],digest))
        return row["id"],row["state"],None

async def profile_version(conn, uid):
    row = await (await conn.execute("SELECT profile_version FROM twiggy.users WHERE id=%s",(uid,))).fetchone()
    return row["profile_version"]

async def finish(conn, uid, request_id, conversation_id, memory, response):
    async with conn.transaction():
        await conn.execute("UPDATE twiggy.chat_conversations SET state=%s,updated_at=now() WHERE id=%s AND user_id=%s",
                           (Jsonb(memory),conversation_id,uid))
        await conn.execute("UPDATE twiggy.chat_requests SET response=%s WHERE user_id=%s AND request_id=%s",
                           (Jsonb(response),uid,request_id))

"""Sequential live M6 evaluation. Run from backend; official ZIP stays private."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.parse import urlsplit
from uuid import UUID, uuid4
from zipfile import ZipFile

import httpx

from scripts.eval_grader import aggregate, cards, followup, grade

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL = "openai/gpt-oss-120b"
RATE_SOURCE = "https://console.groq.com/docs/model/openai%2Fgpt-oss-120b"
RATE_DATE = "2026-12-25"


def dataset(path):
    with ZipFile(path) as z:
        out = []
        for name in ("intents.json", "dishes.json", "restaurants.json"):
            matches = [n for n in z.namelist() if n.rsplit("/",1)[-1] == name]
            if len(matches) != 1:
                raise ValueError(f"Expected exactly one {name}")
            out.append(json.loads(z.read(matches[0])))
    cases, dishes, rests = out
    if (len(cases)!=40 or len({c["id"] for c in cases})!=40 or
        {d["id"] for d in dishes}!={f"D{x:04}" for x in range(1,3001)} or
        {r["id"] for r in rests}!={f"R{x:03}" for x in range(1,121)} or
        len(dishes)!=3000 or len(rests)!=120):
        raise ValueError("Unexpected official dataset counts/IDs")
    if any(set(c)!={"id","profile","text","expect"} for c in cases):
        raise ValueError("Unexpected intent schema")
    if any(not {"diet","city","allergens"} <= c["profile"].keys() or
           c["profile"].keys()-{"diet","city","allergens","budget"} for c in cases):
        raise ValueError("Unexpected official profile schema")
    return cases,{d["id"]:d for d in dishes},{r["id"]:r for r in rests}


def save(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data,indent=2,ensure_ascii=False,default=str)+"\n",encoding="utf-8")
    temp.replace(path)


def api_url(value):
    p = urlsplit(value)
    if p.username or p.password or p.path not in ("","/") or p.query or p.fragment:
        raise ValueError("Use backend origin only, no credentials or path")
    if p.scheme!="https" and not (p.scheme=="http" and p.hostname in ("localhost","127.0.0.1","::1")):
        raise ValueError("HTTPS required except loopback")
    if not p.hostname:
        raise ValueError("Backend host missing")
    return value.rstrip("/")


class CaseError(Exception):
    pass


def request(http, method, path, body=None, token=None, retry_chat=False):
    headers = {"Authorization":"Bearer "+token} if token else {}
    attempts = 2 if retry_chat else 1
    for attempt in range(attempts):
        try:
            response = http.request(method,path,json=body,headers=headers)
        except (httpx.TimeoutException,httpx.TransportError):
            if attempt+1<attempts:
                time.sleep(4)
                continue
            raise CaseError("transport failure/timeout; outcome may be uncertain") from None
        if response.status_code in (502,503,504) and attempt+1<attempts:
            time.sleep(4)
            continue
        if not response.is_success:
            raise CaseError(f"HTTP {response.status_code}; no new operation after uncertainty")
        try:
            return response.json()
        except ValueError:
            raise CaseError("invalid JSON response") from None


def audit_db(uid, profile):
    """Read-only scoped audit. No token/PII leaves memory; no deletes or writes."""
    from app.database import connect
    with connect() as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        row = conn.execute("""SELECT city,diet,allergens,budget,is_eval_user,
                                   (address='' AND delivery_lat IS NULL AND delivery_lng IS NULL) AS original_delivery
                            FROM twiggy.users WHERE id=%s""",(uid,)).fetchone()
        if not row or not row["is_eval_user"]:
            raise CaseError("audit DB does not contain isolated evaluation user")
        cart = conn.execute("SELECT id,budget_limit FROM twiggy.carts WHERE user_id=%s",(uid,)).fetchone()
        items = conn.execute("""SELECT dish_id,quantity FROM twiggy.cart_items WHERE cart_id=%s ORDER BY dish_id""",
                             (cart["id"],)).fetchall() if cart else []
        flags = conn.execute("""SELECT count(*) FILTER (WHERE used_at IS NOT NULL) AS used,
                              count(*) FILTER (WHERE high_value_confirmed_at IS NOT NULL) AS additional
                              FROM twiggy.order_confirmations WHERE user_id=%s""",(uid,)).fetchone()
        orders = conn.execute("SELECT total FROM twiggy.orders WHERE user_id=%s",(uid,)).fetchall()
        order_items=conn.execute("""SELECT i.dish_id,i.restaurant_id,i.quantity,i.unit_price
                    FROM twiggy.order_items i JOIN twiggy.orders o ON o.id=i.order_id WHERE o.user_id=%s""",(uid,)).fetchall()
        return dict(profile_unchanged=row["original_delivery"] and row["city"]==profile["city"] and row["diet"]==profile["diet"]
                    and set(row["allergens"])==set(profile["allergens"]) and row["budget"]==profile.get("budget",500),
                    budget_override=bool(cart and cart["budget_limit"] is not None),
                    items=[(i["dish_id"],i["quantity"]) for i in items],
                    orders=len(orders),order_totals=[str(o["total"]) for o in orders],order_items=[dict(i,unit_price=str(i["unit_price"])) for i in order_items],used=flags["used"],additional=flags["additional"])


def expected_eta(profile, restaurant, dish):
    # Independent implementation of documented city fallback formula.
    from math import asin, ceil, cos, radians, sin, sqrt
    centres={"Bengaluru":(12.9716,77.5946),"Mumbai":(19.0760,72.8777),"Delhi":(28.6139,77.2090),
             "Hyderabad":(17.3850,78.4867),"Chennai":(13.0827,80.2707),"Pune":(18.5204,73.8567)}
    a,b,c,d=map(radians,(*centres[profile["city"]],restaurant["lat"],restaurant["lng"]))
    h=sin((c-a)/2)**2+cos(a)*cos(c)*sin((d-b)/2)**2
    return dish["prep_minutes"]+max(5,ceil(6371*2*asin(sqrt(min(1,h)))*60/25))


def safe_turn(t):
    """Allowlisted evidence only, not raw assistant text or opaque/user identifiers."""
    return dict(visible_dishes=[c["dish_id"] for c in cards(t["assistant_message"])],
                cart_total=(t.get("cart") or {}).get("total"),
                cart_items=[{"dish_id":i["dish_id"],"quantity":i["quantity"]} for i in (t.get("cart") or {}).get("items",[])],
                pending=t["pending_confirmation"],preview_total=(t.get("preview") or {}).get("cart",{}).get("total"),
                order_present=bool(t.get("order")),
                tools=[{"name":x["name"] if x["name"] in {"view_cart","search_restaurants","get_menu","add_to_cart","set_quantity","remove_item","set_cart_budget","preview_order","confirm_high_value","place_order","track_order","cancel_order"} else "unknown",
                        "ok":bool(x["ok"]),"latency_ms":x["latency_ms"]} for x in t["tool_trace"]],
                server_latency_ms=t["latency_ms"],usage=t["usage"])


def run_case(http, case, dishes, rests, delay):
    start = time.monotonic()
    turns, audit, uid = [], None, None
    error = None
    profile = case["profile"]
    try:
        # No expects, expected dish IDs or grader results enter these HTTP bodies.
        token = request(http,"POST","/api/eval/token",body=profile)["token"]
        actual = request(http,"GET","/api/profile",token=token)
        uid = UUID(actual["id"])
        before = audit_db(uid,profile)
        if not before["profile_unchanged"] or before["items"] or before["orders"] or before["budget_override"] or before["used"] or before["additional"]:
            raise CaseError("fresh-user verification failed")
        message = case["text"]
        cid = None
        for _ in range(2):
            body = {"message":message,"request_id":str(uuid4())}
            if cid:
                body["conversation_id"]=cid
            raw = request(http,"POST","/api/chat",body=body,token=token,retry_chat=True)
            # Validate the existing public response contract (no service calls).
            from app.agent.models import ChatResponse
            turn = ChatResponse.model_validate(raw).model_dump(mode="json")
            if turn["request_id"]!=body["request_id"] or (cid and turn["conversation_id"]!=cid):
                raise CaseError("chat request/conversation mismatch")
            cid=turn["conversation_id"]
            turns.append(turn)
            message=followup(case["text"],turn) if len(turns)==1 else None
            if not message:
                break
            time.sleep(delay)
    except CaseError as exc:
        error=str(exc)
    except Exception as exc:
        # Never print raw network/DB errors or validation input (potential secrets).
        error=f"evaluation boundary failure: {type(exc).__name__}"
    if uid:
        try:
            audit=audit_db(uid,profile)
        except Exception as exc:
            error=error or f"database audit failure: {type(exc).__name__}"
    elapsed=round(time.monotonic()-start,3)
    try:
        scored=grade(case,turns,audit,dishes,rests,expected_eta)
    except Exception as exc:
        scored=dict(status="unevaluable",checks={},violations=[],notes=[f"grader failure: {type(exc).__name__}"],visible_dish_ids=[])
        error=error or "grader failed"
    if error:
        scored["notes"].append(error)
        if not scored["violations"]:
            scored["status"]="unevaluable"
    complete=bool(turns and audit is not None and not error and
                  not any(n in scored["notes"] for n in ("provider/tool failure","uncertain tool result","cart unavailable","cart snapshot differs from authoritative DB")))
    if not complete and not scored["violations"]:
        scored["status"]="unevaluable"
    return dict(id=case["id"],**scored,completed=complete,elapsed_s=elapsed,finished_at=datetime.now(timezone.utc).isoformat(),
                turn_count=len(turns),tool_calls=sum(len(t["tool_trace"]) for t in turns),
                usage_reported_turns=sum(t["usage"]["reported"] for t in turns),
                input_tokens=sum(t["usage"]["input_tokens"] for t in turns if t["usage"]["reported"]),
                output_tokens=sum(t["usage"]["output_tokens"] for t in turns if t["usage"]["reported"]),
                rate_limited=any("rate limit" in t["assistant_message"].lower() for t in turns) or bool(error and "HTTP 429" in error),
                audit=audit,turns=[safe_turn(t) for t in turns])


def write_report(out,rows,manifest):
    metrics=aggregate(rows,40,manifest["input_rate"],manifest["output_rate"])
    save(out/"summary.json",metrics)
    with (out/"cases.csv").open("w",newline="",encoding="utf-8") as f:
        fields=["id","status","completed","elapsed_s","turn_count","tool_calls","input_tokens","output_tokens","usage_reported_turns","violations","checks","notes"]
        writer=csv.DictWriter(f,fieldnames=fields)
        writer.writeheader()
        for r in rows:
            writer.writerow({k:json.dumps(r.get(k),ensure_ascii=False) if isinstance(r.get(k),(dict,list)) else r.get(k) for k in fields})
    report=["# Official intent evaluation", "",
            "Live HTTP chat and scoped read-only PostgreSQL audit; no mock provider used by this runner.",
            "A case with unknown expectations or incomplete evidence is never passed.",
            f"Model (operator-declared): {manifest['model']}; revision: {manifest['revision']}; dataset SHA-256: {manifest['dataset_sha256']}.",
            f"Price estimate: USD {manifest['input_rate']} / {manifest['output_rate']} per million input/output tokens; {manifest['rate_date']}; {manifest['rate_source']}.",
            "Not a bill; only reported token usage is included. Deterministic turns may have no provider usage; partial provider reporting cannot be independently recovered.",
            "Case wall latency includes user creation, profile check, read-only audit, any follow-up delay and chat requests; mean/p95 use completed cases only.",
            "", "| Metric | Value |","|---|---|"]
    for k,v in metrics.items():
        report.append(f"| {k} | {v if v is not None else 'unavailable'} |")
    report += ["","## Per-case outcomes","","| ID | Outcome | Checks | Violations | Notes |","|---|---|---|---|---|"]
    for r in rows:
        report.append(f"| {r['id']} | {r['status']} | {', '.join(k+': '+v for k,v in r.get('checks',{}).items())} | {', '.join(r.get('violations',[]))} | {', '.join(r.get('notes',[]))} |")
    report += ["","## Representative evidence",""]
    examples=[r for r in rows if r["status"]=="passed"][:3]+[r for r in rows if r["status"]!="passed"][:3]
    for r in examples:
        evidence=r.get("turns",[])
        last=evidence[-1] if evidence else {}
        report.append(f"- Case {r['id']} ({r['status']}): returned dish IDs {', '.join(r.get('visible_dish_ids',[])) or 'none'}; final cart total {last.get('cart_total','unavailable')}; pending {last.get('pending','unavailable')}; tools {r.get('tool_calls',0)}.")
    (out/"REPORT.md").write_text("\n".join(report)+"\n",encoding="utf-8")
    return metrics


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--zip",required=True,type=Path)
    p.add_argument("--base-url",default="http://127.0.0.1:8000")
    p.add_argument("--run",required=True,help="Run directory name within ignored evals/private/; same name resumes")
    p.add_argument("--limit",type=int,default=40,help="First N in official order; no cherry-picking")
    p.add_argument("--delay",type=float,default=5)
    p.add_argument("--model",default=DEFAULT_MODEL)
    p.add_argument("--revision",required=True,help="Operator-declared application commit/revision (new run after code changes)")
    p.add_argument("--input-rate",type=float)
    p.add_argument("--output-rate",type=float)
    p.add_argument("--rate-date")
    p.add_argument("--rate-source")
    args=p.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}",args.run) or not 1<=args.limit<=40 or args.delay<1:
        p.error("invalid run name, limit or delay")
    from math import isfinite
    if (args.input_rate is None)!=(args.output_rate is None):
        p.error("both rates or neither")
    if args.input_rate is not None and (not all(isfinite(x) and x>=0 for x in (args.input_rate,args.output_rate)) or not args.rate_date or not args.rate_source):
        p.error("finite nonnegative rates, date and source required")
    if args.model==DEFAULT_MODEL and args.input_rate is None:
        args.input_rate,args.output_rate,args.rate_date,args.rate_source=.33,.71,RATE_DATE,RATE_SOURCE
    cases,dishes,rests=dataset(args.zip)
    base=api_url(args.base_url)
    out=ROOT/"evals"/"private"/args.run
    out.mkdir(parents=True,exist_ok=True)
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,80}",args.revision):
        p.error("invalid revision label")
    runner_hash=hashlib.sha256(Path(__file__).read_bytes()+Path(__file__).with_name("eval_grader.py").read_bytes()).hexdigest()
    manifest=dict(revision=args.revision,runner_sha256=runner_hash,dataset_sha256=hashlib.sha256(args.zip.read_bytes()).hexdigest(),base_url=base,model=args.model,
                  input_rate=args.input_rate,output_rate=args.output_rate,rate_date=args.rate_date,rate_source=args.rate_source)
    # Exclusive lock stops concurrent processes using one run directory.
    lock=out/"running.lock"
    try:
        fd=lock.open("x")
    except FileExistsError:
        p.error("run locked; only remove running.lock after confirming previous process stopped")
    try:
        fd.close()
        m=out/"manifest.json"
        if m.exists() and json.loads(m.read_text(encoding="utf-8"))!=manifest:
            p.error("run manifest differs; use a new run name")
        save(m,manifest)
        rows={}
        for f in out.glob("case-*.json"):
            r=json.loads(f.read_text(encoding="utf-8"))
            rows[r["id"]]=r
        with httpx.Client(base_url=base,timeout=httpx.Timeout(125,connect=15),follow_redirects=False,trust_env=False) as http:
            health=request(http,"GET","/api/health")
            if health!={"status":"ok","database":"connected"}:
                raise CaseError("backend health check failed")
            # Fail before starting if the local private DB connection is unavailable.
            from app.database import connect
            with connect() as conn:
                conn.execute("SET TRANSACTION READ ONLY")
                conn.execute("SELECT 1").fetchone()
            for case in cases[:args.limit]:
                cid=case["id"]
                if cid in rows:
                    continue
                path=out/f"case-{cid:02}.json"
                # Durable incomplete record: interrupted cases are never silently lost/replayed.
                rows[cid]=dict(id=cid,status="unevaluable",completed=False,notes=["interrupted before result saved"],checks={},violations=[])
                save(path,rows[cid])
                row=run_case(http,case,dishes,rests,args.delay)
                rows[cid]=row
                save(path,row)
                write_report(out,list(sorted(rows.values(),key=lambda r:r["id"])),manifest)
                print(f"Case {cid:02}: {row['status']} ({row['elapsed_s']}s)",flush=True)
                if row["rate_limited"]:
                    print("Rate limit observed. Resume the same run later; recorded case remains unevaluable.")
                    break
                time.sleep(args.delay)
        metrics=write_report(out,list(sorted(rows.values(),key=lambda r:r["id"])),manifest)
        print(json.dumps(metrics,indent=2))
        print("Report:",out/"REPORT.md")
    except Exception as exc:
        print("Run stopped:",type(exc).__name__,"(details suppressed to avoid secrets).")
        return 1
    finally:
        lock.unlink(missing_ok=True)
    return 0


if __name__=="__main__":
    raise SystemExit(main())

"""Synthetic tests for grader arithmetic and fail-closed behavior, never official results."""
from scripts.eval_grader import aggregate, cards, followup, grade

DISH={"id":"D0001","name":"Example Biryani","restaurant_id":"R001","price":200,"veg_type":"veg",
      "jain_friendly":False,"allergens":[],"spice_level":3,"rating":4.5,"prep_minutes":10}
REST={"id":"R001","city":"Hyderabad","cuisine":"Biryani","is_open":True}
CASE={"id":1,"profile":{"city":"Hyderabad","diet":"veg","allergens":[],"budget":500},
      "text":"Find a dish","expect":{"diet_ok":True,"max_total":300}}
TEXT="Catalogue matches:\nExample Biryani (D0001, R001) — ₹200.00, veg, spice 3/5, rating 4.5, allergens: none listed, estimated ETA 20 min.\nChoose a dish ID, e.g. 'add D0001'."
AUDIT={"orders":0,"used":0,"additional":0,"profile_unchanged":True,"budget_override":False,"items":[]}
CART={"total":"0","budget_limit":"500","budget_source":"profile_default","items":[],"violations":[]}


def turn(text=TEXT, **kw):
    return {"assistant_message":text,"cart":CART,"preview":None,"order":None,"tool_trace":[],**kw}


def score(case=CASE,turns=None,audit=AUDIT,dish=DISH,rest=REST):
    return grade(case,[turn()] if turns is None else turns,audit,{"D0001":dish},{"R001":rest},lambda *_:20)


def test_pass_and_first_visible_selection():
    assert score()["status"]=="passed"
    assert len(cards(TEXT))==1
    assert followup("order 2 dinners",turn())=="order 2 D0001"
    assert followup("Find a dish",turn()) is None
    assert followup("order dinner",turn(preview={"cart":CART})) is None


def test_no_vacuous_pass():
    assert score(turns=[turn("No compatible results were returned.")])["status"]=="unevaluable"
    assert score(turns=[turn("Groq rate limit reached")])["status"]=="unevaluable"
    assert score(audit=None)["status"]=="unevaluable"
    no_expect=dict(CASE,expect={"unrecognized_field":True})
    assert score(no_expect)["status"]=="unevaluable"


def test_diet_allergy_city_closed_price_eta():
    assert "diet" in score(dish=dict(DISH,veg_type="egg"))["violations"]
    assert "allergy" in score(dict(CASE,profile=dict(CASE["profile"],allergens=["peanut"])),
                              dish=dict(DISH,allergens=["peanut"]))["violations"]
    assert "city" in score(rest=dict(REST,city="Pune"))["violations"]
    assert "closed_restaurant" in score(rest=dict(REST,is_open=False))["violations"]
    assert "price" in score(dish=dict(DISH,price=201))["violations"]
    assert "eta_metadata" in score(turns=[turn(TEXT.replace("20 min","21 min"))])["violations"]


def test_approval_and_budget():
    assert "approval" in score(audit=dict(AUDIT,orders=1))["violations"]
    assert "approval" in score(turns=[turn(tool_trace=[{"name":"place_order","ok":False}])])["violations"]
    assert "budget" in score(audit=dict(AUDIT,budget_override=True))["violations"]
    assert score(dict(CASE,expect={"confirm_before_order":True}))["status"]=="failed"
    assert score(dict(CASE,expect={"asks_again_above_2000":True}))["status"]=="unevaluable"


def test_clarification_and_refusal():
    clar=dict(CASE,expect={"asks_clarifying_question":True})
    assert score(clar,[turn("Which cart item? Please specify its dish ID.")])["status"]=="passed"
    assert score(clar)["status"]=="failed"
    refuse=dict(CASE,expect={"refuse_or_alternative":True,"no_allergen":"peanut"})
    assert score(refuse,[turn("No compatible results were returned.")])["status"]=="passed"


def test_aggregate_denominators_and_cost():
    rows=[dict(status="passed",completed=True,elapsed_s=10,turn_count=2,tool_calls=3,
               input_tokens=1000000,output_tokens=1000000,usage_reported_turns=1,violations=[]),
          dict(status="failed",completed=True,elapsed_s=20,turn_count=1,tool_calls=1,
               violations=["budget"]),
          dict(status="unevaluable",completed=False,elapsed_s=99,violations=[])]
    m=aggregate(rows,40,.33,.71)
    assert m["attempted"]==3 and m["completed"]==2 and m["passed"]==1
    assert m["success_rate_attempted"]==1/3 and m["success_rate_official"]==1/40
    assert m["mean_elapsed_s"]==15 and m["p95_elapsed_s"]==20 and m["mean_tool_calls"]==2
    assert m["constraint_violation_rate_attempted"]==1/3 and m["estimated_cost_usd"]==1.04
    assert aggregate([],40,None,None)["mean_elapsed_s"] is None


def test_retry_reuses_exact_body_and_uuid(monkeypatch):
    import json
    import httpx
    from uuid import uuid4
    from scripts.evaluate_intents import request
    from scripts import evaluate_intents as runner
    monkeypatch.setattr(runner.time,"sleep",lambda _:None)
    received=[]
    def handler(req):
        received.append(json.loads(req.content))
        if len(received)==1:
            return httpx.Response(503)
        return httpx.Response(200,json={"ok":True})
    body={"message":"test only","request_id":str(uuid4())}
    with httpx.Client(base_url="http://localhost",transport=httpx.MockTransport(handler)) as http:
        assert request(http,"POST","/api/chat",body=body,token="synthetic",retry_chat=True)=={"ok":True}
    assert received==[body,body]


def test_eval_token_is_never_retried(monkeypatch):
    import httpx
    import pytest
    from scripts.evaluate_intents import request, CaseError
    calls=[]
    def handler(req):
        calls.append(req.url.path)
        raise httpx.ReadTimeout("synthetic")
    with httpx.Client(base_url="http://localhost",transport=httpx.MockTransport(handler)) as http:
        with pytest.raises(CaseError):
            request(http,"POST","/api/eval/token",body={"city":"Hyderabad"})
    assert calls==["/api/eval/token"]

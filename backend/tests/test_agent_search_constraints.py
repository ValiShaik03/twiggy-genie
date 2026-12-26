"""General search regressions; synthetic gateway/model, not official evaluation."""
import asyncio
from decimal import Decimal
import pytest
from test_agent import Fake, Model, dish
from app.agent.graph import run_turn

def turn(g,m,text,allergens=(),model=None,version=0):
    return asyncio.run(run_turn(text,text,m,version,g,model or Model(),profile_allergens=list(allergens)))

def test_saved_allergy_allows_search_but_filters_conflicting_choices():
    g=Fake()
    g.dishes=[dish("D0001","100","Safe meal")|{"allergens":[]},
              dish("D0002","100","Other meal")|{"allergens":["dairy"]}]
    r=turn(g,{},"a meal without dairy under 200",["dairy"],Model(args={"q":"dairy","cuisine":"Biryani"}))
    assert "D0001" in r["response"] and "D0002" not in r["response"]
    assert g.calls[-1][1]["max_price"]=="200"
    assert "q" not in g.calls[-1][1] and "cuisine" not in g.calls[-1][1]

@pytest.mark.parametrize("message,allergens",[
    ("find food without almond",["dairy"]),
    ("find food without dairy",[]),
    ("find food without dairy and cashews",["dairy"]),
    ("find food without dairy, cashews",["dairy"]),
])
def test_unknown_or_unsaved_allergies_stop_before_search(message,allergens):
    g=Fake()
    r=turn(g,{},message,allergens)
    assert "profile first" in r["response"]
    assert [n for n,_ in g.calls]==["view_cart"]

def test_generic_ambiguous_request_has_no_search_or_cart_write():
    g=Fake()
    r=turn(g,{},"recommend something tasty")
    assert "Which cuisine" in r["response"] and [n for n,_ in g.calls]==["view_cart"]

def test_portion_search_uses_remaining_budget_and_named_dish():
    g=Fake();m={}
    g.dishes=[dish("D0001","300","Mushroom Rice"),dish("D0002","200","Mushroom Rice"),
              dish("D0003","100","Tomato Soup")]
    r=turn(g,m,"mushroom rice for two",model=Model(args={"q":"rice"}))
    assert "D0002" in r["response"] and "D0001" not in r["response"] and "D0003" not in r["response"]
    assert g.calls[-1][1]["q"]=="mushroom rice" and Decimal(g.calls[-1][1]["max_price"])==250
    r=turn(g,m,"order 2 D0002")
    assert r["memory"]["pending"]["stage"]=="first" and r["order"] is None
    assert r["cart"]["total"]=="400.00"

def test_eta_and_explicit_allergy_applied_to_broad_search():
    g=Fake()
    g.dishes=[dish("D0001","100","Quick meal")|{"allergens":[],"eta_minutes":20},
              dish("D0002","100","Slow meal")|{"allergens":[],"eta_minutes":50}]
    r=turn(g,{},"order something spicy under 250 that arrives in 25 minutes, no peanuts, I am vegetarian",["peanut"],Model(args={"q":"peanuts"}))
    assert "D0001" in r["response"] and "D0002" not in r["response"]
    assert g.calls[-1][1]["max_eta_minutes"]==25 and g.calls[-1][1]["min_spice"]==3
    assert g.calls[-1][1]["diet"]=="veg"

def test_dessert_category_not_invalid_dish_query():
    g=Fake()
    turn(g,{},"show me desserts below 200",model=Model(args={"q":"dessert"}))
    assert g.calls[-1][1]["cuisine"]=="Desserts" and "q" not in g.calls[-1][1]

def test_stale_search_options_require_research_after_profile_change():
    g=Fake();m={}
    turn(g,m,"find biryani",version=1)
    r=turn(g,m,"add D0076",version=2)
    assert "profile changed" in r["response"] and not g.cart["items"]

def test_eta_is_not_treated_as_money():
    g=Fake()
    g.dishes=[dish("D0001","100","Quick meal")|{"eta_minutes":20}]
    r=turn(g,{},"find a meal within 25 minutes",model=Model(args={"q":"meal"}))
    assert "D0001" in r["response"]
    assert g.calls[-1][1]["max_eta_minutes"]==25 and "max_price" not in g.calls[-1][1]

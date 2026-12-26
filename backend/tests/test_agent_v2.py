"""Synthetic, generic regressions. No official intent data or expected outputs."""
import asyncio
from test_agent import Fake, Model, dish
from app.agent.graph import run_turn
from app.agent.llm import ModelFailure


class NoTools:
    async def choose(self, messages, tools):
        return {"content": "Please clarify."}, {"prompt_tokens": 20, "completion_tokens": 4}


def turn(g, text, model=None, memory=None, allergens=()):
    return asyncio.run(run_turn(text, text, {} if memory is None else memory, 0,
                                g, model or NoTools(), profile_allergens=list(allergens)))


def test_compiled_diet_search_even_when_model_returns_no_tool():
    g=Fake()
    g.dishes=[
        dish("D0001","100","Rice and vegetables")|{"jain_friendly":True,"allergens":[]},
        dish("D0002","100","Wheat bread")|{"jain_friendly":True,"allergens":["gluten"]},
        dish("D0003","100","Onion rice")|{"allergens":[]},
    ]
    r=turn(g,"show me jain meals, gluten free",allergens=["gluten"])
    assert [n for n,_ in g.calls]==["view_cart","search_restaurants"]
    assert g.calls[-1][1]["diet"]=="jain"
    assert "D0001" in r["response"] and "D0002" not in r["response"] and "D0003" not in r["response"]
    assert r["usage"]["reported"] and not g.cart["items"] and not r["order"]


def test_compiled_no_tool_keeps_price_and_dish_filters():
    g=Fake()
    g.dishes=[dish("D0001","100","Tomato Soup"),dish("D0002","200","Tomato Soup"),dish("D0003","100","Rice")]
    r=turn(g,"show me tomato soup under 150")
    assert "D0001" in r["response"] and "D0002" not in r["response"] and "D0003" not in r["response"]
    assert g.calls[-1][1]["max_price"]=="150"


def test_unknown_allergy_and_model_failure_do_not_trigger_fallback():
    g=Fake()
    r=turn(g,"find a meal without cashew")
    assert "profile first" in r["response"] and len(g.calls)==1
    g=Fake()
    r=turn(g,"find a meal",Model("429"))
    assert "rate limit" in r["response"] and len(g.calls)==1


def test_unauthorized_model_call_is_not_replaced_by_fallback():
    g=Fake()
    r=turn(g,"find a meal",Model("place_order"))
    assert "unauthorized" in r["response"] and len(g.calls)==1 and not g.order


def test_empty_compiled_search_does_not_invent_choices_or_repeat():
    g=Fake();g.dishes=[]
    r=turn(g,"find a meal")
    assert "No compatible" in r["response"]
    assert [n for n,_ in g.calls]==["view_cart","search_restaurants"]


def test_unaffordable_portions_offer_clarification_without_mutation():
    g=Fake();g.dishes=[dish("D0001","300","Mushroom Rice")]
    r=turn(g,"mushroom rice for two",Model())
    assert "2 portions" in r["response"] and "₹500.00" in r["response"] and "smaller quantity" in r["response"]
    assert not g.cart["items"] and not r["order"] and not r["memory"].get("pending")
    assert {n for n,_ in g.calls}=={"view_cart","search_restaurants"}


class Restaurants(Fake):
    async def call(self,name,args):
        if name=="search_restaurants":
            self.calls.append((name,args))
            return {"results":[
                {"name":"North Cafe 12","sample_dishes":[dish("D0001","100","Rice")]},
                {"name":"North Cafe 123","sample_dishes":[dish("D0002","100","Soup")]},
            ]}
        return await super().call(name,args)


def test_named_restaurant_does_not_broaden_or_select_old_dish():
    g=Restaurants()
    m={"choices":[dish("D0008","100","Cafe Special")],"choices_version":0}
    r=turn(g,"order from North Cafe 12, recommend something",memory=m)
    assert "D0001" in r["response"] and "D0002" not in r["response"]
    assert g.calls[-1][1]["q"]=="north cafe 12"
    assert not g.cart["items"] and not r["order"]


def test_missing_named_restaurant_reports_no_match():
    g=Restaurants()
    r=turn(g,"order from South Cafe 42",Model(args={"q":"north cafe"}))
    assert "that named restaurant" in r["response"] and "D0001" not in r["response"]
    assert {n for n,_ in g.calls}=={"view_cart","search_restaurants"}

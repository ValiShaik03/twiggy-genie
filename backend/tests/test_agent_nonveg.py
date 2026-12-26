"""Focused synthetic regressions for explicit meat-only search; not official evaluation."""
import pytest
from test_agent import Fake, Model, dish
from test_agent_v2 import NoTools, turn


def mixed_catalogue():
    g=Fake()
    g.dishes=[
        dish("D0001","200","Chicken Biryani")|{"veg_type":"nonveg","allergens":[]},
        dish("D0002","200","Vegetable Biryani")|{"allergens":[]},
        dish("D0003","180","Egg Biryani")|{"veg_type":"egg","allergens":["egg"]},
        dish("D0004","300","Mutton Biryani")|{"veg_type":"nonveg","allergens":[]},
        dish("D0005","200","Prawn Rice")|{"veg_type":"nonveg","allergens":[]},
        dish("D0006","220","Chicken Biryani")|{"veg_type":"nonveg","allergens":["peanut"]},
    ]
    return g


@pytest.mark.parametrize("spelling",["non-vegetarian","non vegetarian","nonvegetarian","non-veg","non veg","nonveg"])
def test_explicit_nonveg_dish_search(spelling):
    g=mixed_catalogue()
    # Fake tool intentionally ignores veg_type; graph must still filter results.
    r=turn(g,f"find {spelling} biryani under 250",Model(args={"diet":"veg","veg_type":"veg"}))
    assert [d["dish_id"] for d in r["memory"]["choices"]]==["D0001","D0006"]
    assert g.calls[-1][1]["veg_type"]=="nonveg"
    assert g.calls[-1][1]["q"]=="biryani"
    assert g.calls[-1][1]["max_price"]=="250"
    assert not g.cart["items"] and not r["order"]


@pytest.mark.parametrize("text",["find non-vegetarian dishes under 250","show me non veg food under 250"])
def test_generic_meat_only_fallback(text):
    g=mixed_catalogue()
    r=turn(g,text,NoTools())
    assert [d["dish_id"] for d in r["memory"]["choices"]]==["D0001","D0005","D0006"]
    assert g.calls[-1][1]["veg_type"]=="nonveg"
    assert "q" not in g.calls[-1][1]
    assert r["usage"]["reported"]


def test_allergy_and_price_remain_enforced():
    g=mixed_catalogue()
    r=turn(g,"find non-veg food without peanut under 250",Model(),allergens=["peanut"])
    assert [d["dish_id"] for d in r["memory"]["choices"]]==["D0001","D0005"]
    assert not g.cart["items"] and not r["order"]


def test_general_biryani_request_still_allows_multiple_types():
    g=mixed_catalogue()
    r=turn(g,"find biryani under 250",Model())
    assert {d["veg_type"] for d in r["memory"]["choices"]}=={"veg","egg","nonveg"}
    assert "veg_type" not in g.calls[-1][1]


def test_no_meat_match_does_not_relax_filter():
    g=mixed_catalogue(); g.dishes=[g.dishes[1],g.dishes[2]]
    r=turn(g,"find non-veg biryani under 250",Model())
    assert not r["memory"]["choices"] and "No compatible" in r["response"]
    assert not g.cart["items"] and not r["order"]


def test_explicit_nonveg_selection_does_not_add_vegetarian_choice():
    g=mixed_catalogue(); m={"choices":[g.dishes[1]],"choices_version":0}
    r=turn(g,"add non-veg D0002",memory=m)
    assert "does not meet the requested diet" in r["response"]
    assert not g.cart["items"] and all(n!="add_to_cart" for n,_ in g.calls)


def test_meat_only_with_saved_egg_allergy():
    g=mixed_catalogue()
    r=turn(g,"find non-veg food without egg under 250",Model(),allergens=["egg"])
    assert {d["veg_type"] for d in r["memory"]["choices"]}=={"nonveg"}
    assert g.calls[-1][1]["veg_type"]=="nonveg"


def test_mixed_diet_request_is_not_treated_as_meat_only():
    from app.agent.graph import explicit_nonveg
    assert not explicit_nonveg("find veg or non-veg biryani")
    assert not explicit_nonveg("not non-veg food")
    assert not explicit_nonveg("I am non-vegetarian, find biryani")
    assert explicit_nonveg("I am non-vegetarian, find non-veg biryani")


class MenuGateway(Fake):
    async def call(self,name,args):
        if name=="get_menu":
            self.calls.append((name,args))
            return {"dishes":self.dishes}
        return await super().call(name,args)


def test_menu_path_also_enforces_meat_only():
    g=MenuGateway(); g.dishes=mixed_catalogue().dishes
    r=turn(g,"recommend non-veg food from R004 under 250",Model("get_menu",{"restaurant_id":"R004"}))
    assert g.calls[-1][0]=="get_menu"
    assert g.calls[-1][1]["veg_type"]=="nonveg"
    assert [d["dish_id"] for d in r["memory"]["choices"]]==["D0001","D0005","D0006"]

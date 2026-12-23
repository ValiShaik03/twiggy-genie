from app.commerce_rules import compatibility, diet_allows, distance_km, estimate, simulated_status
from app.commerce_models import SearchFilters
from pydantic import ValidationError
import pytest


def dish(**changes):
    return {"city":"Hyderabad","is_open":True,"veg_type":"veg","jain_friendly":True,
            "allergens":[],"lat":17.385,"lng":78.4867,"prep_minutes":12} | changes


def profile(**changes):
    return {"city":"Hyderabad","diet":"veg","allergens":[]} | changes


def test_diet_rules():
    assert diet_allows("veg",dish())
    assert not diet_allows("veg",dish(veg_type="egg"))
    assert not diet_allows("veg",dish(veg_type="nonveg"))
    assert diet_allows("eggetarian",dish(veg_type="egg"))
    assert not diet_allows("eggetarian",dish(veg_type="nonveg"))
    assert not diet_allows("jain",dish(jain_friendly=False))
    assert diet_allows("jain",dish())
    assert diet_allows("nonveg",dish(veg_type="nonveg"))


def test_allergens_and_status():
    assert not compatibility(profile(allergens=["peanuts"]),dish())
    assert compatibility(profile(allergens=["peanuts"]),dish(allergens=["peanut"]))
    assert compatibility(profile(allergens=["milk"]),dish(allergens=["dairy"]))
    assert compatibility(profile(allergens=["egg"],diet="eggetarian"),dish(veg_type="egg"))
    assert compatibility(profile(allergens=["unknown"]),dish())
    assert compatibility(profile(),dish(allergens=None))
    assert compatibility(profile(),dish(allergens=["unknown"]))
    assert compatibility(profile(),dish(is_open=False))
    assert compatibility(profile(),dish(city="Mumbai"))


def test_eta():
    assert distance_km((0,0),(0,0)) == 0
    assert 111 < distance_km((0,0),(0,1)) < 112
    result=estimate(profile(),dish())
    assert result["eta_origin"]=="city_centre_fallback"
    assert result["eta_minutes"]==17
    assert result["eta_estimated"] is True
    other=estimate(profile(delivery_lat=17.5,delivery_lng=78.5),dish())
    assert other["eta_origin"]=="delivery_coordinates"
    assert other["eta_minutes"] > result["eta_minutes"]


def test_status_boundaries():
    assert [simulated_status(t) for t in [0,29,30,59,60,119,120,179,180]] == [
        "PLACED","PLACED","ACCEPTED","ACCEPTED","PREPARING","PREPARING",
        "OUT_FOR_DELIVERY","OUT_FOR_DELIVERY","DELIVERED"]


def test_filter_validation():
    with pytest.raises(ValidationError):
        SearchFilters(min_spice=5,max_spice=0)
    with pytest.raises(ValidationError):
        SearchFilters(min_price=500,max_price=100)

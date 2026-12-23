from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, StringConstraints, field_validator

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
CITIES = ("Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune")
City = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Address = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Allergen = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]

# Preserve canonical labels used in the data. Unknown allergies retain their
# labels; Phase 2 must fail closed if compatibility cannot be established.
ALIASES = {
    "peanuts": "peanut", "tree_nuts": "tree_nut",
    "milk": "dairy", "eggs": "egg", "soya": "soy",
}


class Preferences(BaseModel):
    city: City
    diet: Diet
    allergens: list[Allergen] = Field(default_factory=list, max_length=30)
    budget: int = Field(default=500, gt=0, le=2_147_483_647, strict=True)

    @field_validator("city")
    @classmethod
    def canonical_city(cls, value: str) -> str:
        for city in CITIES:
            if value.casefold() == city.casefold():
                return city
        raise ValueError("City must be one of: " + ", ".join(CITIES))

    @field_validator("allergens")
    @classmethod
    def canonical_allergens(cls, values: list[str]) -> list[str]:
        labels = {v.lower().replace(" ", "_").replace("-", "_") for v in values}
        return sorted({ALIASES.get(v, v) for v in labels})


class Profile(Preferences):
    address: Address


class Signup(Profile):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)


class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class EvalProfile(Preferences):
    pass


class TokenResponse(BaseModel):
    token: str

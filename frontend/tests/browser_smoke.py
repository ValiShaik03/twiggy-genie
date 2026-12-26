"""Optional real Chromium UI tests. The API boundary is deliberately MOCKED.
Run with Vite running on localhost:5173; install playwright==1.62.0 separately.
No database, Groq, credentials or official dataset are used.
"""
import json
import os
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright, expect

BASE = os.environ.get("TWIGGY_BROWSER_URL", "http://127.0.0.1:5173")
SCREEN = os.environ.get("TWIGGY_SCREENSHOTS")
DISH = {"dish_id":"D0001","restaurant_id":"R001","name":"Fixture Vegetable Biryani","veg_type":"veg",
        "jain_friendly":False,"allergens":["tree_nut"],"spice_level":3,"price":"286.00","rating":"4.4",
        "prep_minutes":15,"distance_km":4.0,"eta_minutes":31,"eta_estimated":True,"eta_origin":"city_centre_fallback"}
PROFILE = {"id":"fixture-user","email":"fixture@example.invalid","address":"Test address","city":"Hyderabad",
           "diet":"veg","allergens":["peanut"],"budget":500,"delivery_lat":None,"delivery_lng":None}
def stamp(seconds=0):
    return (datetime.now(timezone.utc)+timedelta(seconds=seconds)).isoformat()

class MockAPI:
    def __init__(self):
        self.profile=deepcopy(PROFILE)
        self.quantity=0
        self.budget=500
        self.revision=0
        self.cart_id=str(uuid4())
        self.conversation=str(uuid4())
        self.stage="none"
        self.preview=None
        self.orders={}
        self.calls=[]
        self.responses={}
        self.fail_next=False
        self.expire_next=False
        self.null_next=False
        self.expired_preview=False
        self.health_failures=2
        self.health_calls=0
        self.auth_calls=0
    def cart(self):
        return {"cart_id":self.cart_id,"revision":self.revision,"budget_limit":str(self.budget),
                "budget_source":"profile_default" if self.budget==500 else "explicit_cart_limit",
                "total":f"{self.quantity*286:.2f}","eta_minutes":31 if self.quantity else 0,
                "eta_estimated":True,"eta_origin":"city_centre_fallback","items":[{**DISH,
                "restaurant_name":"Fixture Kitchen","quantity":self.quantity,"line_total":f"{self.quantity*286:.2f}",
                "is_open":True,"violations":[]}] if self.quantity else [],"violations":[]}
    def handle(self,route):
        req=route.request
        path=req.url.split("/api/",1)[-1].split("?")[0]
        headers={"Access-Control-Allow-Origin":BASE,"Access-Control-Allow-Methods":"GET, POST, PUT, OPTIONS",
                 "Access-Control-Allow-Headers":"Authorization, Content-Type"}
        def out(data,code=200):
            route.fulfill(status=code,headers=headers,content_type="application/json",body=json.dumps(data))
        if req.method=="OPTIONS":
            out({});return
        if self.expire_next and path=="chat":
            self.expire_next=False;out({"detail":"Invalid or expired credentials"},401);return
        if path=="health":
            self.health_calls+=1
            if self.health_failures:
                self.health_failures-=1
                out({"detail":"Service starting"},503);return
            out({"status":"ok","database":"connected"});return
        if path.startswith("auth/"):
            self.auth_calls+=1
            assert self.health_failures==0, "auth sent before backend ready"
            if path=="auth/signup":
                values=req.post_data_json
                assert values["diet"]=="veg" and values["allergens"]==["peanut"] and values["budget"]==500
                assert values["city"]=="Hyderabad" and len(values["password"])>=10
            out({"token":"fixture-only-token"});return
        assert req.headers.get("authorization")=="Bearer fixture-only-token", "missing test authorization"
        if path=="profile":
            if req.method=="PUT":
                self.profile.update(req.post_data_json);self.budget=self.profile["budget"];self.stage="none";self.preview=None
            out(self.profile);return
        if path=="cart":out(self.cart());return
        if path=="restaurants":
            out({"page":1,"page_size":5,"total":1,"warnings":[],"results":[{"restaurant_id":"R001",
                "name":"Fixture Kitchen","city":"Hyderabad","cuisine":"Biryani","rating":"4.2","is_open":True,
                "min_price":"286.00","matched_dishes":1,"eta_minutes":31,"sample_dishes":[DISH]}]});return
        if path=="restaurants/R001/menu":
            out({"restaurant_id":"R001","name":"Fixture Kitchen","is_open":True,"page":1,"page_size":8,"total":1,"dishes":[DISH],"warnings":[]});return
        if path=="orders":
            out(list(reversed(list(self.orders.values())))[:50]);return
        if path.startswith("orders/"):
            out(self.orders[path.split("/")[-1]]);return
        if path!="chat":out({"detail":"Unexpected test route"},404);return
        body=req.post_data_json
        self.calls.append(deepcopy(body))
        if body["request_id"] in self.responses:
            out(self.responses[body["request_id"]]);return
        msg=body["message"];order=None;text="Fixture response"
        if msg=="order this":
            self.stage="first";self.preview={"confirmation_id":str(uuid4()),"expires_at":stamp(-1 if self.expired_preview else 300),
                "requires_additional_confirmation":self.quantity*286>2000,"cart":self.cart()}
            text="Review the fixture order and reply yes."
        elif msg=="yes" and self.stage=="first" and self.preview["requires_additional_confirmation"]:
            self.stage="high_second";text="This is above ₹2,000. Confirm again."
        elif msg=="yes" and self.stage in ("first","high_second"):
            order={"order_id":str(uuid4()),"status":"PLACED","total":self.cart()["total"],"eta_minutes":31,
                   "eta_estimated":True,"placed_at":stamp(),"cancelled_at":None,
                   "items":[{"dish_id":"D0001","restaurant_id":"R001","dish_name":DISH["name"],"restaurant_name":"Fixture Kitchen","quantity":self.quantity,"unit_price":"286.00"}]}
            self.orders[order["order_id"]]=order;self.quantity=0;self.budget=500;self.revision+=1;self.stage="none";self.preview=None;text="Simulated order "+order["order_id"]
        else:
            self.stage="none";self.preview=None
            if msg.startswith("add "):
                if (self.quantity+1)*286>self.budget:text="Cart exceeds budget limit."
                else:self.quantity+=1;self.revision+=1;text="Added fixture dish."
            elif msg.startswith("set quantity"):
                qty=int(msg.split()[3])
                if qty*286>self.budget:text="Cart exceeds budget limit."
                else:self.quantity=qty;self.revision+=1;text="Updated quantity."
            elif msg.startswith("set budget to "):
                self.budget=int(msg.split()[-1]);self.revision+=1;text="Updated budget."
            elif msg.startswith("cancel order "):
                order=self.orders[msg.split()[-1]];order["status"]="CANCELLED";order["cancelled_at"]=stamp();text="Order cancelled."
            elif msg=="no":text="Preview declined. No order placed."
            else:
                text="Catalogue matches:\nFixture Vegetable Biryani (D0001, R001) — ₹286.00, veg, spice 3/5, rating 4.4, allergens: tree_nut, estimated ETA 31 min.\nChoose a dish ID, e.g. 'add D0001'."
        result={"request_id":body["request_id"],"conversation_id":body.get("conversation_id",self.conversation),
                "assistant_message":text,"cart":None if self.null_next else self.cart(),"pending_confirmation":self.stage,
                "preview":self.preview,"order":order,"tool_trace":[{"name":"view_cart","ok":True,"latency_ms":12,"error":None}],
                "latency_ms":30,"usage":{"input_tokens":0,"output_tokens":0,"reported":False,"estimated_cost_usd":None}}
        self.null_next=False
        self.responses[body["request_id"]]=deepcopy(result)
        if self.fail_next:
            self.fail_next=False;out({"detail":"Uncertain fixture request"},503)
        else:out(result)

def run():
    mock=MockAPI()
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get("TWIGGY_CHROMIUM") or None,headless=True,args=["--no-sandbox"])
        context=browser.new_context(viewport={"width":1440,"height":900})
        page=context.new_page()
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.route("http://localhost:8000/api/**",mock.handle)
        page.route("http://127.0.0.1:8000/api/**",mock.handle)
        page.goto(BASE)
        def shot(name):
            if SCREEN:
                Path(SCREEN).mkdir(parents=True,exist_ok=True)
                page.locator(".right-pane").evaluate("(el) => el.scrollTop = 0")
                page.screenshot(path=str(Path(SCREEN)/(name+".png")))
        def login():
            page.get_by_label("Email",exact=True).fill("fixture@example.invalid")
            page.get_by_label("Password",exact=True).fill("fixture-password")
            page.get_by_role("button",name="Log in",exact=True).click()
            expect(page.get_by_role("heading",name="What are you craving?")).to_be_visible()
        def send(text):
            page.get_by_label("Message Genie").fill(text)
            page.get_by_role("button",name="Send message").click()
            expect(page.get_by_role("status").filter(has_text="Genie is working")).to_have_count(0,timeout=10000)
        expect(page.get_by_role("status").filter(has_text="Connecting to Genie")).to_be_visible()
        expect(page.get_by_role("button",name="Log in",exact=True)).to_be_disabled()
        assert mock.auth_calls==0
        expect(page.get_by_role("button",name="Log in",exact=True)).to_be_enabled(timeout=15000)
        assert mock.health_calls>=3 and mock.auth_calls==0
        page.get_by_role("button",name="New here? Create an account").click()
        page.get_by_label("Email",exact=True).fill("fixture@example.invalid")
        page.get_by_label("Password",exact=True).fill("fixture-password")
        page.get_by_label("Delivery address").fill("Test address")
        page.get_by_label("Allergens (comma separated)").fill("peanut")
        page.get_by_role("button",name="Create account",exact=True).click()
        expect(page.get_by_role("heading",name="What are you craving?")).to_be_visible()
        page.get_by_role("button",name="Log out").click()
        login()
        expect(page.get_by_text("Your cart is empty",exact=True)).to_be_visible()
        page.get_by_role("button",name="Find spicy vegetarian biryani under ₹300").click()
        assert len(mock.calls)==0
        expect(page.get_by_label("Message Genie")).to_have_value("Find spicy vegetarian biryani under ₹300")
        page.get_by_role("button",name="Send message").click()
        expect(page.get_by_role("button",name="Add",exact=True)).to_be_visible()
        page.get_by_role("button",name="Add",exact=True).click()
        expect(page.locator(".cart-summary .total strong")).to_have_text("₹286.00")
        shot("mock_desktop_chat_cart")
        page.get_by_role("button",name="Increase Fixture Vegetable Biryani D0001").click()
        expect(page.get_by_text("Cart exceeds budget limit.",exact=True)).to_be_visible()
        expect(page.locator(".cart-summary .total strong")).to_have_text("₹286.00")
        page.get_by_role("button",name="Review order",exact=True).click()
        expect(page.get_by_role("button",name="Confirm simulated order",exact=True)).to_be_visible()
        shot("mock_order_preview")
        page.get_by_role("button",name="Not now").click()
        expect(page.get_by_text("Preview declined. No order placed.")).to_be_visible()
        assert not mock.orders
        page.get_by_role("button",name="Review order",exact=True).click()
        page.get_by_role("button",name="Confirm simulated order",exact=True).click()
        expect(page.locator(".receipt .pill")).to_have_text("PLACED")
        assert len(mock.orders)==1
        expect(page.locator(".cart-summary .total strong")).to_have_text("₹0.00")
        page.get_by_role("button",name="Cancel this order").click()
        expect(page.locator(".receipt .pill")).to_have_text("CANCELLED")
        send("set budget to 3000");send("add D0001");send("set quantity to 8 D0001")
        expect(page.locator(".cart-summary .total strong")).to_have_text("₹2,288.00")
        page.get_by_role("button",name="Review order",exact=True).click()
        page.get_by_role("button",name="Confirm simulated order",exact=True).click()
        expect(page.get_by_role("button",name="Confirm high-value total")).to_be_visible()
        assert len(mock.orders)==1
        shot("mock_high_value_second_approval")
        page.get_by_role("button",name="Confirm high-value total").click()
        expect(page.locator(".receipt .pill")).to_have_text("PLACED")
        assert len(mock.orders)==2
        # Same account: no manual tracking message needed after logging in again.
        calls_before=len(mock.calls)
        page.get_by_role("button",name="Log out").click()
        login()
        expect(page.locator(".receipt .pill")).to_have_text("PLACED")
        expect(page.locator(".orders-panel select option")).to_have_count(2)
        assert len(mock.calls)==calls_before
        mock.fail_next=True
        send("add D0001")
        expect(page.get_by_role("button",name="Retry same request")).to_be_visible()
        original=deepcopy(mock.calls[-1])
        page.get_by_role("button",name="Retry same request").click()
        expect(page.locator(".cart-summary .total strong")).to_have_text("₹286.00")
        assert mock.calls[-1]==original
        mock.null_next=True
        send("cart")
        expect(page.locator(".cart-summary .total strong")).to_have_text("₹286.00")
        page.get_by_role("button",name="Review order",exact=True).click()
        expect(page.get_by_role("button",name="Confirm simulated order")).to_be_visible()
        page.get_by_role("button",name="Profile",exact=True).click()
        page.get_by_label("Default budget (₹)").fill("600")
        page.get_by_role("button",name="Save profile").click()
        expect(page.get_by_role("button",name="Confirm simulated order")).to_have_count(0)
        mock.expired_preview=True
        page.get_by_role("button",name="Review order",exact=True).click()
        expect(page.get_by_text("Preview expired or no longer matches the cart. Review the cart to obtain a fresh preview.")).to_be_visible()
        expect(page.get_by_role("button",name="Confirm simulated order")).to_have_count(0)
        page.set_viewport_size({"width":390,"height":844})
        page.get_by_role("button",name="Discover",exact=True).click()
        expect(page.get_by_role("heading",name="Discover food")).to_be_visible()
        page.get_by_role("button",name="Menu",exact=True).click()
        expect(page.get_by_role("heading",name="Restaurant menu")).to_be_visible()
        page.get_by_role("button",name="Genie",exact=True).click()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        shot("mock_mobile_chat")
        mock.expire_next=True
        send("show cart")
        expect(page.get_by_text("Your session expired. Please log in again.")).to_be_visible()
        mock.quantity=0;mock.revision=0;mock.budget=500;mock.profile={**PROFILE,"email":"other@example.invalid"};mock.orders={}
        login()
        expect(page.get_by_role("heading",name="What are you craving?")).to_be_visible()
        page.get_by_role("button",name="Cart",exact=False).first.click()
        expect(page.get_by_text("No orders yet",exact=True)).to_be_visible()
        expect(page.get_by_text("Simulated order",exact=True)).to_have_count(0)
        page.get_by_role("button",name="Log out").click()
        expect(page.get_by_role("heading",name="Welcome back")).to_be_visible()
        assert not errors, errors
        browser.close()
        print("PASS: Chromium mocked API journey (desktop/mobile, catalogue, cart, budget, refusal, normal/high-value approval, cancellation, retry, null cart, profile, expiry, automatic saved order history, isolation).")
if __name__=="__main__":
    run()

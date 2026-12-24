"""Use the exact same authenticated Streamable HTTP transport as external clients."""
import os
from contextlib import asynccontextmanager
from urllib.parse import urlsplit
import httpx
from jsonschema import Draft202012Validator
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from .. import commerce_models as cm

OUTPUTS = {
    "search_restaurants": cm.RestaurantPage, "get_menu": cm.MenuPage,
    **{n:cm.CartView for n in ("add_to_cart","view_cart","set_quantity","remove_item","set_cart_budget")},
    "preview_order":cm.PreviewView,"confirm_high_value":cm.AdditionalConfirmationView,
    **{n:cm.OrderView for n in ("place_order","track_order","cancel_order")},
}
class ToolFailure(Exception):
    pass

def trusted_url():
    url = os.getenv("GENIE_MCP_URL","http://127.0.0.1:8000/mcp")
    p = urlsplit(url)
    if p.path != "/mcp" or p.query or p.fragment or p.username or p.password or not p.hostname:
        raise RuntimeError("Invalid configured MCP URL")
    if p.scheme != "https" and not (p.scheme == "http" and p.hostname in {"127.0.0.1","localhost","::1"}):
        raise RuntimeError("MCP requires HTTPS except loopback")
    return url

class Gateway:
    def __init__(self, client, tools):
        self.client = client
        self.tools = tools
    def schemas(self, names):
        return [{"type":"function","function":{"name":n,"description":self.tools[n].description or n,
                "parameters":self.tools[n].inputSchema}} for n in names if n in self.tools]
    async def call(self, name, args):
        if name not in OUTPUTS or name not in self.tools:
            raise ToolFailure("Tool unavailable")
        if not Draft202012Validator(self.tools[name].inputSchema).is_valid(args):
            raise ToolFailure("Invalid tool arguments")
        try:
            result = await self.client.call_tool(name,args)
            if result.isError:
                # Allowlist well-known rejection messages, not arbitrary server text.
                raw = " ".join(getattr(c,"text","") for c in result.content)
                for phrase in ("Cart exceeds budget limit","Dish conflicts with dietary profile",
                               "Allergen conflict","restaurant is closed","Confirmation already used",
                               "Cart or profile changed","expired","not found","Additional explicit confirmation required",
                               "cannot be cancelled","Cart is empty"):
                    if phrase.lower() in raw.lower():
                        raise ToolFailure(phrase)
                raise ToolFailure("Commerce rejected the request")
            return OUTPUTS[name].model_validate(result.structuredContent).model_dump(mode="json")
        except ToolFailure:
            raise
        except Exception:
            raise ToolFailure("Tool response unavailable; operation outcome may be uncertain") from None

@asynccontextmanager
async def connect_mcp(token):
    async with httpx.AsyncClient(headers={"Authorization":"Bearer "+token},timeout=25,
                                 follow_redirects=False,trust_env=False) as http:
        async with streamable_http_client(trusted_url(),http_client=http) as (read,write,_):
            async with ClientSession(read,write) as client:
                await client.initialize()
                page = await client.list_tools()
                tools = {t.name:t for t in page.tools}
                if not OUTPUTS.keys() <= tools.keys():
                    raise ToolFailure("Required MCP tools missing")
                yield Gateway(client,tools)

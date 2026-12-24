"""Groq's OpenAI-compatible local tool calling API; no JWT or DB data sent."""
import os
import httpx

class ModelFailure(Exception):
    pass

class GroqModel:
    async def choose(self, messages, tools):
        key = os.getenv("GROQ_API_KEY","").strip()
        if not key:
            raise ModelFailure("Groq API key is not configured")
        try:
            async with httpx.AsyncClient(timeout=25,trust_env=False,follow_redirects=False) as http:
                r = await http.post("https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization":"Bearer "+key},
                    json={"model":os.getenv("GROQ_MODEL","openai/gpt-oss-120b"),"messages":messages,
                          "tools":tools,"tool_choice":"auto","temperature":0.1,
                          "max_completion_tokens":700})
            if r.status_code == 429:
                raise ModelFailure("Groq rate limit reached; try again later")
            r.raise_for_status()
            data = r.json()
            msg = data["choices"][0]["message"]
            usage = data.get("usage") or {}
            return msg,usage
        except ModelFailure:
            raise
        except Exception:
            raise ModelFailure("Groq unavailable or returned an invalid response") from None

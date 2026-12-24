from uuid import UUID
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
from ..commerce_models import CartView, OrderView, PreviewView

class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: UUID | None = None
    request_id: UUID

    @field_validator("message")
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError("Message must not be blank")
        return value.strip()

class ToolTrace(BaseModel):
    name: str
    ok: bool
    latency_ms: int
    error: str | None = None

class Usage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    reported: bool = False
    estimated_cost_usd: None = None

class ChatResponse(BaseModel):
    conversation_id: UUID
    request_id: UUID
    assistant_message: str
    cart: CartView | None = None
    pending_confirmation: Literal["none","first","high_second"] = "none"
    preview: PreviewView | None = None
    order: OrderView | None = None
    tool_trace: list[ToolTrace] = Field(default_factory=list)
    latency_ms: int
    usage: Usage

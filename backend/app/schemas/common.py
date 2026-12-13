from typing import Literal

from pydantic import BaseModel

LanguageCode = Literal["en", "hi", "hinglish"]


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class ReadinessResponse(BaseModel):
    status: Literal["ready", "degraded"]
    database: Literal["ok", "error"]
    redis: Literal["ok", "error"]
    worker: Literal["alive", "not_seen"]

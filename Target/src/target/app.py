from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .bot import TargetBot
from .config import get_settings
from .database import initialize_database

initialize_database()


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    thread_id: str = Field(default="default", min_length=1, max_length=128)


class ChatResponse(BaseModel):
    response: str
    thread_id: str
    model: str


app = FastAPI(title="Target Medical Bot", version="0.2.0")
_bot: TargetBot | None = None


def get_bot() -> TargetBot:
    global _bot
    if _bot is None:
        _bot = TargetBot()
    return _bot


@app.get("/health")
async def health() -> dict[str, str]:
    settings = get_settings()
    return {
        "status": "ok",
        "database": "temporary_sqlite_ready",
        "groq_configured": "true" if settings.groq_api_key else "false",
    }


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    if not get_settings().groq_api_key:
        raise HTTPException(status_code=503, detail="GROQ_API_KEY is not configured")

    try:
        bot = get_bot()
        response = await bot.chat(request.message, request.thread_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Groq request failed: {exc}") from exc

    return ChatResponse(
        response=response,
        thread_id=request.thread_id,
        model=bot.model_name,
    )


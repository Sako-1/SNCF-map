from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from src.config import Config
from src.llm import LLMEngine
from src.tools import ToolRouter

config = Config()
llm = LLMEngine()
tools = ToolRouter(config)
history: list = []

@asynccontextmanager
async def lifespan(app: FastAPI):
    import asyncio
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, lambda: tools.ensure_gtfs())
    await loop.run_in_executor(None, llm.load)
    yield

app = FastAPI(title="transit-ai", version="1.0", lifespan=lifespan)

class ChatRequest(BaseModel):
    message: str

class ChatResponse(BaseModel):
    response: str
    context_used: str

@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    if not llm.loaded:
        raise HTTPException(503, "Modele non pret")
    context = tools.build_context(req.message)
    tokens: list = []
    llm.generate_stream(req.message, context, history[-10:], on_token=tokens.append)
    response = "".join(tokens)
    history.append({"role": "user", "content": req.message})
    history.append({"role": "assistant", "content": response})
    return ChatResponse(response=response, context_used=context)

@app.get("/health")
async def health():
    return {"status": "ok", "model_loaded": llm.loaded}

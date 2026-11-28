import os
from functools import partial
from pathlib import Path

from dotenv import load_dotenv

from app.graph.graph import build_graph
from app.graph.nodes.critic import critique
from app.graph.nodes.extractor import extract
from app.graph.nodes.research import research
from app.graph.nodes.verifier import verify
from app.llm.router import Router
from app.search import fallback
from app.search.cache import EvidenceCache
from app.search.tavily_client import Tavily


def create_pipeline():
    root = Path(__file__).resolve().parents[1]
    if os.getenv("RENDER") is None and os.getenv("RENDER_EXTERNAL_HOSTNAME") is None:
        load_dotenv(root / ".env")
    store = root / os.getenv("CHROMA_PATH", ".chroma")
    store.mkdir(exist_ok=True, parents=True)
    generate = Router().generate
    cache = EvidenceCache(store)
    tavily = Tavily(store / "usage.sqlite3", os.getenv("TAVILY_API_KEY"),
                    int(os.getenv("TAVILY_MONTHLY_CREDITS", "1000")),
                    int(os.getenv("TAVILY_TOKEN_BUDGET", "12000")))
    return build_graph(partial(extract, generate), partial(research, generate, cache, tavily, fallback.search),
                       partial(verify, generate), partial(critique, generate))

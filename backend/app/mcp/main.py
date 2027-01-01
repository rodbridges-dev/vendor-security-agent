import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.mcp.auth import MCPBearerAuth
from app.mcp.server import initialize_retrieval_tools, mcp, mcp_asgi_app


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_retrieval_tools()

    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="Showcase MCP Server",
    lifespan=lifespan,
)

app.mount(
    "/mcp",
    MCPBearerAuth(
        mcp_asgi_app,
        os.environ["MCP_AUTH_TOKEN"],
    ),
)

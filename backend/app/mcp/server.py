import os

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from app.factories import get_retrieval_service
from app.tools.retrieval import RetrievalTool

mcp = MCPServer("investigation-showcase")

allowed_hosts = os.environ["MCP_ALLOWED_HOSTS"].split(",")

mcp_asgi_app = mcp.streamable_http_app(
    streamable_http_path="/",
    transport_security=TransportSecuritySettings(
        allowed_hosts=allowed_hosts,
    ),
)

vendor_tool: RetrievalTool | None = None
company_tool: RetrievalTool | None = None


def initialize_retrieval_tools() -> None:
    global vendor_tool, company_tool

    retrieval_service = get_retrieval_service()

    vendor_tool = RetrievalTool(
        retrieval_service=retrieval_service,
        document_type="vendor_evidence",
    )
    company_tool = RetrievalTool(
        retrieval_service=retrieval_service,
        document_type="company_requirement",
    )


@mcp.tool()
def search_vendor_documents(
    query: str, vendor_id: str, limit: int = 5
) -> list[dict[str, str | float]]:
    if vendor_tool is None:
        raise RuntimeError("Retrieval tools have not been initialized")

    return vendor_tool.search_vendor_documents(query, vendor_id, limit)


@mcp.tool()
def search_company_requirements(
    query: str, limit: int = 5
) -> list[dict[str, str | float]]:
    if company_tool is None:
        raise RuntimeError("Retrieval tools have not been initialized")

    return company_tool.search_company_requirements(query, limit)

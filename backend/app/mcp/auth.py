import secrets

from starlette.types import ASGIApp, Receive, Scope, Send


class MCPBearerAuth:
    def __init__(self, app: ASGIApp, expected_token: str) -> None:
        if not expected_token:
            raise ValueError("MCP_AUTH_TOKEN must be configured")

        self.app = app
        self.expected_token = expected_token.encode("utf-8")

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        authorization = dict(scope["headers"]).get(b"authorization", b"")
        scheme, _, token = authorization.partition(b" ")

        if (
            scheme.lower() != b"bearer"
            or not token
            or not secrets.compare_digest(token, self.expected_token)
        ):
            body = b'{"detail":"Unauthorized"}'

            await send(
                {
                    "type": "http.response.start",
                    "status": 401,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode()),
                        (b"www-authenticate", b"Bearer"),
                    ],
                }
            )
            await send(
                {
                    "type": "http.response.body",
                    "body": body,
                }
            )
            return

        await self.app(scope, receive, send)

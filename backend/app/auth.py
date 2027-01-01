import logging
import os
import secrets
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

logger = logging.getLogger(__name__)

# Reads "Authorization: Bearer <key>", the same header Eric expects.
# auto_error=False lets require_api_key decide how to respond.
bearer_scheme = HTTPBearer(auto_error=False)


def require_api_key(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
) -> None:
    expected_key = os.environ.get("SHOWCASE_API_KEY", "").strip()

    # Fail closed: a missing setting must never leave the API open.
    if not expected_key:
        logger.error("SHOWCASE_API_KEY is not configured; refusing the request")
        raise HTTPException(status_code=503, detail="The API is not available.")

    # compare_digest takes the same time wherever the keys differ, so response
    # times don't help anyone guess the key.
    if credentials is None or not secrets.compare_digest(
        credentials.credentials.encode(),
        expected_key.encode(),
    ):
        raise HTTPException(
            status_code=401,
            detail="A valid API key is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

import os

import requests
from dotenv import load_dotenv

load_dotenv()


class EricUnavailableError(Exception):
    """Raised when Eric cannot be reached or does not respond in time."""


class EricAPIError(Exception):
    """Raised when Eric responds with an unsuccessful HTTP status."""


class EricInvalidResponseError(Exception):
    """Raised when Eric returns an invalid response."""


class EricTimeoutError(Exception):
    """Raised when Eric takes too long to respond."""


class EricClient:
    def __init__(self) -> None:
        self.base_url = os.environ["ERIC_BASE_URL"]
        self.api_key = os.environ["ERIC_API_KEY"]

    def get_available_capabilities(self) -> list[dict]:
        try:
            response = requests.get(
                f"{self.base_url}/api/v1/capabilities",
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=10,
            )
            response.raise_for_status()
        except (
            requests.exceptions.ConnectionError,
            requests.exceptions.Timeout,
        ) as exc:
            raise EricUnavailableError("Eric is currently unavailable.") from exc
        except requests.exceptions.HTTPError as exc:
            status_code = (
                exc.response.status_code if exc.response is not None else "unknown"
            )
            raise EricAPIError(f"Eric returned HTTP {status_code}.") from exc

        try:
            return response.json()
        except requests.exceptions.JSONDecodeError as exc:
            raise EricInvalidResponseError(
                "Eric returned an invalid JSON response."
            ) from exc

    def execute_capability(
        self,
        capability: str,
        inputs: dict,
    ) -> dict:
        payload = {
            "capability": capability,
            "input": inputs,
        }

        try:
            response = requests.post(
                f"{self.base_url}/api/v1/runtime",
                json=payload,
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=70,
            )
            response.raise_for_status()
        except requests.exceptions.ConnectionError as exc:
            raise EricUnavailableError("Eric is currently unavailable.") from exc
        except requests.exceptions.Timeout as exc:
            raise EricTimeoutError("Eric took too long to respond.") from exc
        except requests.exceptions.HTTPError as exc:
            status_code = (
                exc.response.status_code if exc.response is not None else "unknown"
            )
            if status_code == 504:
                raise EricTimeoutError("Eric took too long to respond.") from exc
            else:
                raise EricAPIError(f"Eric returned HTTP {status_code}.") from exc

        try:
            return response.json()
        except requests.exceptions.JSONDecodeError as exc:
            raise EricInvalidResponseError(
                "Eric returned an invalid JSON response."
            ) from exc

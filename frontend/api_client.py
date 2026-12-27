"""HTTP adapter with user-safe connection, timeout and validation messages."""
import requests

class APIError(Exception):
    """Expected application or service failure suitable for displaying in the UI."""

class Client:
    def __init__(self, url, token=None):
        self.url = url.rstrip("/")
        self.token = token

    def request(self, method, path, payload=None):
        """Send a request and translate expected failures to safe, concise messages."""
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        try:
            response = requests.request(method, self.url + path, json=payload,
                                        headers=headers, timeout=(5, 300))
            if not response.ok:
                status = response.status_code
                messages = {
                    401: "Invalid credentials or expired session.",
                    404: "The requested record was not found.",
                    409: "That username is unavailable.",
                    422: "Check the input fields and their requirements.",
                    503: "Knowledge service unavailable. Check Ollama and try again.",
                }
                if status in messages:
                    raise APIError(f"{status}: {messages[status]}")
                raise APIError(f"{status}: Request failed. Please try again.")
            return response.json() if response.content else None
        except requests.Timeout as exc:
            raise APIError("Request timed out. The local model may be busy; try again.") from exc
        except requests.ConnectionError as exc:
            raise APIError("Backend unavailable. Check that the Docker services are running.") from exc
        except requests.RequestException as exc:
            raise APIError("Backend request failed. Please try again.") from exc
        except ValueError as exc:
            raise APIError("Backend returned an invalid response.") from exc

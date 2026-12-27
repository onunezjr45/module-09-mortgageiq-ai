"""Small HTTP adapter for the Streamlit server."""
import requests

class APIError(Exception):
    pass

class Client:
    def __init__(self, url, token=None):
        self.url = url.rstrip("/")
        self.token = token

    def request(self, method, path, payload=None):
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        try:
            response = requests.request(method, self.url + path, json=payload,
                                        headers=headers, timeout=(5, 300))
            if not response.ok:
                detail = response.json().get("detail", "Request failed")
                raise APIError(f"{response.status_code}: {detail if isinstance(detail, str) else 'Check input fields.'}")
            return response.json() if response.content else None
        except requests.RequestException as exc:
            raise APIError("Backend unavailable or request timed out.") from exc
        except ValueError as exc:
            raise APIError("Backend returned an invalid response.") from exc

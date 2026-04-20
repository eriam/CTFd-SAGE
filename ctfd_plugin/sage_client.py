"""HTTP client for SAGE-3 REST API."""

import requests

from CTFd.utils import get_config


class SageClient:
    """Wraps SAGE-3 HTTP calls with Bearer JWT auth."""

    TIMEOUT = (5, 10)  # (connect, read)

    def __init__(self, base_url, token):
        self.base_url = base_url.rstrip("/")
        self.token = token

    def _headers(self):
        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
        }

    def create_board(self, title, room_id):
        """Create a board in SAGE-3. Returns the created board dict."""
        url = f"{self.base_url}/api/boards"
        payload = {"name": title, "roomId": room_id}
        resp = requests.post(
            url, json=payload, headers=self._headers(), timeout=self.TIMEOUT
        )
        resp.raise_for_status()
        return resp.json()

    def create_app(self, board_id, plugin_name, state):
        """Create an app on a SAGE-3 board. Returns the created app dict."""
        url = f"{self.base_url}/api/apps"
        payload = {
            "boardId": board_id,
            "type": plugin_name,
            "state": state,
        }
        resp = requests.post(
            url, json=payload, headers=self._headers(), timeout=self.TIMEOUT
        )
        resp.raise_for_status()
        return resp.json()


def get_sage_client():
    """Build a SageClient from CTFd config values. Returns None if unconfigured."""
    base_url = get_config("sage_server_url")
    token = get_config("sage_service_token")
    if not base_url or not token:
        return None
    return SageClient(base_url, token)

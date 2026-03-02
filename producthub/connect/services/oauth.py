"""
OAuth 2.0 Authorization Code flow with local callback server.

Reusable helper for any service that needs browser-based OAuth.
Uses only stdlib (http.server, webbrowser, urllib, secrets, threading)
plus httpx (already a project dependency).
"""

import http.server
import secrets
import threading
import urllib.parse
import webbrowser
from dataclasses import dataclass

import httpx
from rich.console import Console

console = Console()

DEFAULT_CALLBACK_PORT = 19827
CALLBACK_PATH = "/callback"


@dataclass
class OAuthResult:
    """Captures everything returned from a successful OAuth flow."""

    access_token: str
    refresh_token: str
    token_type: str
    expires_in: int
    scope: str


class _OAuthCallbackHandler(http.server.BaseHTTPRequestHandler):
    """HTTP handler that captures the OAuth callback code."""

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != CALLBACK_PATH:
            self.send_response(404)
            self.end_headers()
            return

        params = urllib.parse.parse_qs(parsed.query)

        if "error" in params:
            self.server.oauth_error = params["error"][0]
            self.server.oauth_code = None
        else:
            received_state = params.get("state", [None])[0]
            if received_state != self.server.expected_state:
                self.server.oauth_error = "state_mismatch"
                self.server.oauth_code = None
            else:
                self.server.oauth_code = params.get("code", [None])[0]
                self.server.oauth_error = None

        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        body = self._success_html() if self.server.oauth_code else self._error_html()
        self.wfile.write(body.encode())

    def log_message(self, format, *args):
        """Suppress default HTTP logging."""
        pass

    @staticmethod
    def _success_html() -> str:
        return (
            "<html><body style='font-family:sans-serif;text-align:center;padding:60px'>"
            "<h2>Authentication successful!</h2>"
            "<p>You can close this tab and return to your terminal.</p>"
            "</body></html>"
        )

    @staticmethod
    def _error_html() -> str:
        return (
            "<html><body style='font-family:sans-serif;text-align:center;padding:60px'>"
            "<h2>Authentication failed</h2>"
            "<p>Please return to your terminal and try again.</p>"
            "</body></html>"
        )


def run_oauth_flow(
    authorize_url: str,
    token_url: str,
    client_id: str,
    client_secret: str,
    scopes: list[str],
    audience: str | None = None,
    timeout_seconds: int = 120,
    port: int = DEFAULT_CALLBACK_PORT,
) -> OAuthResult | None:
    """
    Run an OAuth 2.0 Authorization Code flow with a local callback server.

    1. Starts a local HTTP server on localhost:{port}
    2. Opens the browser to the authorization URL
    3. Waits for the callback with the auth code
    4. Exchanges the code for tokens

    Returns OAuthResult on success, None on failure.
    """
    state = secrets.token_urlsafe(32)
    redirect_uri = f"http://localhost:{port}{CALLBACK_PATH}"

    auth_params = {
        "client_id": client_id,
        "scope": " ".join(scopes),
        "redirect_uri": redirect_uri,
        "state": state,
        "response_type": "code",
        "prompt": "consent",
    }
    if audience:
        auth_params["audience"] = audience

    full_auth_url = f"{authorize_url}?{urllib.parse.urlencode(auth_params)}"

    try:
        server = http.server.HTTPServer(("localhost", port), _OAuthCallbackHandler)
    except OSError as e:
        console.print(f"  [red]Could not start callback server on port {port}: {e}[/red]")
        console.print("  [dim]Close any other ProductHub instances and try again.[/dim]")
        return None

    server.expected_state = state
    server.oauth_code = None
    server.oauth_error = None

    console.print("  Opening your browser for authentication...", style="dim")
    webbrowser.open(full_auth_url)
    console.print(f"  [dim]If it doesn't open, visit:[/dim]")
    console.print(f"  [dim]{full_auth_url[:120]}...[/dim]")

    server_thread = threading.Thread(
        target=_wait_for_callback, args=(server, timeout_seconds)
    )
    server_thread.start()
    server_thread.join(timeout=timeout_seconds + 5)

    server.server_close()

    if server.oauth_error:
        console.print(f"  [red]OAuth error: {server.oauth_error}[/red]")
        return None

    if not server.oauth_code:
        console.print("  [red]Timed out waiting for authorization.[/red]")
        return None

    return _exchange_code_for_tokens(
        token_url=token_url,
        client_id=client_id,
        client_secret=client_secret,
        code=server.oauth_code,
        redirect_uri=redirect_uri,
    )


def _wait_for_callback(server: http.server.HTTPServer, timeout_seconds: int):
    """Handle a single request with a timeout."""
    server.socket.settimeout(timeout_seconds)
    try:
        server.handle_request()
    except Exception:
        pass


def _exchange_code_for_tokens(
    token_url: str,
    client_id: str,
    client_secret: str,
    code: str,
    redirect_uri: str,
) -> OAuthResult | None:
    """Exchange authorization code for access and refresh tokens."""
    try:
        response = httpx.post(
            token_url,
            json={
                "grant_type": "authorization_code",
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "redirect_uri": redirect_uri,
            },
            headers={"Content-Type": "application/json"},
            timeout=15,
        )

        if response.status_code != 200:
            console.print(f"  [red]Token exchange failed: HTTP {response.status_code}[/red]")
            return None

        data = response.json()
        return OAuthResult(
            access_token=data["access_token"],
            refresh_token=data.get("refresh_token", ""),
            token_type=data.get("token_type", "Bearer"),
            expires_in=data.get("expires_in", 3600),
            scope=data.get("scope", ""),
        )

    except Exception as e:
        console.print(f"  [red]Token exchange error: {e}[/red]")
        return None


def refresh_access_token(
    token_url: str,
    client_id: str,
    client_secret: str,
    refresh_token: str,
) -> OAuthResult | None:
    """Use a refresh token to obtain a new access token."""
    try:
        response = httpx.post(
            token_url,
            json={
                "grant_type": "refresh_token",
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
            },
            headers={"Content-Type": "application/json"},
            timeout=15,
        )

        if response.status_code != 200:
            return None

        data = response.json()
        return OAuthResult(
            access_token=data["access_token"],
            refresh_token=data.get("refresh_token", refresh_token),
            token_type=data.get("token_type", "Bearer"),
            expires_in=data.get("expires_in", 3600),
            scope=data.get("scope", ""),
        )

    except Exception:
        return None


def get_atlassian_accessible_resources(access_token: str) -> list[dict]:
    """
    Fetch the list of Atlassian cloud sites accessible with this token.

    Returns a list of dicts with keys: id, url, name, scopes, avatarUrl.
    The 'id' is the cloudId needed for API calls.
    """
    try:
        response = httpx.get(
            "https://api.atlassian.com/oauth/token/accessible-resources",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=15,
        )
        if response.status_code == 200:
            return response.json()
    except Exception:
        pass
    return []

"""
Intercom service connector.

Handles guided setup, validation, and MCP configuration for Intercom.
"""

import httpx
from rich.console import Console
from rich.prompt import Prompt

from producthub.connect.services.base import BaseService, ServiceConfig
from producthub.utils.display import print_success, print_error, print_info

console = Console()


class IntercomService(BaseService):

    @property
    def name(self) -> str:
        return "intercom"

    @property
    def display_name(self) -> str:
        return "Intercom"

    @property
    def description(self) -> str:
        return "Customer conversations, support themes, sentiment"

    @property
    def required_env_vars(self) -> list[str]:
        return ["INTERCOM_ACCESS_TOKEN"]

    def collect_credentials(self) -> dict[str, str]:
        console.print("[bold]Step 1: Access Token[/bold]")
        console.print("  You need an Intercom access token. Here's how:\n")
        console.print("  1. Open: [link=https://app.intercom.com/a/apps/_/developer-hub]Intercom Developer Hub[/link]")
        console.print("  2. Select your app (or create one)")
        console.print("  3. Go to Authentication")
        console.print("  4. Copy the Access Token\n")
        token = Prompt.ask("  Paste your access token", password=True).strip()

        return {"INTERCOM_ACCESS_TOKEN": token}

    def validate(self, credentials: dict[str, str]) -> tuple[bool, str]:
        console.print()
        console.print("  🔍 Testing connection...", style="dim")

        try:
            response = httpx.get(
                "https://api.intercom.io/me",
                headers={
                    "Authorization": f"Bearer {credentials['INTERCOM_ACCESS_TOKEN']}",
                    "Accept": "application/json",
                },
                timeout=15,
            )

            if response.status_code == 200:
                data = response.json()
                app_name = data.get("app", {}).get("name", "Unknown")
                print_success(f"Connected to workspace: {app_name}")
                return True, f"Workspace: {app_name}"

            elif response.status_code == 401:
                print_error("Authentication failed. Check your access token.")
                return False, "401 Unauthorized"
            else:
                print_error(f"Unexpected response: {response.status_code}")
                return False, f"HTTP {response.status_code}"

        except Exception as e:
            print_error(f"Connection error: {e}")
            return False, str(e)

    def discover(self, credentials: dict[str, str]) -> dict[str, any]:
        """Get a count of open conversations as a quick health check."""
        try:
            response = httpx.get(
                "https://api.intercom.io/conversations",
                headers={
                    "Authorization": f"Bearer {credentials['INTERCOM_ACCESS_TOKEN']}",
                    "Accept": "application/json",
                },
                params={"per_page": 1},
                timeout=15,
            )
            if response.status_code == 200:
                data = response.json()
                total = data.get("total_count", 0)
                return {"open_conversations": total}
        except Exception:
            pass

        return {"open_conversations": "unknown"}

    def configure(self, credentials: dict[str, str], metadata: dict[str, any]) -> dict[str, any]:
        """Intercom doesn't need per-resource selection — just confirm."""
        count = metadata.get("open_conversations", "unknown")
        if count != "unknown":
            print_success(f"{count} open conversations accessible")
        else:
            print_info("Connected — conversation count unavailable but access confirmed.")
        return metadata

    def generate_config(
        self, credentials: dict[str, str], selections: dict[str, any]
    ) -> ServiceConfig:
        count = selections.get("open_conversations", "unknown")
        details = f"{count} open conversations" if count != "unknown" else "Connected"

        mcp_server = {
            "command": "npx",
            "args": ["-y", "@anthropic/intercom-mcp-server"],
            "env": {
                "INTERCOM_ACCESS_TOKEN": "${INTERCOM_ACCESS_TOKEN}",
            },
        }

        claude_md = """### Intercom
- **Use for:** Customer conversations, support ticket themes, sentiment analysis, complaint volume and trends
- **Key queries:** Search conversations, list by tag, get volume stats, identify trending issues
- **Example prompts:**
  - "What are the top 3 customer complaint themes this week?"
  - "Are there any new issues that weren't present last week?"
  - "Summarize customer sentiment around our checkout flow"
"""

        return ServiceConfig(
            name=self.name,
            display_name=self.display_name,
            description=self.description,
            env_vars=credentials,
            mcp_server=mcp_server,
            claude_md_section=claude_md,
            metadata={"details": details},
        )

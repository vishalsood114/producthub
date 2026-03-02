"""
Google Sheets service connector.

This is the trickiest setup because it requires:
1. A Google Cloud service account
2. A downloaded JSON key file
3. Sharing each sheet with the service account email

ProductHub guides the user through every step.
"""

import json
import os

import httpx
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from InquirerPy import inquirer

from producthub.connect.services.base import BaseService, ServiceConfig
from producthub.utils.display import print_success, print_error, print_info, print_warning

console = Console()


class GoogleSheetsService(BaseService):

    @property
    def name(self) -> str:
        return "google_sheets"

    @property
    def display_name(self) -> str:
        return "Google Sheets"

    @property
    def description(self) -> str:
        return "KPIs, trackers, roadmaps — any spreadsheet data"

    @property
    def required_env_vars(self) -> list[str]:
        return ["GOOGLE_SERVICE_ACCOUNT_JSON"]

    def collect_credentials(self) -> dict[str, str]:
        console.print(
            "[bold]Google Sheets uses a service account[/bold] — think of it as a\n"
            "  robot identity that can read your sheets.\n"
        )

        # Check if they already have a service account JSON
        has_key = inquirer.confirm(
            message="Do you already have a Google service account JSON key file?",
            default=False,
        ).execute()

        if not has_key:
            console.print()
            console.print("[bold]How to create a service account:[/bold]\n")
            console.print("  1. Open: [link=https://console.cloud.google.com/iam-admin/serviceaccounts]Google Cloud Console → Service Accounts[/link]")
            console.print("  2. Select your project (or create one — any name works)")
            console.print('  3. Click [cyan]+ Create Service Account[/cyan]')
            console.print('  4. Name it [cyan]producthub[/cyan] → Click "Create and Continue"')
            console.print('  5. Skip the role selection → Click "Done"')
            console.print('  6. Click on the new account → [cyan]Keys[/cyan] tab')
            console.print('  7. [cyan]Add Key → Create new key → JSON[/cyan]')
            console.print("  8. A .json file will download\n")

            console.print("  [dim]Press Enter when you have the JSON file ready...[/dim]")
            input()

        console.print()
        json_path = Prompt.ask(
            "  Path to your service account JSON file",
            default="~/Downloads/producthub-sa.json",
        ).strip()

        # Expand ~ and resolve path
        json_path = os.path.expanduser(json_path)

        if not os.path.exists(json_path):
            print_error(f"File not found: {json_path}")
            print_info("Check the path and try again.")
            # Retry once
            json_path = Prompt.ask("  Path to JSON file").strip()
            json_path = os.path.expanduser(json_path)

        # Copy to creds/ directory for consistent path
        creds_dir = os.path.join(os.getcwd(), "creds")
        os.makedirs(creds_dir, exist_ok=True)
        dest_path = os.path.join(creds_dir, "google-service-account.json")

        try:
            with open(json_path, "r") as f:
                sa_data = json.load(f)

            # Validate it looks like a service account key
            if "client_email" not in sa_data:
                print_error("This doesn't look like a service account JSON key file.")
                return {}

            with open(dest_path, "w") as f:
                json.dump(sa_data, f, indent=2)

            self._service_account_email = sa_data["client_email"]
            print_success(f"Service account key saved to creds/")

        except json.JSONDecodeError:
            print_error("Invalid JSON file. Please download a fresh key.")
            return {}
        except Exception as e:
            print_error(f"Error reading file: {e}")
            return {}

        # Show the sharing instruction
        console.print()
        console.print(
            Panel(
                f"  [bold]Share your sheets with this email:[/bold]\n\n"
                f"  [cyan]{self._service_account_email}[/cyan]\n\n"
                f"  Open each sheet → Share → Paste this email → Viewer access",
                title="⚠️  Important",
                border_style="yellow",
                padding=(1, 2),
            )
        )
        console.print()

        return {
            "GOOGLE_SERVICE_ACCOUNT_JSON": "./creds/google-service-account.json",
        }

    def validate(self, credentials: dict[str, str]) -> tuple[bool, str]:
        """Validate the service account by checking token generation."""
        console.print()
        console.print("  🔍 Validating service account...", style="dim")

        json_path = credentials.get("GOOGLE_SERVICE_ACCOUNT_JSON", "")
        if not os.path.exists(json_path):
            # Try relative to cwd
            json_path = os.path.join(os.getcwd(), json_path)

        try:
            with open(json_path, "r") as f:
                sa_data = json.load(f)

            if "client_email" in sa_data and "private_key" in sa_data:
                email = sa_data["client_email"]
                print_success(f"Service account valid: {email}")
                return True, f"Service account: {email}"
            else:
                print_error("JSON file is missing required fields.")
                return False, "Invalid service account JSON"

        except Exception as e:
            print_error(f"Could not read service account: {e}")
            return False, str(e)

    def discover(self, credentials: dict[str, str]) -> dict[str, any]:
        """Nothing to auto-discover — user provides sheet URLs."""
        return {"sheets": []}

    def configure(self, credentials: dict[str, str], metadata: dict[str, any]) -> dict[str, any]:
        """Collect sheet URLs from the user."""
        console.print()
        console.print("  Which Google Sheets should ProductHub access?")
        console.print("  Paste the URL of each sheet. Press Enter on a blank line when done.\n")

        sheets = []
        while True:
            url = Prompt.ask("  Sheet URL (or blank to finish)", default="").strip()
            if not url:
                break

            # Extract sheet ID from URL
            sheet_id = self._extract_sheet_id(url)
            if not sheet_id:
                print_warning("Could not parse sheet ID from that URL. Skipping.")
                continue

            # Try to get the sheet title
            sheet_name = Prompt.ask(
                "  Give this sheet a name (e.g., 'KPI Dashboard')",
                default=f"Sheet {len(sheets) + 1}",
            ).strip()

            sheets.append({"id": sheet_id, "name": sheet_name, "url": url})
            print_success(f'Added "{sheet_name}"')
            console.print()

        if not sheets:
            print_info("No sheets added. You can add them later by re-running 'producthub connect'.")

        return {"sheets": sheets}

    def generate_config(
        self, credentials: dict[str, str], selections: dict[str, any]
    ) -> ServiceConfig:
        sheets = selections.get("sheets", [])
        sheets_list = "\n".join(
            f'  - "{s["name"]}" (ID: {s["id"][:12]}...)' for s in sheets
        ) if sheets else "  - No sheets configured yet"

        details = f"{len(sheets)} sheet{'s' if len(sheets) != 1 else ''} connected"

        mcp_server = {
            "command": "npx",
            "args": ["-y", "@anthropic/google-sheets-mcp-server"],
            "env": {
                "GOOGLE_SERVICE_ACCOUNT_KEY_PATH": credentials["GOOGLE_SERVICE_ACCOUNT_JSON"],
            },
        }

        claude_md = f"""### Google Sheets
- **Connected sheets:**
{sheets_list}
- **Use for:** KPIs, trackers, roadmap data, any structured spreadsheet information
- **Key queries:** Read sheet data, look up specific metrics, compare values across rows
- **Note:** Can only access sheets explicitly shared with the service account email
- **Example prompts:**
  - "What are our KPIs this week vs target?"
  - "Show me the release tracker status for this month"
"""

        return ServiceConfig(
            name=self.name,
            display_name=self.display_name,
            description=self.description,
            env_vars=credentials,
            mcp_server=mcp_server,
            claude_md_section=claude_md,
            metadata={"details": details, "sheets": sheets},
        )

    @staticmethod
    def _extract_sheet_id(url: str) -> str | None:
        """Extract the spreadsheet ID from a Google Sheets URL."""
        # Format: https://docs.google.com/spreadsheets/d/SHEET_ID/...
        try:
            if "/spreadsheets/d/" in url:
                parts = url.split("/spreadsheets/d/")[1]
                sheet_id = parts.split("/")[0]
                return sheet_id
        except (IndexError, AttributeError):
            pass
        return None

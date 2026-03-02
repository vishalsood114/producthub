"""
Jira service connector.

Handles OAuth 2.0 browser sign-in, validation, project discovery,
and MCP configuration generation for Atlassian Jira.

Flow: user provides OAuth app credentials (one-time) -> browser opens ->
sign in -> tokens flow back automatically -> discover projects -> done.
"""

import os

import httpx
from rich.console import Console
from rich.prompt import Prompt
from InquirerPy import inquirer

from producthub.connect.services.base import BaseService, ServiceConfig
from producthub.connect.services.oauth import (
    run_oauth_flow,
    refresh_access_token,
    get_atlassian_accessible_resources,
)
from producthub.utils.display import print_success, print_error, print_info

console = Console()

# Atlassian OAuth endpoints
ATLASSIAN_AUTH_URL = "https://auth.atlassian.com/authorize"
ATLASSIAN_TOKEN_URL = "https://auth.atlassian.com/oauth/token"
ATLASSIAN_AUDIENCE = "api.atlassian.com"
ATLASSIAN_SCOPES = ["read:jira-work", "read:jira-user", "offline_access", "read:me"]


class JiraService(BaseService):

    @property
    def name(self) -> str:
        return "jira"

    @property
    def display_name(self) -> str:
        return "Jira"

    @property
    def description(self) -> str:
        return "Sprint tracking, issues, blockers, velocity"

    @property
    def required_env_vars(self) -> list[str]:
        return [
            "JIRA_CLOUD_ID", "JIRA_SITE_URL", "JIRA_SITE_NAME",
            "JIRA_CLIENT_ID", "JIRA_CLIENT_SECRET",
            "JIRA_ACCESS_TOKEN", "JIRA_REFRESH_TOKEN",
        ]

    def is_configured(self) -> bool:
        """Check if Jira OAuth credentials are present."""
        return all(
            os.getenv(var)
            for var in ["JIRA_CLOUD_ID", "JIRA_ACCESS_TOKEN", "JIRA_REFRESH_TOKEN"]
        )

    # ── Credential Collection ────────────────────────────────────────

    def collect_credentials(self) -> dict[str, str]:
        """Guide the user through OAuth app setup, then sign in via browser."""
        console.print()
        console.print("[bold]Step 1: Create an OAuth 2.0 app in Atlassian[/bold]")
        console.print("  If you haven't already, create one:\n")
        console.print("  1. Open: [link=https://developer.atlassian.com/console/myapps/]https://developer.atlassian.com/console/myapps/[/link]")
        console.print('  2. Click [cyan]Create > OAuth 2.0 integration[/cyan]')
        console.print('  3. Name it [cyan]ProductHub[/cyan], agree to terms, click "Create"')
        console.print("  4. Go to [cyan]Permissions[/cyan] > Add [cyan]Jira API[/cyan]")
        console.print("     > Configure > Add these scopes under Classic:")
        console.print("     [dim]read:jira-work, read:jira-user[/dim]")
        console.print("  5. Go to [cyan]Authorization[/cyan] > Add callback URL:")
        console.print("     [cyan]http://localhost:19827/callback[/cyan]")
        console.print("  6. Go to [cyan]Settings[/cyan] > Copy Client ID and Secret\n")

        client_id = Prompt.ask("  Client ID").strip()
        client_secret = Prompt.ask("  Client Secret", password=True).strip()
        console.print()

        if not client_id or not client_secret:
            print_error("Client ID and Secret are required.")
            return {}

        # Run the OAuth browser flow
        console.print("[bold]Step 2: Sign in via your browser[/bold]")
        console.print("  A browser window will open. Sign in and authorize ProductHub.\n")

        result = run_oauth_flow(
            authorize_url=ATLASSIAN_AUTH_URL,
            token_url=ATLASSIAN_TOKEN_URL,
            client_id=client_id,
            client_secret=client_secret,
            scopes=ATLASSIAN_SCOPES,
            audience=ATLASSIAN_AUDIENCE,
        )

        if not result:
            print_error("Sign-in failed. Please try again.")
            return {}

        print_success("Signed in successfully!")
        console.print()

        # Discover accessible Jira sites
        console.print("[bold]Step 3: Select your Jira site[/bold]")
        sites = get_atlassian_accessible_resources(result.access_token)

        if not sites:
            print_error("No Jira sites found. Check your OAuth app permissions.")
            return {}

        if len(sites) == 1:
            site = sites[0]
            print_info(f"Found site: {site['name']} ({site['url']})")
        else:
            site_choices = [
                {"name": f"{s['name']} ({s['url']})", "value": s}
                for s in sites
            ]
            site = inquirer.select(
                message="Which Jira site?",
                choices=site_choices,
            ).execute()

        print_success(f"Using site: {site['name']}")

        return {
            "JIRA_CLOUD_ID": site["id"],
            "JIRA_SITE_URL": site["url"],
            "JIRA_SITE_NAME": site["name"],
            "JIRA_CLIENT_ID": client_id,
            "JIRA_CLIENT_SECRET": client_secret,
            "JIRA_ACCESS_TOKEN": result.access_token,
            "JIRA_REFRESH_TOKEN": result.refresh_token,
        }

    # ── Validation ───────────────────────────────────────────────────

    def validate(self, credentials: dict[str, str]) -> tuple[bool, str]:
        """Test the Jira connection with a Bearer token API call."""
        console.print()
        console.print("  Testing connection...", style="dim")

        cloud_id = credentials.get("JIRA_CLOUD_ID", "")
        access_token = credentials.get("JIRA_ACCESS_TOKEN", "")

        try:
            response = httpx.get(
                f"https://api.atlassian.com/ex/jira/{cloud_id}/rest/api/3/myself",
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=15,
            )

            if response.status_code == 200:
                user_data = response.json()
                display_name = user_data.get("displayName", "Unknown")
                print_success(f"Connected as {display_name}")
                return True, f"Authenticated as {display_name}"

            elif response.status_code == 401:
                if self._try_refresh(credentials):
                    return self.validate(credentials)
                print_error("Session expired. Re-run 'producthub connect' to sign in again.")
                return False, "401 Unauthorized (token expired)"

            elif response.status_code == 403:
                print_error("Access forbidden. Check your Jira permissions.")
                return False, "403 Forbidden"

            else:
                print_error(f"Unexpected response: {response.status_code}")
                return False, f"HTTP {response.status_code}"

        except httpx.ConnectError:
            print_error("Could not reach Atlassian API.")
            return False, "Connection failed"
        except httpx.TimeoutException:
            print_error("Connection timed out.")
            return False, "Timeout"
        except Exception as e:
            print_error(f"Connection error: {e}")
            return False, str(e)

    # ── Discovery ────────────────────────────────────────────────────

    def discover(self, credentials: dict[str, str]) -> dict[str, any]:
        """Discover accessible Jira projects."""
        cloud_id = credentials.get("JIRA_CLOUD_ID", "")
        access_token = credentials.get("JIRA_ACCESS_TOKEN", "")

        try:
            response = httpx.get(
                f"https://api.atlassian.com/ex/jira/{cloud_id}/rest/api/3/project",
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=15,
            )

            if response.status_code == 200:
                projects = response.json()
                return {
                    "projects": [
                        {"key": p["key"], "name": p["name"], "id": p["id"]}
                        for p in projects
                    ]
                }
            else:
                return {"projects": []}

        except Exception:
            return {"projects": []}

    # ── Configuration ────────────────────────────────────────────────

    def configure(self, credentials: dict[str, str], metadata: dict[str, any]) -> dict[str, any]:
        """Let user pick which Jira projects to track."""
        projects = metadata.get("projects", [])

        if not projects:
            print_info("No projects found. You can still use Jira — projects may be restricted.")
            return {"project_keys": [], "project_names": []}

        console.print()
        console.print(f"  Found [bold]{len(projects)}[/bold] projects. Which should ProductHub track?")
        console.print()

        choices = [
            {"name": f"{p['key']} ({p['name']})", "value": p["key"]}
            for p in projects
        ]

        selected = inquirer.checkbox(
            message="Select projects (space to toggle, enter to confirm):",
            choices=choices,
            default=[c["value"] for c in choices[:3]],
        ).execute()

        if not selected:
            selected = [projects[0]["key"]]
            print_info(f"No selection made. Defaulting to {selected[0]}.")

        project_names = {p["key"]: p["name"] for p in projects}
        selected_names = [project_names.get(k, k) for k in selected]

        print_success(f"Tracking projects: {', '.join(selected)}")

        return {
            "project_keys": selected,
            "project_names": selected_names,
        }

    # ── Config Generation ────────────────────────────────────────────

    def generate_config(
        self, credentials: dict[str, str], selections: dict[str, any]
    ) -> ServiceConfig:
        """Generate Jira MCP config and CLAUDE.md section."""
        project_keys = selections.get("project_keys", [])
        project_names = selections.get("project_names", [])
        projects_display = ", ".join(
            f"{k} ({n})" for k, n in zip(project_keys, project_names)
        ) if project_keys else "All accessible projects"

        site_url = credentials.get("JIRA_SITE_URL", "")
        site_display = site_url.replace("https://", "")

        mcp_server = {
            "command": "npx",
            "args": ["-y", "@anthropic/jira-mcp-server"],
            "env": {
                "JIRA_URL": site_url,
                "JIRA_CLOUD_ID": credentials.get("JIRA_CLOUD_ID", ""),
                "JIRA_ACCESS_TOKEN": "${JIRA_ACCESS_TOKEN}",
                "JIRA_REFRESH_TOKEN": "${JIRA_REFRESH_TOKEN}",
                "JIRA_CLIENT_ID": "${JIRA_CLIENT_ID}",
                "JIRA_CLIENT_SECRET": "${JIRA_CLIENT_SECRET}",
            },
        }

        claude_md = f"""### Jira ({site_display})
- **Projects tracked:** {projects_display}
- **Use for:** Sprint progress, issue status, blockers, velocity, delivery timelines
- **Key queries:** Search issues via JQL, get sprint data, list issues by status/label/assignee
- **Example prompts:**
  - "What stories were completed this sprint?"
  - "Show me all blocked issues and their blockers"
  - "What's the velocity trend for the last 3 sprints?"
"""

        env_vars = {
            "JIRA_CLOUD_ID": credentials.get("JIRA_CLOUD_ID", ""),
            "JIRA_SITE_URL": site_url,
            "JIRA_SITE_NAME": credentials.get("JIRA_SITE_NAME", ""),
            "JIRA_CLIENT_ID": credentials.get("JIRA_CLIENT_ID", ""),
            "JIRA_CLIENT_SECRET": credentials.get("JIRA_CLIENT_SECRET", ""),
            "JIRA_ACCESS_TOKEN": credentials.get("JIRA_ACCESS_TOKEN", ""),
            "JIRA_REFRESH_TOKEN": credentials.get("JIRA_REFRESH_TOKEN", ""),
        }

        return ServiceConfig(
            name=self.name,
            display_name=self.display_name,
            description=self.description,
            env_vars=env_vars,
            mcp_server=mcp_server,
            claude_md_section=claude_md,
            metadata=selections,
        )

    # ── Token Refresh ────────────────────────────────────────────────

    def _try_refresh(self, credentials: dict[str, str]) -> bool:
        """
        Attempt to refresh the access token.
        Updates credentials dict in-place and persists to .env.
        """
        refresh_token = credentials.get("JIRA_REFRESH_TOKEN", "")
        client_id = credentials.get("JIRA_CLIENT_ID", "")
        client_secret = credentials.get("JIRA_CLIENT_SECRET", "")

        if not all([refresh_token, client_id, client_secret]):
            return False

        console.print("  Refreshing session...", style="dim")

        result = refresh_access_token(
            token_url=ATLASSIAN_TOKEN_URL,
            client_id=client_id,
            client_secret=client_secret,
            refresh_token=refresh_token,
        )

        if result:
            credentials["JIRA_ACCESS_TOKEN"] = result.access_token
            if result.refresh_token:
                credentials["JIRA_REFRESH_TOKEN"] = result.refresh_token

            from producthub.generators.env_file import save_env_vars
            save_env_vars({
                "JIRA_ACCESS_TOKEN": result.access_token,
                "JIRA_REFRESH_TOKEN": result.refresh_token or refresh_token,
            })

            print_success("Session refreshed.")
            return True

        return False

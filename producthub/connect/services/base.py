"""
Base service interface — every connector implements this.

To add a new service:
1. Create a new file in this directory (e.g., linear.py)
2. Subclass BaseService and implement all abstract methods
3. Register it in AVAILABLE_SERVICES in __init__.py

That's it. It will show up in `producthub connect` automatically.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ServiceConfig:
    """Output of a successful service setup."""

    name: str                                    # Internal ID: "jira"
    display_name: str                            # Human label: "Jira"
    description: str                             # One-liner for selection menu
    env_vars: dict[str, str]                     # Credentials to write to .env
    mcp_server: dict[str, Any]                   # MCP config block for Claude Code
    claude_md_section: str                       # Context block for CLAUDE.md
    metadata: dict[str, Any] = field(default_factory=dict)  # Discovered info


class BaseService(ABC):
    """
    Abstract base for all service connectors.

    The wizard calls these methods in order:
    1. collect_credentials()  — Guided interactive credential gathering
    2. validate()             — Live API test
    3. discover()             — Find available resources (projects, sheets, etc.)
    4. configure()            — Let user pick what to track
    5. generate_config()      — Produce the final ServiceConfig
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Internal identifier (e.g., 'jira')."""
        ...

    @property
    @abstractmethod
    def display_name(self) -> str:
        """Human-readable name (e.g., 'Jira')."""
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        """Short description for the selection menu."""
        ...

    @property
    @abstractmethod
    def required_env_vars(self) -> list[str]:
        """Environment variables this service needs."""
        ...

    @abstractmethod
    def collect_credentials(self) -> dict[str, str]:
        """
        Interactive credential collection with step-by-step guidance.
        Shows URLs, instructions, and collects tokens from the user.
        Returns dict of env var name → value.
        """
        ...

    @abstractmethod
    def validate(self, credentials: dict[str, str]) -> tuple[bool, str]:
        """
        Test credentials with a live API call.
        Returns (success: bool, detail_message: str).
        Example: (True, "3 projects accessible")
        """
        ...

    @abstractmethod
    def discover(self, credentials: dict[str, str]) -> dict[str, Any]:
        """
        After validation, discover available resources.
        Example: list Jira projects, count Intercom conversations.
        Returns metadata dict.
        """
        ...

    @abstractmethod
    def configure(self, credentials: dict[str, str], metadata: dict[str, Any]) -> dict[str, Any]:
        """
        Let user choose what to track from discovered resources.
        Example: which Jira projects, which Sheets.
        Returns user selections dict.
        """
        ...

    @abstractmethod
    def generate_config(
        self, credentials: dict[str, str], selections: dict[str, Any]
    ) -> ServiceConfig:
        """
        Produce the final ServiceConfig with all generated artifacts:
        - env_vars to store in .env
        - mcp_server config block
        - claude_md_section for CLAUDE.md context
        """
        ...

    def is_configured(self) -> bool:
        """Check if this service already has credentials in the environment."""
        import os
        return all(os.getenv(var) for var in self.required_env_vars)

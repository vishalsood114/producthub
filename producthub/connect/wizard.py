"""
The connection wizard — the heart of ProductHub.

Guides the user through selecting services, collecting credentials,
validating connections, and generating all config files.
"""

import os
import sys

from rich.console import Console
from InquirerPy import inquirer

from producthub.connect.services import AVAILABLE_SERVICES, SERVICE_MAP
from producthub.connect.services.base import ServiceConfig
from producthub.generators.mcp_config import generate_mcp_config, save_mcp_config
from producthub.generators.claude_md import generate_claude_md, save_claude_md
from producthub.generators.env_file import save_env_vars, load_existing_env
from producthub.utils.display import (
    print_header,
    print_status_table,
    print_step,
    print_setup_complete,
    print_success,
    print_error,
    print_info,
)

console = Console()


def run_wizard():
    """Main interactive setup flow."""
    print_header()

    # Load any existing config
    existing = load_existing_env()
    already_connected = [s for s in AVAILABLE_SERVICES if s.is_configured()]

    if already_connected:
        console.print("  [bold]Currently connected:[/bold]")
        for s in already_connected:
            console.print(f"  [green]✅[/green] {s.display_name}")
        console.print()

    # Service selection
    choices = [
        {
            "name": f"{s.display_name} — {s.description}",
            "value": s.name,
            "enabled": s.name not in [a.name for a in already_connected],
        }
        for s in AVAILABLE_SERVICES
    ]

    selected_names = inquirer.checkbox(
        message="Which services do you want to connect? (space to toggle, enter to confirm)",
        choices=choices,
    ).execute()

    if not selected_names:
        print_info("No services selected. Run 'producthub connect' again anytime.")
        return

    # Walk through each selected service
    configs: list[ServiceConfig] = []
    total = len(selected_names)

    for i, service_name in enumerate(selected_names, 1):
        service = SERVICE_MAP[service_name]
        print_step(i, total, f"Setting up {service.display_name}")

        # 1. Collect credentials
        credentials = service.collect_credentials()
        if not credentials:
            print_error(f"Skipping {service.display_name} — no credentials provided.")
            continue

        # 2. Validate
        success, detail = service.validate(credentials)
        if not success:
            retry = inquirer.confirm(
                message="Would you like to try again?",
                default=True,
            ).execute()

            if retry:
                credentials = service.collect_credentials()
                success, detail = service.validate(credentials)

            if not success:
                print_error(f"Skipping {service.display_name} — could not validate.")
                continue

        # 3. Discover resources
        metadata = service.discover(credentials)

        # 4. Configure (user picks what to track)
        selections = service.configure(credentials, metadata)

        # 5. Generate config
        config = service.generate_config(credentials, selections)
        configs.append(config)

    if not configs:
        print_error("No services were successfully configured.")
        sys.exit(1)

    # Include previously connected services (preserve them)
    for s in already_connected:
        if s.name not in [c.name for c in configs]:
            # Rebuild config from existing env vars
            existing_creds = {var: os.getenv(var, "") for var in s.required_env_vars}
            existing_config = s.generate_config(existing_creds, {})
            configs.append(existing_config)

    # Generate all output files
    console.print()
    console.rule("[bold]Generating configuration files[/bold]", style="cyan")
    console.print()

    # Save .env
    all_env_vars = {}
    for config in configs:
        all_env_vars.update(config.env_vars)
    save_env_vars(all_env_vars)
    print_success("Credentials saved to .env")

    # Save MCP config
    mcp_config = generate_mcp_config(configs)
    save_mcp_config(mcp_config)
    print_success("MCP config saved to .claude/mcp_config.json")

    # Save CLAUDE.md
    claude_md = generate_claude_md(configs)
    save_claude_md(claude_md)
    print_success("CLAUDE.md generated with context for all sources")

    # Final summary
    active_sources = [
        {"display_name": c.display_name, "details": c.metadata.get("details", "Connected")}
        for c in configs
    ]
    print_setup_complete(active_sources)


def run_status():
    """Check health of all configured services."""
    print_header()

    existing = load_existing_env()
    results = []

    for service in AVAILABLE_SERVICES:
        if service.is_configured():
            creds = {var: os.getenv(var, "") for var in service.required_env_vars}
            success, detail = service.validate(creds)
            results.append({
                "display_name": service.display_name,
                "status": "ready" if success else "error",
                "details": detail,
            })
        else:
            results.append({
                "display_name": service.display_name,
                "status": "skipped",
                "details": "Not configured",
            })

    print_status_table(results)

    active = sum(1 for r in results if r["status"] == "ready")
    if active:
        print_info(f"{active} service{'s' if active != 1 else ''} connected and healthy.")
    else:
        print_info("No services connected. Run 'producthub connect' to get started.")


def run_disconnect(service_name: str):
    """Remove a service's credentials and regenerate configs."""
    service_name = service_name.lower().replace(" ", "_")

    if service_name not in SERVICE_MAP:
        print_error(f"Unknown service: {service_name}")
        print_info(f"Available: {', '.join(SERVICE_MAP.keys())}")
        return

    service = SERVICE_MAP[service_name]

    if not service.is_configured():
        print_info(f"{service.display_name} is not currently connected.")
        return

    # Confirm
    confirm = inquirer.confirm(
        message=f"Disconnect {service.display_name}? This removes its credentials from .env.",
        default=False,
    ).execute()

    if not confirm:
        print_info("Cancelled.")
        return

    # Remove env vars
    from producthub.generators.env_file import remove_env_vars
    remove_env_vars(service.required_env_vars)
    print_success(f"Removed {service.display_name} credentials from .env")

    # Regenerate MCP config and CLAUDE.md without this service
    remaining = [s for s in AVAILABLE_SERVICES if s.is_configured() and s.name != service_name]
    remaining_configs = []
    for s in remaining:
        creds = {var: os.getenv(var, "") for var in s.required_env_vars}
        config = s.generate_config(creds, {})
        remaining_configs.append(config)

    if remaining_configs:
        mcp_config = generate_mcp_config(remaining_configs)
        save_mcp_config(mcp_config)
        claude_md = generate_claude_md(remaining_configs)
        save_claude_md(claude_md)
        print_success("MCP config and CLAUDE.md updated.")
    else:
        print_info("No remaining services. Config files cleared.")

    print_success(f"{service.display_name} disconnected.")

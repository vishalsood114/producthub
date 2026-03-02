"""
ProductHub CLI — Main entry point for all commands.

Commands:
    connect      Interactive guided setup for data sources
    status       Check connection health for all configured sources
    disconnect   Remove a connected service
    report       Generate a report using Claude Code
"""

import typer
from rich.console import Console

app = typer.Typer(
    name="producthub",
    help="🔭 Connect your product stack to Claude Code in minutes.",
    no_args_is_help=True,
    rich_markup_mode="rich",
)
console = Console()


@app.command()
def connect():
    """Interactive guided setup — pick services, paste tokens, done."""
    from producthub.connect.wizard import run_wizard

    run_wizard()


@app.command()
def status():
    """Check connection health for all configured sources."""
    from producthub.connect.wizard import run_status

    run_status()


@app.command()
def disconnect(
    service: str = typer.Argument(help="Service to disconnect (e.g., jira, intercom)"),
):
    """Remove a connected service and clean up its configuration."""
    from producthub.connect.wizard import run_disconnect

    run_disconnect(service)


@app.command()
def report(
    template: str = typer.Argument(help="Report template name (e.g., weekly_pulse)"),
):
    """Generate a report using a pre-built template via Claude Code."""
    from producthub.reports.runner import run_report

    run_report(template)


if __name__ == "__main__":
    app()

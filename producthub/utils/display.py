"""
Rich terminal display helpers for consistent, polished output.
"""

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

console = Console()


def print_header():
    """Print the ProductHub banner."""
    console.print()
    console.print(
        Panel(
            "[bold cyan]🔭 ProductHub[/bold cyan]\n"
            "[dim]Connect your product stack to Claude Code[/dim]",
            border_style="cyan",
            padding=(1, 2),
        )
    )
    console.print()


def print_status_table(results: list[dict]):
    """Print a formatted table of connection statuses."""
    table = Table(show_header=True, header_style="bold", padding=(0, 2))
    table.add_column("Source", style="bold")
    table.add_column("Status", justify="center")
    table.add_column("Details", style="dim")

    for r in results:
        if r["status"] == "ready":
            status = Text("✅ Ready", style="green")
        elif r["status"] == "error":
            status = Text("❌ Error", style="red")
        else:
            status = Text("⬚  Skipped", style="dim")

        table.add_row(r["display_name"], status, r.get("details", ""))

    console.print(table)
    console.print()


def print_success(message: str):
    console.print(f"  [green]✅[/green] {message}")


def print_error(message: str):
    console.print(f"  [red]❌[/red] {message}")


def print_warning(message: str):
    console.print(f"  [yellow]⚠️[/yellow]  {message}")


def print_info(message: str):
    console.print(f"  [cyan]ℹ[/cyan]  {message}")


def print_step(step_num: int, total: int, title: str):
    """Print a section header for a setup step."""
    console.print()
    console.rule(f"[bold]{title}[/bold] ({step_num} of {total})", style="cyan")
    console.print()


def print_setup_complete(active_sources: list[dict]):
    """Print the final success message with next steps."""
    console.print()
    console.rule("[bold green]Setup Complete![/bold green]", style="green")
    console.print()

    # Connected sources summary
    for src in active_sources:
        console.print(f"  [green]✅[/green] [bold]{src['display_name']}[/bold] — {src.get('details', 'Connected')}")

    console.print()
    console.print("  [dim]Files generated:[/dim]")
    console.print("  📄 .claude/mcp_config.json  — MCP server configuration")
    console.print("  📄 CLAUDE.md                — Context for Claude Code")
    console.print("  🔒 .env                     — Your credentials (gitignored)")

    console.print()
    console.rule(style="dim")
    console.print()
    console.print("  [bold]What's next?[/bold] Start Claude Code and just ask questions:")
    console.print()
    console.print("  [cyan]$ claude[/cyan]")
    console.print()

    prompts = [
        "What did the team ship this week?",
        "What are the top customer complaints and are any linked to Jira tickets?",
        "Give me a weekly product pulse report",
    ]
    panel_text = "\n".join(f'  [italic]"{p}"[/italic]' for p in prompts)
    console.print(Panel(panel_text, title="Try these prompts", border_style="cyan", padding=(1, 2)))
    console.print()

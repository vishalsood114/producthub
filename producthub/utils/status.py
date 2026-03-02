"""Status command — check health of all connections."""

import asyncio
from rich.console import Console
from rich.table import Table
from producthub.connect.services import get_all_services
from producthub.generators.env_file import load_existing_env
from producthub.utils.display import print_header

console = Console()


def show_status():
    asyncio.run(_show_status_async())


async def _show_status_async():
    print_header()
    env = load_existing_env()

    table = Table(show_header=True, header_style="bold", title="Connection Status")
    table.add_column("Source", style="cyan", min_width=18)
    table.add_column("Status", min_width=12)
    table.add_column("Details")

    connected = 0
    for svc in get_all_services():
        if svc.is_configured(env):
            try:
                creds = svc.extract_credentials(env)
                ok, detail = await svc.validate(creds)
                if ok:
                    table.add_row(svc.display_name, "[green]✅ Active[/green]", detail)
                    connected += 1
                else:
                    table.add_row(svc.display_name, "[yellow]⚠️ Error[/yellow]", detail)
            except Exception as e:
                table.add_row(svc.display_name, "[yellow]⚠️ Error[/yellow]", str(e)[:50])
        else:
            table.add_row(svc.display_name, "[dim]◻️ Not set[/dim]", "")

    console.print()
    console.print(table)
    console.print()
    if connected:
        console.print(f"[green]{connected} service(s) active.[/green] Run [bold]claude[/bold] to start querying.")
    else:
        console.print("[yellow]No services connected. Run [bold]producthub connect[/bold].[/yellow]")
    console.print()

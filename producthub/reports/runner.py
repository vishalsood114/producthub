"""
Report runner — invokes Claude Code with a report template.

This is the thin wrapper that lets users run:
    producthub report weekly_pulse

Under the hood it calls Claude Code in non-interactive mode
with a structured prompt based on the template.
"""

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from rich.console import Console
from producthub.utils.display import print_success, print_error, print_info

console = Console()


def run_report(template_name: str):
    """Generate a report by invoking Claude Code with a template."""

    # Find the template
    template_dir = Path(__file__).parent.parent.parent / "templates"
    template_path = template_dir / f"{template_name}.md"

    if not template_path.exists():
        print_error(f"Template not found: {template_name}")
        available = [f.stem for f in template_dir.glob("*.md") if f.stem != "TEMPLATE_GUIDE"]
        if available:
            print_info(f"Available templates: {', '.join(available)}")
        return

    # Read template
    template_content = template_path.read_text()

    # Build the prompt for Claude Code
    today = datetime.now().strftime("%Y-%m-%d")
    report_filename = f"{template_name}_{today}.md"

    prompt = f"""Read and follow the report template below. Query all required data sources
via MCP tools, analyze the data, and generate the report.

Save the output to reports/{report_filename}

--- TEMPLATE START ---
{template_content}
--- TEMPLATE END ---

Generate this report now. Be specific with numbers and cross-reference across sources.
"""

    console.print(f"\n  🔭 Generating [bold]{template_name}[/bold] report...")
    console.print(f"  [dim]This may take a minute while Claude queries your data sources.[/dim]\n")

    # Check if claude CLI is available
    claude_path = subprocess.run(
        ["which", "claude"], capture_output=True, text=True
    )

    if claude_path.returncode != 0:
        print_error("Claude Code CLI not found.")
        print_info("Install it: https://docs.anthropic.com/en/docs/claude-code")
        print_info("Or use Claude Code directly with the prompt from the template.")
        return

    # Invoke Claude Code
    try:
        result = subprocess.run(
            ["claude", "-p", prompt, "--output-format", "text"],
            capture_output=True,
            text=True,
            timeout=300,  # 5 minute timeout
        )

        if result.returncode == 0:
            # Ensure reports directory exists
            reports_dir = Path.cwd() / "reports"
            reports_dir.mkdir(exist_ok=True)

            # Save output if Claude didn't already
            report_path = reports_dir / report_filename
            if not report_path.exists() and result.stdout:
                report_path.write_text(result.stdout)

            print_success(f"Report saved to reports/{report_filename}")
        else:
            print_error("Claude Code returned an error.")
            if result.stderr:
                console.print(f"  [dim]{result.stderr[:500]}[/dim]")

    except subprocess.TimeoutExpired:
        print_error("Report generation timed out after 5 minutes.")
    except Exception as e:
        print_error(f"Error running Claude Code: {e}")

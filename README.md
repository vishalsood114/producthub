# 🔭 ProductHub

**Connect your product stack to Claude Code in minutes, not hours.**

ProductHub removes the friction of wiring up Jira, Intercom, Google Sheets, and more to Claude Code — so any PM can query their product data in natural language.

## The Problem

Connecting Jira to Claude Code today means learning what MCP is, finding the right server package, manually creating API tokens across 3 different admin panels, writing JSON config by hand, debugging auth errors, setting up Google service accounts, sharing sheets with cryptic robot emails...

**For most PMs, that's a full afternoon of frustration — if they get it working at all.**

## The Solution

```bash
pip install producthub
producthub connect
```

ProductHub walks you through everything — step by step, with direct links to every settings page. Then you just open Claude Code and start asking questions.

```bash
claude
```

> "What did the team ship this week?"

> "What are the top customer complaints and are any linked to Jira tickets?"

> "Give me a weekly product pulse report"

> "Which features have the most support tickets but no Jira priority?"

> "Draft a sprint review for leadership"

**That's it. No commands to memorize. No config files to write. No MCP to learn.**

## Quick Start

### 1. Install

```bash
pip install producthub
```

### 2. Connect your tools

```bash
producthub connect
```

Follow the guided setup — ProductHub walks you through getting each API token with step-by-step instructions, validates every connection live, and generates all config files automatically.

### 3. Start asking questions

```bash
claude
```

Claude Code now has live access to your product data via MCP. Ask anything.

## Supported Services

| Service | What You Can Ask |
|---------|-----------------|
| **Jira** | Sprint progress, blockers, velocity, story status, delivery timelines |
| **Intercom** | Customer complaints, support themes, sentiment, volume trends |
| **Google Sheets** | KPIs, trackers, roadmaps — any spreadsheet data |
| **Google Analytics** | Traffic, conversions, user behavior, page views |
| **Mixpanel** | Funnels, retention, feature adoption, event analysis |
| **Slack** | Post reports to channels |
| More coming | [Request a service →](../../issues) |

## Pre-Built Reports

Don't know what to ask? Start with a ready-made report:

```bash
producthub report weekly_pulse       # Monday morning cross-source briefing
producthub report sprint_review      # End-of-sprint delivery recap
producthub report exec_brief         # 4-bullet leadership summary
```

These are starting points — the real power is the open-ended prompting.

## Commands

```bash
producthub connect       # Guided setup — add services interactively
producthub status        # Check connection health for all sources
producthub disconnect    # Remove a service cleanly
producthub report        # Generate a report from a template
```

## How It Works

ProductHub generates three files that make Claude Code work as a product intelligence engine:

1. **`.env`** — Your credentials (gitignored, never committed)
2. **`.claude/mcp_config.json`** — MCP server definitions so Claude Code can connect to your tools
3. **`CLAUDE.md`** — Tailored context describing your specific setup, projects, sheets, and how to use them effectively

The CLAUDE.md is the secret sauce. It's dynamically generated based on which services you connected, which Jira projects you picked, which sheets you shared. It gives Claude Code the context to act as an expert product analyst who knows *your* stack.

## Adding More Services Later

```bash
producthub connect     # Re-run anytime — it detects existing connections
producthub status      # Check what's connected and healthy
```

## Requirements

- Python 3.10+
- [Claude Code](https://docs.anthropic.com/en/docs/claude-code) installed
- API tokens for your data sources (the wizard helps you create these)

## Why I Built This

After years of leading product at Apple Pay and Amazon Checkout, I've seen how much time product teams lose to manual reporting across fragmented tool stacks. The data exists. The analysis patterns are repeatable. But the setup to actually connect everything is brutal.

ProductHub started as a personal automation and became an open framework because the problem is universal — PMs need cross-platform intelligence, not more dashboards.

## Contributing

The most impactful way to contribute is adding new service connectors. Each service is a single Python file implementing a clean interface. See [Adding a Service](docs/adding-a-service.md).

## License

MIT

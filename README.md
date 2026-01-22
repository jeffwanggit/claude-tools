# Claude Code Tools

A collection of beautiful CLI tools to analyze and browse your Claude Code data stored in `~/.claude`.

![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)

## Overview

These tools help you:
- **Search** through all your Claude Code conversations
- **Analyze** your usage patterns and estimate API costs
- **Browse** and export session transcripts

No external dependencies required - uses only Python standard library.

---

## Installation

```bash
# Clone or copy to any directory
cd /path/to/claude-tools

# Make scripts executable (optional)
chmod +x claude_*.py

# Run directly with Python
python claude_history.py --help
```

---

## Tools

### 1. claude_history.py - Message Search

Search and browse your Claude Code message history.

```bash
# List recent messages
python claude_history.py list
python claude_history.py list --limit 50

# Search all messages
python claude_history.py search "terraform"
python claude_history.py search "bug fix"

# Filter by project
python claude_history.py search "deploy" --project myapp

# Filter by date
python claude_history.py search "error" --days 7
python claude_history.py search "config" --from 2026-01-01 --to 2026-01-15

# Deep search (slower, searches full session files)
python claude_history.py search "function" --deep

# Search by role (requires --deep)
python claude_history.py search "error" --deep --role assistant  # Claude's responses only
python claude_history.py search "fix this" --deep --role user    # Your messages only
python claude_history.py search "bug" --deep --role all          # Both (default)
```

**Example Output:**
```
╭─────────────────────────────────────────────────────────────────╮
│               Search Results for "terraform"                    │
│                        12 matches                               │
╰─────────────────────────────────────────────────────────────────╯

┌─ 2026-01-07 21:46 ─────────────────────────────────────────────┐
│ Session: bbb25a9f │ Project: my-infrastructure                 │
│ Branch: main                                                   │
├────────────────────────────────────────────────────────────────┤
│ "look at my repo and check the terraform configuration..."     │
└────────────────────────────────────────────────────────────────┘
```

---

### 2. claude_stats.py - Usage Analytics

Analyze your Claude Code usage patterns and estimate API costs.

```bash
# Full summary (default)
python claude_stats.py
python claude_stats.py summary

# Detailed cost breakdown
python claude_stats.py cost

# Daily activity chart
python claude_stats.py daily

# Hourly distribution (find your peak productivity hours)
python claude_stats.py hourly

# Usage breakdown by project
python claude_stats.py by-project
```

**Example Output:**
```
╭─────────────────────────────────────────────────────────────────╮
│                    Claude Code Usage Stats                      │
│                  2026-01-06 to 2026-01-21                       │
╰─────────────────────────────────────────────────────────────────╯

  Sessions      40          Messages     2,513
  Tool Calls    597         Projects     4

╭─ Token Usage by Model ──────────────────────────────────────────╮
│                                                                 │
│  Claude Opus 4.5                                                │
│    Input       465,992      ████████████████████  $6.99        │
│    Output      298,836      █████████████         $22.41       │
│    Cache Read  95,237,570   ████████████████████  $178.57      │
│                                                                 │
╰─────────────────────────────────────────────────────────────────╯

╭─ Estimated Cost ────────────────────────────────────────────────╮
│    Total:  $228.69                                              │
│                                                                 │
│    Note: Based on Anthropic API pricing. Claude Code           │
│    subscription pricing may differ.                            │
╰─────────────────────────────────────────────────────────────────╯
```

---

### 3. claude_sessions.py - Session Browser

Browse, search, and export your Claude Code sessions.

```bash
# List all sessions
python claude_sessions.py list
python claude_sessions.py list --all

# Filter by project
python claude_sessions.py list --project myapp

# Filter by git branch
python claude_sessions.py list --branch develop
python claude_sessions.py list --branch feature/

# Filter by date
python claude_sessions.py list --days 7
python claude_sessions.py list --from 2026-01-01

# View session details (use partial ID)
python claude_sessions.py show 69b8ff75

# Search sessions by summary
python claude_sessions.py search "model training"
python claude_sessions.py search "bug fix"

# Export session to markdown
python claude_sessions.py export 69b8ff75
python claude_sessions.py export 69b8ff75 -o session.md

# Export session to JSON
python claude_sessions.py export 69b8ff75 --json
python claude_sessions.py export 69b8ff75 --json -o session.json
```

**Example Output:**
```
╭─────────────────────────────────────────────────────────────────╮
│                      Claude Code Sessions                       │
│                       40 sessions total                         │
╰─────────────────────────────────────────────────────────────────╯

  ID        Date        Msgs  Branch              Summary
  ────────  ──────────  ────  ──────────────────  ─────────────────────
  503b5178  2026-01-21     6  develop             Model Training DAG...
  02d55ded  2026-01-20    10  develop             Airflow Drift Detect...
  69b8ff75  2026-01-16    17  develop             Dynamic ECS CPU/Mem...

╭─ Projects ──────────────────────────────────────────────────────╮
│  my-ml-service-dags           28 sessions  (70%)               │
│  my-ml-service                 8 sessions  (20%)               │
│  core-infra                    3 sessions  (7.5%)              │
╰─────────────────────────────────────────────────────────────────╯
```

---

## Data Sources

These tools read from the following files in `~/.claude`:

| File | Description |
|------|-------------|
| `history.jsonl` | Global message history index (user prompts only) |
| `stats-cache.json` | Usage statistics and token counts |
| `projects/*/sessions-index.json` | Session metadata per project |
| `projects/*/*.jsonl` | Full conversation transcripts (user + assistant + tools) |

**Note on `--deep` search:** The basic search uses `history.jsonl` which only contains your prompts. Use `--deep` to search through full session files, which includes Claude's responses. This is slower but necessary for searching by `--role assistant`.

---

## Command Reference

### claude_history.py

| Command | Description |
|---------|-------------|
| `list` | List recent messages |
| `search <pattern>` | Search messages (supports regex) |

| Flag | Description |
|------|-------------|
| `--project, -p` | Filter by project name |
| `--days, -d` | Show last N days |
| `--from` | Start date (YYYY-MM-DD) |
| `--to` | End date (YYYY-MM-DD) |
| `--limit, -l` | Max results (default: 20) |
| `--deep` | Deep search through session files |
| `--role, -r` | Filter by role: `user`, `assistant`, or `all` (requires `--deep`) |

### claude_stats.py

| Command | Description |
|---------|-------------|
| `summary` | Full usage summary (default) |
| `cost` | Detailed cost breakdown |
| `daily` | Daily activity chart |
| `hourly` | Hourly distribution |
| `by-project` | Usage by project |

### claude_sessions.py

| Command | Description |
|---------|-------------|
| `list` | List sessions |
| `show <id>` | Show session details |
| `export <id>` | Export session |
| `search <query>` | Search by summary |

| Flag | Description |
|------|-------------|
| `--project, -p` | Filter by project name |
| `--branch, -b` | Filter by git branch |
| `--days, -d` | Show last N days |
| `--from` | Start date (YYYY-MM-DD) |
| `--to` | End date (YYYY-MM-DD) |
| `--all, -a` | Show all results |
| `--limit, -l` | Max results |
| `--json` | Export as JSON (default: markdown) |
| `--output, -o` | Output file path |

---

## Cost Estimation

The `claude_stats.py cost` command estimates API costs using Anthropic's published pricing:

| Model | Input | Output | Cache Read | Cache Write |
|-------|-------|--------|------------|-------------|
| Claude Opus 4.5 | $15/1M | $75/1M | $1.875/1M | $18.75/1M |
| Claude Sonnet 4.5 | $3/1M | $15/1M | $0.30/1M | $3.75/1M |

**Note:** These are API prices. Claude Code subscription pricing may differ.

---

## Requirements

- Python 3.8 or higher
- No external dependencies (uses only standard library)

---

## File Structure

```
claude-tools/
├── README.md
├── claude_history.py      # Message search tool
├── claude_stats.py        # Usage analytics tool
├── claude_sessions.py     # Session browser tool
└── lib/
    ├── __init__.py
    └── common.py          # Shared utilities
```

---

## Tips

1. **Use partial session IDs** - You only need the first 8 characters:
   ```bash
   python claude_sessions.py show 69b8ff75
   ```

2. **Combine filters** - Stack multiple filters:
   ```bash
   python claude_sessions.py list --project myapp --branch develop --days 7
   ```

3. **Export for documentation** - Create session transcripts:
   ```bash
   python claude_sessions.py export abc123 -o docs/session-notes.md
   ```

4. **Find your productive hours** - Check when you work best:
   ```bash
   python claude_stats.py hourly
   ```

5. **Track costs over time** - Monitor your usage:
   ```bash
   python claude_stats.py cost
   ```

6. **Search Claude's responses** - Find something Claude said:
   ```bash
   python claude_history.py search "authentication" --deep --role assistant
   ```

---

## License

MIT License - Feel free to modify and distribute.

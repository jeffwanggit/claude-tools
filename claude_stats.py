#!/usr/bin/env python3
"""
Claude Stats - Usage analytics and cost estimation for Claude Code

A beautiful CLI tool to analyze your Claude Code usage patterns,
token consumption, and estimate API costs.

Usage:
    python claude_stats.py                    # Full summary (default)
    python claude_stats.py summary            # Same as above
    python claude_stats.py cost               # Detailed cost breakdown
    python claude_stats.py daily              # Daily activity chart
    python claude_stats.py hourly             # Hourly distribution
"""

import argparse
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

# Add lib to path
sys.path.insert(0, str(Path(__file__).parent))

from lib.common import (
    Colors, Box,
    get_claude_dir, get_all_projects, get_project_name,
    load_json, load_jsonl,
    format_timestamp, format_timestamp_date, format_number, format_tokens, format_cost,
    parse_timestamp,
    print_header, print_section, print_section_end,
    print_box_line, print_empty_box_line, print_table,
    get_terminal_width, get_display_width, make_bar, get_all_sessions_index
)


# ══════════════════════════════════════════════════════════════════════════════
# PRICING CONSTANTS (Anthropic API pricing as of 2024)
# ══════════════════════════════════════════════════════════════════════════════

PRICING = {
    'claude-opus-4-5-20251101': {
        'name': 'Claude Opus 4.5',
        'input': 15.00 / 1_000_000,      # $15 per 1M tokens
        'output': 75.00 / 1_000_000,     # $75 per 1M tokens
        'cache_read': 0.50 / 1_000_000,  # ~$0.50 per 1M tokens (estimated from actual usage)
        'cache_write': 0.00 / 1_000_000, # Not charged separately
    },
    'claude-sonnet-4-5-20250929': {
        'name': 'Claude Sonnet 4.5',
        'input': 3.00 / 1_000_000,       # $3 per 1M tokens
        'output': 15.00 / 1_000_000,     # $15 per 1M tokens
        'cache_read': 0.10 / 1_000_000,  # ~$0.10 per 1M tokens (estimated)
        'cache_write': 0.00 / 1_000_000, # Not charged separately
    },
    # Fallback for unknown models (use Sonnet pricing)
    'default': {
        'name': 'Unknown Model',
        'input': 3.00 / 1_000_000,
        'output': 15.00 / 1_000_000,
        'cache_read': 0.10 / 1_000_000,
        'cache_write': 0.00 / 1_000_000,
    }
}


# ══════════════════════════════════════════════════════════════════════════════
# DATA LOADING
# ══════════════════════════════════════════════════════════════════════════════

def load_stats_cache() -> dict:
    """Load the stats-cache.json file."""
    stats_path = get_claude_dir() / 'stats-cache.json'
    return load_json(stats_path) or {}


def get_model_pricing(model_id: str) -> dict:
    """Get pricing for a model ID."""
    if model_id in PRICING:
        return PRICING[model_id]
    # Try partial match
    for key in PRICING:
        if key in model_id or model_id in key:
            return PRICING[key]
    return PRICING['default']


def calculate_model_costs(model_usage: dict) -> dict:
    """Calculate costs for model usage data."""
    costs = {}

    for model_id, usage in model_usage.items():
        pricing = get_model_pricing(model_id)

        input_tokens = usage.get('inputTokens', 0)
        output_tokens = usage.get('outputTokens', 0)
        cache_read = usage.get('cacheReadInputTokens', usage.get('cacheReadTokens', 0))
        cache_write = usage.get('cacheCreationInputTokens', usage.get('cacheCreationTokens', 0))

        input_cost = input_tokens * pricing['input']
        output_cost = output_tokens * pricing['output']
        cache_read_cost = cache_read * pricing['cache_read']
        cache_write_cost = cache_write * pricing['cache_write']

        costs[model_id] = {
            'name': pricing['name'],
            'input_tokens': input_tokens,
            'output_tokens': output_tokens,
            'cache_read_tokens': cache_read,
            'cache_write_tokens': cache_write,
            'input_cost': input_cost,
            'output_cost': output_cost,
            'cache_read_cost': cache_read_cost,
            'cache_write_cost': cache_write_cost,
            'total_cost': input_cost + output_cost + cache_read_cost + cache_write_cost,
        }

    return costs


def get_daily_activity(stats: dict) -> dict:
    """Extract daily activity from stats, converting list to dict keyed by date."""
    daily_list = stats.get('dailyActivity', [])
    if isinstance(daily_list, list):
        # Convert list to dict keyed by date
        return {item['date']: {
            'messages': item.get('messageCount', 0),
            'sessions': item.get('sessionCount', 0),
            'toolCalls': item.get('toolCallCount', 0),
        } for item in daily_list if 'date' in item}
    return daily_list


def get_hourly_distribution(stats: dict) -> dict:
    """Extract hourly distribution from stats."""
    return stats.get('hourCounts', {})


def get_project_stats() -> dict:
    """Calculate statistics per project."""
    project_stats = {}

    for project_dir in get_all_projects():
        project_name = get_project_name(project_dir)
        index_path = project_dir / 'sessions-index.json'
        index_data = load_json(index_path) or {}

        entries = index_data.get('entries', [])
        total_messages = sum(e.get('messageCount', 0) for e in entries)

        project_stats[project_name] = {
            'sessions': len(entries),
            'messages': total_messages,
            'full_path': str(project_dir),
        }

    return project_stats


# ══════════════════════════════════════════════════════════════════════════════
# DISPLAY FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def display_summary():
    """Display full usage summary."""
    width = get_display_width()
    stats = load_stats_cache()

    # Calculate date range
    daily = get_daily_activity(stats)
    dates = sorted(daily.keys())
    if dates:
        date_range = f'{dates[0]} to {dates[-1]}'
    else:
        date_range = 'No data'

    print_header('Claude Code Usage Stats', date_range, width)
    print()

    # Quick stats row
    total_sessions = stats.get('totalSessions', 0)
    total_messages = stats.get('totalMessages', 0)

    # Count tool calls from daily activity
    total_tools = sum(d.get('toolCalls', 0) for d in daily.values())

    # Count projects
    project_count = len(get_all_projects())

    print(f'  {Colors.BOLD}Sessions{Colors.RESET}      {Colors.CYAN}{format_number(total_sessions)}{Colors.RESET}          '
          f'{Colors.BOLD}Messages{Colors.RESET}     {Colors.CYAN}{format_number(total_messages)}{Colors.RESET}')
    print(f'  {Colors.BOLD}Tool Calls{Colors.RESET}    {Colors.CYAN}{format_number(total_tools)}{Colors.RESET}          '
          f'{Colors.BOLD}Projects{Colors.RESET}     {Colors.CYAN}{project_count}{Colors.RESET}')

    # Token usage section
    model_usage = stats.get('modelUsage', {})
    if model_usage:
        costs = calculate_model_costs(model_usage)

        print_section('Token Usage by Model', width)
        print_empty_box_line(width)

        max_tokens = 0
        for model_data in costs.values():
            for key in ['input_tokens', 'output_tokens', 'cache_read_tokens', 'cache_write_tokens']:
                max_tokens = max(max_tokens, model_data.get(key, 0))

        for model_id, data in costs.items():
            model_name = data['name']
            print_box_line(f'{Colors.BOLD}{model_name}{Colors.RESET}', width)

            # Input tokens
            input_bar = make_bar(data['input_tokens'], max_tokens, 18, color=Colors.GREEN)
            print_box_line(
                f"  Input       {format_tokens(data['input_tokens']):>10}  {input_bar}  {Colors.YELLOW}{format_cost(data['input_cost'])}{Colors.RESET}",
                width
            )

            # Output tokens
            output_bar = make_bar(data['output_tokens'], max_tokens, 18, color=Colors.BLUE)
            print_box_line(
                f"  Output      {format_tokens(data['output_tokens']):>10}  {output_bar}  {Colors.YELLOW}{format_cost(data['output_cost'])}{Colors.RESET}",
                width
            )

            # Cache read
            if data['cache_read_tokens'] > 0:
                cache_bar = make_bar(data['cache_read_tokens'], max_tokens, 18, color=Colors.CYAN)
                print_box_line(
                    f"  Cache Read  {format_tokens(data['cache_read_tokens']):>10}  {cache_bar}  {Colors.YELLOW}{format_cost(data['cache_read_cost'])}{Colors.RESET}",
                    width
                )

            # Cache write
            if data['cache_write_tokens'] > 0:
                write_bar = make_bar(data['cache_write_tokens'], max_tokens, 18, color=Colors.MAGENTA)
                print_box_line(
                    f"  Cache Write {format_tokens(data['cache_write_tokens']):>10}  {write_bar}  {Colors.YELLOW}{format_cost(data['cache_write_cost'])}{Colors.RESET}",
                    width
                )

            print_empty_box_line(width)

        print_section_end(width)

    # Total cost section
    if model_usage:
        total_cost = sum(c['total_cost'] for c in costs.values())

        print_section('Estimated Cost', width)
        print_empty_box_line(width)
        print_box_line(f'    {Colors.BOLD}Total:  {Colors.BRIGHT_GREEN}{format_cost(total_cost)}{Colors.RESET}', width)
        print_empty_box_line(width)
        print_box_line(f'{Colors.DIM}Based on Anthropic API pricing (estimates may vary).{Colors.RESET}', width)
        print_empty_box_line(width)
        print_section_end(width)

    # Daily activity preview
    display_daily_compact(width)

    # Peak hours preview
    display_hourly_compact(width)

    print()


def display_daily_compact(width: int = None):
    """Display compact daily activity chart."""
    if width is None:
        width = get_display_width()

    stats = load_stats_cache()
    daily = get_daily_activity(stats)

    if not daily:
        return

    # Get last 14 days
    dates = sorted(daily.keys())[-14:]
    if not dates:
        return

    print_section('Daily Activity (Last 14 Days)', width)
    print_empty_box_line(width)

    max_msgs = max(daily[d].get('messages', 0) for d in dates)

    for date in dates:
        data = daily[date]
        msgs = data.get('messages', 0)

        # Format date nicely
        try:
            dt = datetime.strptime(date, '%Y-%m-%d')
            date_str = dt.strftime('%b %d')
        except ValueError:
            date_str = date

        if msgs == 0:
            print_box_line(f'  {date_str}  {Colors.DIM}(no activity){Colors.RESET}', width)
        else:
            bar = make_bar(msgs, max_msgs, 30, color=Colors.GREEN)
            print_box_line(f'  {date_str}  {bar}  {Colors.CYAN}{msgs:>4} msgs{Colors.RESET}', width)

    print_empty_box_line(width)
    print_section_end(width)


def display_hourly_compact(width: int = None):
    """Display compact hourly distribution."""
    if width is None:
        width = get_display_width()

    stats = load_stats_cache()
    hourly = get_hourly_distribution(stats)

    if not hourly:
        return

    # Convert to list of (hour, count) and find peak hours
    hour_data = []
    for hour_str, count in hourly.items():
        try:
            hour = int(hour_str)
            hour_data.append((hour, count))
        except ValueError:
            continue

    if not hour_data:
        return

    hour_data.sort(key=lambda x: x[1], reverse=True)
    max_count = hour_data[0][1] if hour_data else 0
    peak_hour = hour_data[0][0] if hour_data else 0

    # Show top 5 hours
    print_section('Peak Hours', width)
    print_empty_box_line(width)

    for hour, count in hour_data[:5]:
        hour_str = f'{hour:02d}:00'
        bar = make_bar(count, max_count, 20, color=Colors.CYAN)
        peak_marker = f'{Colors.BRIGHT_YELLOW}(peak){Colors.RESET}' if hour == peak_hour else ''
        print_box_line(f'  {hour_str}  {bar}  {Colors.GREEN}{count:>3} sessions{Colors.RESET} {peak_marker}', width)

    print_empty_box_line(width)
    print_section_end(width)


def display_cost_breakdown():
    """Display detailed cost breakdown."""
    width = get_display_width()
    stats = load_stats_cache()
    model_usage = stats.get('modelUsage', {})

    if not model_usage:
        print_header('Cost Breakdown', 'No usage data', width)
        return

    costs = calculate_model_costs(model_usage)
    total_cost = sum(c['total_cost'] for c in costs.values())

    print_header('Claude Code Cost Breakdown', f'Total: {format_cost(total_cost)}', width)
    print()

    for model_id, data in costs.items():
        print_section(data['name'], width)
        print_empty_box_line(width)

        rows = [
            ['Input Tokens', format_tokens(data['input_tokens']), format_cost(data['input_cost'])],
            ['Output Tokens', format_tokens(data['output_tokens']), format_cost(data['output_cost'])],
            ['Cache Read', format_tokens(data['cache_read_tokens']), format_cost(data['cache_read_cost'])],
            ['Cache Write', format_tokens(data['cache_write_tokens']), format_cost(data['cache_write_cost'])],
            ['', '', ''],
            [f'{Colors.BOLD}Subtotal{Colors.RESET}', '', f'{Colors.BOLD}{format_cost(data["total_cost"])}{Colors.RESET}'],
        ]

        for row in rows:
            if row[0]:
                print_box_line(f'  {row[0]:<15} {row[1]:>12}  {Colors.YELLOW}{row[2]:>10}{Colors.RESET}', width)
            else:
                print_box_line('  ' + '─' * 40, width)

        print_empty_box_line(width)
        print_section_end(width)

    # Pricing reference
    print()
    print(f'  {Colors.DIM}Pricing (per 1M tokens):{Colors.RESET}')
    print(f'  {Colors.DIM}  Opus:   $15 input, $75 output, ~$0.50 cache read{Colors.RESET}')
    print(f'  {Colors.DIM}  Sonnet: $3 input, $15 output, ~$0.10 cache read{Colors.RESET}')
    print()


def display_daily_activity():
    """Display full daily activity chart."""
    width = get_display_width()
    stats = load_stats_cache()
    daily = get_daily_activity(stats)

    if not daily:
        print_header('Daily Activity', 'No data', width)
        return

    dates = sorted(daily.keys())
    total_days = len(dates)
    total_msgs = sum(d.get('messages', 0) for d in daily.values())

    print_header('Claude Code Daily Activity', f'{total_days} days, {format_number(total_msgs)} messages', width)
    print()

    max_msgs = max(daily[d].get('messages', 0) for d in dates)

    for date in dates:
        data = daily[date]
        msgs = data.get('messages', 0)
        sessions = data.get('sessions', 0)
        tools = data.get('toolCalls', 0)

        try:
            dt = datetime.strptime(date, '%Y-%m-%d')
            date_str = dt.strftime('%a %b %d')
        except ValueError:
            date_str = date

        if msgs == 0:
            print(f'  {Colors.DIM}{date_str:>12}  (no activity){Colors.RESET}')
        else:
            bar = make_bar(msgs, max_msgs, 25, color=Colors.GREEN)
            print(f'  {date_str:>12}  {bar}  {Colors.CYAN}{msgs:>4}{Colors.RESET} msgs  '
                  f'{Colors.DIM}({sessions} sessions, {tools} tools){Colors.RESET}')

    print()


def display_hourly_activity():
    """Display full hourly activity distribution."""
    width = get_display_width()
    stats = load_stats_cache()
    hourly = get_hourly_distribution(stats)

    if not hourly:
        print_header('Hourly Distribution', 'No data', width)
        return

    total_sessions = sum(hourly.values())

    print_header('Claude Code Hourly Distribution', f'{total_sessions} total sessions', width)
    print()

    # Convert to sorted list
    hour_data = []
    for hour_str, count in hourly.items():
        try:
            hour = int(hour_str)
            hour_data.append((hour, count))
        except ValueError:
            continue

    hour_data.sort(key=lambda x: x[0])
    max_count = max(c for _, c in hour_data) if hour_data else 0
    peak_hour = max(hour_data, key=lambda x: x[1])[0] if hour_data else 0

    for hour, count in hour_data:
        hour_str = f'{hour:02d}:00'
        bar = make_bar(count, max_count, 30, color=Colors.CYAN)
        peak_marker = f' {Colors.BRIGHT_YELLOW}← peak{Colors.RESET}' if hour == peak_hour else ''

        if count == 0:
            print(f'  {hour_str}  {Colors.DIM}·{Colors.RESET}')
        else:
            print(f'  {hour_str}  {bar}  {Colors.GREEN}{count:>3}{Colors.RESET} sessions{peak_marker}')

    print()
    print(f'  {Colors.DIM}Your most productive hour: {peak_hour:02d}:00{Colors.RESET}')
    print()


def display_by_project():
    """Display usage breakdown by project."""
    width = get_display_width()
    project_stats = get_project_stats()

    if not project_stats:
        print_header('Usage by Project', 'No projects found', width)
        return

    total_sessions = sum(p['sessions'] for p in project_stats.values())
    total_messages = sum(p['messages'] for p in project_stats.values())

    print_header('Claude Code Usage by Project', f'{len(project_stats)} projects', width)
    print()

    # Sort by sessions descending
    sorted_projects = sorted(project_stats.items(), key=lambda x: x[1]['sessions'], reverse=True)
    max_sessions = sorted_projects[0][1]['sessions'] if sorted_projects else 0

    for project_name, data in sorted_projects:
        sessions = data['sessions']
        messages = data['messages']
        pct = (sessions / total_sessions * 100) if total_sessions > 0 else 0

        bar = make_bar(sessions, max_sessions, 20, color=Colors.GREEN)
        print(f'  {Colors.CYAN}{project_name:<30}{Colors.RESET}')
        print(f'    {bar}  {Colors.BOLD}{sessions:>3}{Colors.RESET} sessions ({pct:.1f}%)  '
              f'{Colors.DIM}{messages} msgs{Colors.RESET}')
        print()

    print(f'  {Colors.DIM}Total: {total_sessions} sessions, {format_number(total_messages)} messages{Colors.RESET}')
    print()


# ══════════════════════════════════════════════════════════════════════════════
# MAIN & CLI
# ══════════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description='Claude Code usage analytics and cost estimation',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                    Show full usage summary
  %(prog)s summary            Same as above
  %(prog)s cost               Detailed cost breakdown
  %(prog)s daily              Daily activity chart
  %(prog)s hourly             Hourly distribution
  %(prog)s by-project         Usage by project
        """
    )

    parser.add_argument('command', nargs='?', default='summary',
                        choices=['summary', 'cost', 'daily', 'hourly', 'by-project'],
                        help='Command (default: summary)')

    args = parser.parse_args()

    if args.command == 'summary':
        display_summary()
    elif args.command == 'cost':
        display_cost_breakdown()
    elif args.command == 'daily':
        display_daily_activity()
    elif args.command == 'hourly':
        display_hourly_activity()
    elif args.command == 'by-project':
        display_by_project()
    else:
        display_summary()


if __name__ == '__main__':
    main()

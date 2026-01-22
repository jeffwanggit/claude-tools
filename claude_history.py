#!/usr/bin/env python3
"""
Claude History - Search and browse Claude Code message history

A beautiful CLI tool to search across all your Claude Code conversations,
filter by project, date, and more.

Usage:
    python claude_history.py search "terraform"                        # Full-text search
    python claude_history.py search "bug" --project myapp              # Filter by project
    python claude_history.py search "deploy" --days 7                  # Last 7 days
    python claude_history.py search "error" --deep --role assistant    # Search Claude's responses
    python claude_history.py search "fix" --deep --role user           # Search your messages
    python claude_history.py list                                      # Recent messages
    python claude_history.py list --limit 100                          # More results
"""

import argparse
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Add lib to path
sys.path.insert(0, str(Path(__file__).parent))

from lib.common import (
    Colors, Box,
    get_claude_dir, get_all_projects, get_project_name,
    load_jsonl, load_json,
    format_timestamp, format_timestamp_date, format_relative_time,
    parse_timestamp, truncate, highlight_match,
    print_header, print_section, print_section_end,
    print_box_line, print_empty_box_line, print_table,
    get_terminal_width, get_display_width, extract_message_content,
    get_all_sessions_index, find_session_by_id
)


# ══════════════════════════════════════════════════════════════════════════════
# SEARCH FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def search_history(pattern: str, project_filter: str = None,
                   days: int = None, from_date: str = None, to_date: str = None,
                   limit: int = 20) -> list:
    """
    Search through history.jsonl and session files for matching messages.

    Returns list of matches with metadata.
    """
    matches = []
    history_path = get_claude_dir() / 'history.jsonl'

    # Parse date filters
    from_dt = None
    to_dt = None

    if days:
        from_dt = datetime.now() - timedelta(days=days)
    if from_date:
        try:
            from_dt = datetime.strptime(from_date, '%Y-%m-%d')
        except ValueError:
            pass
    if to_date:
        try:
            to_dt = datetime.strptime(to_date, '%Y-%m-%d') + timedelta(days=1)
        except ValueError:
            pass

    # Compile pattern for case-insensitive search
    try:
        regex = re.compile(pattern, re.IGNORECASE)
    except re.error:
        # Fall back to literal search
        regex = re.compile(re.escape(pattern), re.IGNORECASE)

    # Search through history.jsonl
    if history_path.exists():
        for entry in load_jsonl(history_path):
            # Get display text
            display = entry.get('display', '')
            if not display:
                continue

            # Check if pattern matches
            if not regex.search(display):
                continue

            # Parse timestamp
            ts = entry.get('timestamp')
            dt = parse_timestamp(ts)

            # Apply date filters
            if from_dt and dt and dt < from_dt:
                continue
            if to_dt and dt and dt > to_dt:
                continue

            # Apply project filter
            project_path = entry.get('project', '')
            project_name = project_path.split('/')[-1] if project_path else 'Unknown'

            if project_filter:
                if project_filter.lower() not in project_name.lower():
                    continue

            # Get session info for branch
            session_id = entry.get('sessionId', '')
            branch = ''

            # Try to find branch from session index
            if session_id:
                result = find_session_by_id(session_id)
                if result:
                    session_entry, _ = result
                    branch = session_entry.get('gitBranch', '')

            matches.append({
                'timestamp': ts,
                'display': display,
                'session_id': session_id,
                'project': project_name,
                'project_path': project_path,
                'branch': branch,
            })

            if len(matches) >= limit * 2:  # Get extra for deduplication
                break

    # Sort by timestamp (most recent first)
    matches.sort(key=lambda x: x.get('timestamp', 0), reverse=True)

    return matches[:limit]


def search_sessions_deep(pattern: str, project_filter: str = None,
                         days: int = None, limit: int = 20,
                         role_filter: str = 'all') -> list:
    """
    Deep search through all session JSONL files.
    More thorough but slower than history.jsonl search.

    Args:
        role_filter: 'user' for your messages, 'assistant' for Claude's responses, 'all' for both
    """
    matches = []

    try:
        regex = re.compile(pattern, re.IGNORECASE)
    except re.error:
        regex = re.compile(re.escape(pattern), re.IGNORECASE)

    from_dt = None
    if days:
        from_dt = datetime.now() - timedelta(days=days)

    for project_dir in get_all_projects():
        project_name = get_project_name(project_dir)

        if project_filter and project_filter.lower() not in project_name.lower():
            continue

        # Get session index for branch info
        index_path = project_dir / 'sessions-index.json'
        index_data = load_json(index_path) or {}
        session_branches = {}
        for entry in index_data.get('entries', []):
            session_branches[entry.get('sessionId', '')] = entry.get('gitBranch', '')

        # Search through session files
        for session_file in project_dir.glob('*.jsonl'):
            if session_file.name == 'sessions-index.json':
                continue

            session_id = session_file.stem
            branch = session_branches.get(session_id, '')

            for msg in load_jsonl(session_file):
                # Filter by role
                msg_type = msg.get('type', '')
                if role_filter != 'all' and msg_type != role_filter:
                    continue

                content = extract_message_content(msg)
                if not content:
                    continue

                if not regex.search(content):
                    continue

                ts = msg.get('timestamp')
                dt = parse_timestamp(ts)

                if from_dt and dt and dt < from_dt:
                    continue

                matches.append({
                    'timestamp': ts,
                    'display': content,
                    'session_id': session_id,
                    'project': project_name,
                    'branch': branch,
                })

                if len(matches) >= limit:
                    break

        if len(matches) >= limit:
            break

    matches.sort(key=lambda x: x.get('timestamp', 0), reverse=True)
    return matches[:limit]


def list_recent_messages(limit: int = 20, project_filter: str = None) -> list:
    """List recent messages from history.jsonl."""
    messages = []
    history_path = get_claude_dir() / 'history.jsonl'

    if not history_path.exists():
        return messages

    for entry in load_jsonl(history_path):
        display = entry.get('display', '')
        if not display:
            continue

        project_path = entry.get('project', '')
        project_name = project_path.split('/')[-1] if project_path else 'Unknown'

        if project_filter and project_filter.lower() not in project_name.lower():
            continue

        session_id = entry.get('sessionId', '')
        branch = ''

        if session_id:
            result = find_session_by_id(session_id)
            if result:
                session_entry, _ = result
                branch = session_entry.get('gitBranch', '')

        messages.append({
            'timestamp': entry.get('timestamp'),
            'display': display,
            'session_id': session_id,
            'project': project_name,
            'branch': branch,
        })

    # Sort by timestamp descending
    messages.sort(key=lambda x: x.get('timestamp', 0), reverse=True)

    return messages[:limit]


# ══════════════════════════════════════════════════════════════════════════════
# DISPLAY FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def display_search_results(matches: list, pattern: str, total_hint: int = None):
    """Display search results in beautiful formatted cards."""
    width = get_display_width()

    if not matches:
        print_header('Search Results', f'No matches for "{pattern}"', width)
        print()
        print(f'  {Colors.DIM}Try a different search term or broader filters.{Colors.RESET}')
        print()
        return

    count_str = f'{len(matches)} matches'
    if total_hint and total_hint > len(matches):
        count_str = f'{len(matches)} of {total_hint}+ matches'

    print_header(f'Search Results for "{pattern}"', count_str, width)

    for match in matches:
        ts = format_timestamp(match['timestamp'])
        session_id = match.get('session_id', 'Unknown')[:8]
        project = match.get('project', 'Unknown')
        branch = match.get('branch', '')
        content = match.get('display', '')

        inner_width = width - 2

        # Card header with timestamp
        header = f' {ts} '
        header_padding = inner_width - len(header)

        print()
        print(f'{Colors.CYAN}{Box.SHARP_TOP_LEFT}{Box.HORIZONTAL}{header}{Box.HORIZONTAL * (header_padding - 1)}{Box.SHARP_TOP_RIGHT}{Colors.RESET}')

        # Session and project info
        info_line = f'Session: {Colors.YELLOW}{session_id}{Colors.RESET} {Colors.DIM}│{Colors.RESET} Project: {Colors.GREEN}{project}{Colors.RESET}'
        print_box_line(info_line, width)

        # Branch if available
        if branch:
            print_box_line(f'Branch: {Colors.MAGENTA}{branch}{Colors.RESET}', width)

        # Separator
        print(f'{Colors.CYAN}{Box.T_RIGHT}{Box.HORIZONTAL * inner_width}{Box.T_LEFT}{Colors.RESET}')

        # Content with highlighting
        highlighted = highlight_match(content, pattern)
        # Truncate to reasonable length
        display_content = truncate(highlighted, 200)

        # Wrap content
        lines = []
        words = display_content.split()
        current_line = []
        current_len = 0

        for word in words:
            # Strip ANSI for length calculation
            visible_word = re.sub(r'\033\[[0-9;]*m', '', word)
            if current_len + len(visible_word) + 1 > inner_width - 4:
                if current_line:
                    lines.append(' '.join(current_line))
                    current_line = [word]
                    current_len = len(visible_word)
                else:
                    lines.append(word)
                    current_line = []
                    current_len = 0
            else:
                current_line.append(word)
                current_len += len(visible_word) + 1

        if current_line:
            lines.append(' '.join(current_line))

        for line in lines[:3]:
            print_box_line(f'"{line}"', width)

        if len(lines) > 3:
            print_box_line(f'{Colors.DIM}... ({len(lines) - 3} more lines){Colors.RESET}', width)

        # Bottom border
        print(f'{Colors.CYAN}{Box.SHARP_BOTTOM_LEFT}{Box.HORIZONTAL * inner_width}{Box.SHARP_BOTTOM_RIGHT}{Colors.RESET}')

    print()
    if len(matches) >= 20:
        print(f'  {Colors.DIM}Showing {len(matches)} results. Use --limit to see more.{Colors.RESET}')
    print()


def display_message_list(messages: list, title: str = 'Recent Messages'):
    """Display messages in a compact table format."""
    width = get_display_width()

    if not messages:
        print_header(title, 'No messages found', width)
        return

    print_header(title, f'{len(messages)} messages', width)
    print()

    # Calculate dynamic column widths based on terminal
    # Fixed columns: Time(11) + Session(8) + spacing(~8) = ~27
    # Remaining space split between Project and Message
    remaining = width - 35
    project_width = min(25, remaining // 3)
    message_width = remaining - project_width - 4

    # Prepare table data
    rows = []
    for msg in messages:
        ts = format_timestamp(msg['timestamp'], '%m/%d %H:%M')
        relative = format_relative_time(msg['timestamp'])
        session = msg.get('session_id', '')[:8]
        project = truncate(msg.get('project', 'Unknown'), project_width)
        content = truncate(msg.get('display', ''), message_width)

        rows.append([
            f'{Colors.DIM}{ts}{Colors.RESET}',
            f'{Colors.YELLOW}{session}{Colors.RESET}',
            f'{Colors.GREEN}{project}{Colors.RESET}',
            content,
        ])

    headers = ['Time', 'Session', 'Project', 'Message']
    print_table(rows, headers)

    print()
    if len(messages) >= 20:
        print(f'  {Colors.DIM}Use --limit to see more messages.{Colors.RESET}')
    print()


# ══════════════════════════════════════════════════════════════════════════════
# MAIN & CLI
# ══════════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description='Search and browse Claude Code message history',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s search "terraform"                        Search for "terraform"
  %(prog)s search "bug" --project myapp              Search in specific project
  %(prog)s search "deploy" --days 7                  Search last 7 days
  %(prog)s search "error" --deep --role assistant    Search Claude's outputs only
  %(prog)s search "fix" --deep --role user           Search your messages only
  %(prog)s list                                      List recent messages
  %(prog)s list --limit 50                           List more messages
        """
    )

    subparsers = parser.add_subparsers(dest='command', help='Commands')

    # Search command
    search_parser = subparsers.add_parser('search', help='Search message history')
    search_parser.add_argument('pattern', help='Search pattern (supports regex)')
    search_parser.add_argument('--project', '-p', help='Filter by project name')
    search_parser.add_argument('--days', '-d', type=int, help='Search last N days')
    search_parser.add_argument('--from', dest='from_date', help='Start date (YYYY-MM-DD)')
    search_parser.add_argument('--to', dest='to_date', help='End date (YYYY-MM-DD)')
    search_parser.add_argument('--limit', '-l', type=int, default=20, help='Max results (default: 20)')
    search_parser.add_argument('--deep', action='store_true', help='Deep search through all session files')
    search_parser.add_argument('--role', '-r', choices=['user', 'assistant', 'all'], default='all',
                               help='Filter by message role: user (your messages), assistant (Claude), all (default)')

    # List command
    list_parser = subparsers.add_parser('list', help='List recent messages')
    list_parser.add_argument('--project', '-p', help='Filter by project name')
    list_parser.add_argument('--limit', '-l', type=int, default=20, help='Max results (default: 20)')

    args = parser.parse_args()

    if args.command == 'search':
        if args.deep:
            matches = search_sessions_deep(
                args.pattern,
                project_filter=args.project,
                days=args.days,
                limit=args.limit,
                role_filter=args.role
            )
        else:
            matches = search_history(
                args.pattern,
                project_filter=args.project,
                days=args.days,
                from_date=args.from_date,
                to_date=args.to_date,
                limit=args.limit
            )
        display_search_results(matches, args.pattern)

    elif args.command == 'list':
        messages = list_recent_messages(
            limit=args.limit,
            project_filter=args.project
        )
        display_message_list(messages)

    else:
        # Default: show help
        parser.print_help()


if __name__ == '__main__':
    main()

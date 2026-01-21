#!/usr/bin/env python3
"""
Claude Sessions - Browse and manage Claude Code sessions

A beautiful CLI tool to browse, search, and export your Claude Code
conversation sessions with filtering by project, branch, and date.

Usage:
    python claude_sessions.py list                           # All sessions
    python claude_sessions.py list --project smart-capture   # Filter project
    python claude_sessions.py list --branch develop          # Filter branch
    python claude_sessions.py list --days 7                  # Last 7 days
    python claude_sessions.py show SESSION_ID                # Full details
    python claude_sessions.py export SESSION_ID              # Export to markdown
    python claude_sessions.py export SESSION_ID --json       # Export to JSON
"""

import argparse
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Add lib to path
sys.path.insert(0, str(Path(__file__).parent))

from lib.common import (
    Colors, Box,
    get_claude_dir, get_all_projects, get_project_name,
    load_json, load_jsonl,
    format_timestamp, format_timestamp_date, format_timestamp_short,
    format_relative_time, format_duration, format_number,
    parse_timestamp, truncate,
    print_header, print_section, print_section_end,
    print_box_line, print_empty_box_line, print_table,
    get_terminal_width, get_display_width, extract_message_content,
    get_all_sessions_index, find_session_by_id
)


# ══════════════════════════════════════════════════════════════════════════════
# SESSION DATA LOADING
# ══════════════════════════════════════════════════════════════════════════════

def get_filtered_sessions(project_filter: str = None, branch_filter: str = None,
                          days: int = None, from_date: str = None, to_date: str = None,
                          limit: int = None) -> list:
    """
    Get all sessions with optional filtering.

    Returns list of session entries with project metadata.
    """
    sessions = get_all_sessions_index()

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

    filtered = []

    for session in sessions:
        # Project filter
        project_name = session.get('_project_name', '')
        if project_filter:
            if project_filter.lower() not in project_name.lower():
                continue

        # Branch filter
        branch = session.get('gitBranch', '')
        if branch_filter:
            if branch_filter.lower() not in branch.lower():
                continue

        # Date filter
        modified = session.get('modified') or session.get('created')
        dt = parse_timestamp(modified)

        if from_dt and dt and dt < from_dt:
            continue
        if to_dt and dt and dt > to_dt:
            continue

        filtered.append(session)

        if limit and len(filtered) >= limit:
            break

    return filtered


def load_session_messages(session_path: Path) -> list:
    """Load all messages from a session file."""
    messages = []

    for entry in load_jsonl(session_path):
        msg_type = entry.get('type', 'unknown')

        # Extract content based on message type
        if msg_type == 'user':
            content = extract_message_content(entry)
            messages.append({
                'type': 'user',
                'timestamp': entry.get('timestamp'),
                'content': content,
            })

        elif msg_type == 'assistant':
            msg_data = entry.get('message', {})
            content_parts = msg_data.get('content', [])

            # Handle different content formats
            if isinstance(content_parts, str):
                content = content_parts
            elif isinstance(content_parts, list):
                texts = []
                tool_calls = []
                for part in content_parts:
                    if isinstance(part, dict):
                        if part.get('type') == 'text':
                            texts.append(part.get('text', ''))
                        elif part.get('type') == 'tool_use':
                            tool_calls.append({
                                'name': part.get('name', 'unknown'),
                                'input': part.get('input', {}),
                            })
                content = '\n'.join(texts)

                # Add tool calls as separate entries
                for tool in tool_calls:
                    messages.append({
                        'type': 'tool',
                        'timestamp': entry.get('timestamp'),
                        'tool_name': tool['name'],
                        'tool_input': tool['input'],
                    })
            else:
                content = ''

            if content:
                messages.append({
                    'type': 'assistant',
                    'timestamp': entry.get('timestamp'),
                    'content': content,
                })

        elif msg_type == 'tool_result':
            # Tool results
            pass  # Usually we don't need to show these

        elif msg_type == 'summary':
            # Session summary
            messages.append({
                'type': 'summary',
                'timestamp': entry.get('timestamp'),
                'content': entry.get('summary', ''),
            })

    return messages


# ══════════════════════════════════════════════════════════════════════════════
# DISPLAY FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def display_sessions_list(sessions: list, show_all: bool = False):
    """Display sessions in a formatted list."""
    width = get_display_width()

    if not sessions:
        print_header('Claude Code Sessions', 'No sessions found', width)
        print()
        print(f'  {Colors.DIM}Try adjusting your filters.{Colors.RESET}')
        print()
        return

    total = len(sessions)
    display_sessions = sessions if show_all else sessions[:15]

    print_header('Claude Code Sessions', f'{total} sessions total', width)
    print()

    # Calculate dynamic column widths based on terminal
    # Fixed columns: ID(8) + Date(10) + Msgs(4) + spacing(~12) = ~34
    # Remaining space split between Branch and Summary (summary gets 2/3)
    remaining = width - 34
    branch_width = max(8, min(20, remaining // 4))
    summary_width = max(20, remaining - branch_width)

    # Prepare table data
    rows = []
    for session in display_sessions:
        session_id = session.get('sessionId', '')[:8]
        created = session.get('created', '')
        date_str = format_timestamp_date(created) if created else 'Unknown'
        msgs = session.get('messageCount', 0)
        branch = truncate(session.get('gitBranch', ''), branch_width)
        summary = truncate(session.get('summary', 'No summary'), summary_width)

        rows.append([
            f'{Colors.YELLOW}{session_id}{Colors.RESET}',
            f'{Colors.DIM}{date_str}{Colors.RESET}',
            f'{Colors.CYAN}{msgs:>4}{Colors.RESET}',
            f'{Colors.MAGENTA}{branch}{Colors.RESET}',
            summary,
        ])

    headers = ['ID', 'Date', 'Msgs', 'Branch', 'Summary']
    print_table(rows, headers)

    if not show_all and total > 15:
        print()
        print(f'  {Colors.DIM}Showing 15 of {total} sessions. Use --all to see all.{Colors.RESET}')

    # Project breakdown
    project_counts = {}
    for session in sessions:
        project = session.get('_project_name', 'Unknown')
        project_counts[project] = project_counts.get(project, 0) + 1

    if project_counts:
        print_section('Projects', width)
        print_empty_box_line(width)

        sorted_projects = sorted(project_counts.items(), key=lambda x: x[1], reverse=True)
        for project, count in sorted_projects:
            pct = (count / total * 100) if total > 0 else 0
            print_box_line(
                f'  {Colors.GREEN}{project:<35}{Colors.RESET} {count:>3} sessions  ({pct:.1f}%)',
                width
            )

        print_empty_box_line(width)
        print_section_end(width)

    print()


def display_session_detail(session: dict, session_path: Path):
    """Display detailed view of a single session."""
    width = get_display_width()

    session_id = session.get('sessionId', 'Unknown')
    summary = session.get('summary', 'No summary available')
    project = session.get('_project_name', 'Unknown')
    branch = session.get('gitBranch', 'Unknown')
    created = session.get('created', '')
    modified = session.get('modified', '')
    msg_count = session.get('messageCount', 0)

    # Calculate duration
    created_dt = parse_timestamp(created)
    modified_dt = parse_timestamp(modified)
    duration = ''
    if created_dt and modified_dt:
        diff_ms = int((modified_dt - created_dt).total_seconds() * 1000)
        duration = format_duration(diff_ms)

    print_header(f'Session: {session_id[:8]}', '', width)
    print()

    # Metadata
    print(f'  {Colors.BOLD}Summary:{Colors.RESET}    {summary}')
    print(f'  {Colors.BOLD}Project:{Colors.RESET}    {Colors.GREEN}{project}{Colors.RESET}')
    print(f'  {Colors.BOLD}Branch:{Colors.RESET}     {Colors.MAGENTA}{branch}{Colors.RESET}')
    print(f'  {Colors.BOLD}Created:{Colors.RESET}    {format_timestamp(created)}')
    print(f'  {Colors.BOLD}Modified:{Colors.RESET}   {format_timestamp(modified)}')
    if duration:
        print(f'  {Colors.BOLD}Duration:{Colors.RESET}   {duration}')
    print(f'  {Colors.BOLD}Messages:{Colors.RESET}   {msg_count}')

    # Load and display conversation
    messages = load_session_messages(session_path)

    if messages:
        print_section('Conversation', width)
        print_empty_box_line(width)

        displayed = 0
        for msg in messages:
            if displayed >= 20:  # Limit display
                break

            msg_type = msg.get('type', 'unknown')
            timestamp = format_timestamp_short(msg.get('timestamp'))

            if msg_type == 'user':
                label = f'{Colors.BRIGHT_CYAN}[USER]{Colors.RESET}'
                content = truncate(msg.get('content', ''), 55)
                print_box_line(f'{label} {Colors.DIM}{timestamp}{Colors.RESET}', width)
                print_box_line(f'  {content}', width)
                print_empty_box_line(width)
                displayed += 1

            elif msg_type == 'assistant':
                label = f'{Colors.BRIGHT_GREEN}[ASSISTANT]{Colors.RESET}'
                content = truncate(msg.get('content', ''), 55)
                print_box_line(f'{label} {Colors.DIM}{timestamp}{Colors.RESET}', width)
                print_box_line(f'  {content}', width)
                print_empty_box_line(width)
                displayed += 1

            elif msg_type == 'tool':
                tool_name = msg.get('tool_name', 'unknown')
                tool_input = msg.get('tool_input', {})

                # Format tool input
                if tool_name == 'Read':
                    detail = tool_input.get('file_path', '')
                elif tool_name == 'Edit':
                    detail = tool_input.get('file_path', '')
                elif tool_name == 'Write':
                    detail = tool_input.get('file_path', '')
                elif tool_name == 'Bash':
                    detail = truncate(tool_input.get('command', ''), 40)
                elif tool_name == 'Grep':
                    detail = tool_input.get('pattern', '')
                elif tool_name == 'Glob':
                    detail = tool_input.get('pattern', '')
                else:
                    detail = ''

                label = f'{Colors.BRIGHT_YELLOW}[TOOL: {tool_name}]{Colors.RESET}'
                print_box_line(f'{label} {Colors.DIM}{timestamp}{Colors.RESET}', width)
                if detail:
                    print_box_line(f'  {Colors.DIM}{truncate(detail, 55)}{Colors.RESET}', width)
                displayed += 1

        remaining = len(messages) - displayed
        if remaining > 0:
            print_box_line(f'{Colors.DIM}... ({remaining} more messages){Colors.RESET}', width)

        print_empty_box_line(width)
        print_section_end(width)

    print()


def export_session_markdown(session: dict, session_path: Path) -> str:
    """Export session to markdown format."""
    lines = []

    session_id = session.get('sessionId', 'Unknown')
    summary = session.get('summary', 'No summary')
    project = session.get('_project_name', 'Unknown')
    branch = session.get('gitBranch', 'Unknown')
    created = format_timestamp(session.get('created', ''))
    modified = format_timestamp(session.get('modified', ''))

    lines.append(f'# Session: {session_id[:8]}')
    lines.append('')
    lines.append(f'**Summary:** {summary}')
    lines.append('')
    lines.append(f'- **Project:** {project}')
    lines.append(f'- **Branch:** {branch}')
    lines.append(f'- **Created:** {created}')
    lines.append(f'- **Modified:** {modified}')
    lines.append('')
    lines.append('---')
    lines.append('')
    lines.append('## Conversation')
    lines.append('')

    messages = load_session_messages(session_path)

    for msg in messages:
        msg_type = msg.get('type', 'unknown')
        timestamp = format_timestamp(msg.get('timestamp'))
        content = msg.get('content', '')

        if msg_type == 'user':
            lines.append(f'### User ({timestamp})')
            lines.append('')
            lines.append(content)
            lines.append('')

        elif msg_type == 'assistant':
            lines.append(f'### Assistant ({timestamp})')
            lines.append('')
            lines.append(content)
            lines.append('')

        elif msg_type == 'tool':
            tool_name = msg.get('tool_name', 'unknown')
            tool_input = msg.get('tool_input', {})
            lines.append(f'**Tool: {tool_name}**')
            if tool_input:
                lines.append('```json')
                lines.append(json.dumps(tool_input, indent=2)[:500])
                lines.append('```')
            lines.append('')

    return '\n'.join(lines)


def export_session_json(session: dict, session_path: Path) -> str:
    """Export session to JSON format."""
    messages = load_session_messages(session_path)

    export_data = {
        'session_id': session.get('sessionId', ''),
        'summary': session.get('summary', ''),
        'project': session.get('_project_name', ''),
        'branch': session.get('gitBranch', ''),
        'created': session.get('created', ''),
        'modified': session.get('modified', ''),
        'message_count': session.get('messageCount', 0),
        'messages': messages,
    }

    return json.dumps(export_data, indent=2, default=str)


# ══════════════════════════════════════════════════════════════════════════════
# SEARCH FUNCTION
# ══════════════════════════════════════════════════════════════════════════════

def search_sessions(query: str, limit: int = 20) -> list:
    """Search sessions by summary text."""
    sessions = get_all_sessions_index()
    matches = []

    try:
        regex = re.compile(query, re.IGNORECASE)
    except re.error:
        regex = re.compile(re.escape(query), re.IGNORECASE)

    for session in sessions:
        summary = session.get('summary', '')
        first_prompt = session.get('firstPrompt', '')

        if regex.search(summary) or regex.search(first_prompt):
            matches.append(session)

            if len(matches) >= limit:
                break

    return matches


# ══════════════════════════════════════════════════════════════════════════════
# MAIN & CLI
# ══════════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description='Browse and manage Claude Code sessions',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s list                           List all sessions
  %(prog)s list --project myproject       Filter by project
  %(prog)s list --branch develop          Filter by branch
  %(prog)s list --days 7                  Last 7 days
  %(prog)s show 69b8ff75                  Show session details
  %(prog)s export 69b8ff75                Export to markdown
  %(prog)s export 69b8ff75 --json         Export to JSON
  %(prog)s search "model training"        Search by summary
        """
    )

    subparsers = parser.add_subparsers(dest='command', help='Commands')

    # List command
    list_parser = subparsers.add_parser('list', help='List sessions')
    list_parser.add_argument('--project', '-p', help='Filter by project name')
    list_parser.add_argument('--branch', '-b', help='Filter by git branch')
    list_parser.add_argument('--days', '-d', type=int, help='Show last N days')
    list_parser.add_argument('--from', dest='from_date', help='Start date (YYYY-MM-DD)')
    list_parser.add_argument('--to', dest='to_date', help='End date (YYYY-MM-DD)')
    list_parser.add_argument('--all', '-a', action='store_true', help='Show all sessions')
    list_parser.add_argument('--limit', '-l', type=int, help='Max sessions to show')

    # Show command
    show_parser = subparsers.add_parser('show', help='Show session details')
    show_parser.add_argument('session_id', help='Session ID (can be partial)')

    # Export command
    export_parser = subparsers.add_parser('export', help='Export session')
    export_parser.add_argument('session_id', help='Session ID (can be partial)')
    export_parser.add_argument('--json', action='store_true', help='Export as JSON (default: markdown)')
    export_parser.add_argument('--output', '-o', help='Output file (default: stdout)')

    # Search command
    search_parser = subparsers.add_parser('search', help='Search sessions by summary')
    search_parser.add_argument('query', help='Search query')
    search_parser.add_argument('--limit', '-l', type=int, default=20, help='Max results')

    args = parser.parse_args()

    if args.command == 'list':
        sessions = get_filtered_sessions(
            project_filter=args.project,
            branch_filter=args.branch,
            days=args.days,
            from_date=args.from_date,
            to_date=args.to_date,
            limit=args.limit,
        )
        display_sessions_list(sessions, show_all=args.all)

    elif args.command == 'show':
        result = find_session_by_id(args.session_id)
        if result:
            session, session_path = result
            display_session_detail(session, session_path)
        else:
            print(f'{Colors.RED}Session not found: {args.session_id}{Colors.RESET}')
            print(f'{Colors.DIM}Try using a longer session ID or check with "list" command.{Colors.RESET}')

    elif args.command == 'export':
        result = find_session_by_id(args.session_id)
        if result:
            session, session_path = result
            if args.json:
                output = export_session_json(session, session_path)
            else:
                output = export_session_markdown(session, session_path)

            if args.output:
                with open(args.output, 'w') as f:
                    f.write(output)
                print(f'{Colors.GREEN}Exported to {args.output}{Colors.RESET}')
            else:
                print(output)
        else:
            print(f'{Colors.RED}Session not found: {args.session_id}{Colors.RESET}')

    elif args.command == 'search':
        matches = search_sessions(args.query, limit=args.limit)
        if matches:
            print_header(f'Search: "{args.query}"', f'{len(matches)} matches', 70)
            display_sessions_list(matches, show_all=True)
        else:
            print(f'{Colors.DIM}No sessions found matching "{args.query}"{Colors.RESET}')

    else:
        # Default: list all sessions
        sessions = get_filtered_sessions()
        display_sessions_list(sessions)


if __name__ == '__main__':
    main()

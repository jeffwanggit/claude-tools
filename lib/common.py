"""
Claude Code Tools - Shared Utilities

Beautiful terminal output utilities, file parsing, and common functions
used across all Claude Code analysis tools.
"""

import json
import os
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Tuple


# ══════════════════════════════════════════════════════════════════════════════
# ANSI COLOR CODES
# ══════════════════════════════════════════════════════════════════════════════

class Colors:
    """ANSI escape codes for beautiful terminal output."""

    # Basic colors
    BLACK = '\033[30m'
    RED = '\033[31m'
    GREEN = '\033[32m'
    YELLOW = '\033[33m'
    BLUE = '\033[34m'
    MAGENTA = '\033[35m'
    CYAN = '\033[36m'
    WHITE = '\033[37m'

    # Bright colors
    BRIGHT_BLACK = '\033[90m'
    BRIGHT_RED = '\033[91m'
    BRIGHT_GREEN = '\033[92m'
    BRIGHT_YELLOW = '\033[93m'
    BRIGHT_BLUE = '\033[94m'
    BRIGHT_MAGENTA = '\033[95m'
    BRIGHT_CYAN = '\033[96m'
    BRIGHT_WHITE = '\033[97m'

    # Styles
    BOLD = '\033[1m'
    DIM = '\033[2m'
    ITALIC = '\033[3m'
    UNDERLINE = '\033[4m'

    # Reset
    RESET = '\033[0m'

    @classmethod
    def disable(cls):
        """Disable all colors (for non-TTY output)."""
        for attr in dir(cls):
            if attr.isupper() and not attr.startswith('_'):
                setattr(cls, attr, '')


# Check if output is a TTY, disable colors if not
if not os.isatty(1):
    Colors.disable()


# ══════════════════════════════════════════════════════════════════════════════
# BOX DRAWING CHARACTERS
# ══════════════════════════════════════════════════════════════════════════════

class Box:
    """Unicode box-drawing characters for beautiful borders."""

    # Rounded corners (primary style)
    TOP_LEFT = '╭'
    TOP_RIGHT = '╮'
    BOTTOM_LEFT = '╰'
    BOTTOM_RIGHT = '╯'
    HORIZONTAL = '─'
    VERTICAL = '│'

    # Sharp corners (secondary style)
    SHARP_TOP_LEFT = '┌'
    SHARP_TOP_RIGHT = '┐'
    SHARP_BOTTOM_LEFT = '└'
    SHARP_BOTTOM_RIGHT = '┘'

    # T-junctions
    T_DOWN = '┬'
    T_UP = '┴'
    T_RIGHT = '├'
    T_LEFT = '┤'
    CROSS = '┼'

    # Double lines
    DOUBLE_HORIZONTAL = '═'
    DOUBLE_VERTICAL = '║'


# ══════════════════════════════════════════════════════════════════════════════
# PATH UTILITIES
# ══════════════════════════════════════════════════════════════════════════════

def get_claude_dir() -> Path:
    """Get the Claude Code data directory (~/.claude)."""
    return Path.home() / '.claude'


def get_projects_dir() -> Path:
    """Get the projects directory (~/.claude/projects)."""
    return get_claude_dir() / 'projects'


def get_all_projects() -> List[Path]:
    """Get all project directories in ~/.claude/projects."""
    projects_dir = get_projects_dir()
    if not projects_dir.exists():
        return []
    return [p for p in projects_dir.iterdir() if p.is_dir()]


def get_project_name(project_path: Path) -> str:
    """
    Extract a readable project name from the encoded directory name.
    Example: '-Users-jwang-Desktop-myproject' -> 'myproject'
    """
    name = project_path.name
    # The format is -Users-username-path-to-project
    parts = name.split('-')
    if len(parts) > 1:
        return parts[-1]  # Return last part (project folder name)
    return name


def get_full_project_path(project_dir: Path) -> str:
    """
    Convert encoded project directory name back to full path.
    Example: '-Users-jwang-Desktop-myproject' -> '/Users/jwang/Desktop/myproject'
    """
    name = project_dir.name
    # Replace leading dash and internal dashes with path separators
    if name.startswith('-'):
        return '/' + name[1:].replace('-', '/')
    return name.replace('-', '/')


# ══════════════════════════════════════════════════════════════════════════════
# FILE PARSING
# ══════════════════════════════════════════════════════════════════════════════

def load_json(path: Path) -> Optional[Dict]:
    """Load and parse a JSON file."""
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError, IOError):
        return None


def load_jsonl(path: Path) -> Generator[Dict, None, None]:
    """Load and parse a JSONL file, yielding each line as a dict."""
    try:
        with open(path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        yield json.loads(line)
                    except json.JSONDecodeError:
                        continue
    except (FileNotFoundError, IOError):
        return


def count_jsonl_lines(path: Path) -> int:
    """Count the number of valid JSON lines in a JSONL file."""
    count = 0
    try:
        with open(path, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    count += 1
    except (FileNotFoundError, IOError):
        pass
    return count


# ══════════════════════════════════════════════════════════════════════════════
# TIMESTAMP FORMATTING
# ══════════════════════════════════════════════════════════════════════════════

def parse_timestamp(ts: Any) -> Optional[datetime]:
    """
    Parse a timestamp from various formats.
    Supports: milliseconds since epoch, ISO 8601 strings
    """
    if ts is None:
        return None

    if isinstance(ts, (int, float)):
        # Milliseconds since epoch
        try:
            return datetime.fromtimestamp(ts / 1000)
        except (ValueError, OSError):
            return None

    if isinstance(ts, str):
        # ISO 8601 format
        try:
            # Handle various ISO formats
            ts = ts.replace('Z', '+00:00')
            if '.' in ts:
                # Has microseconds
                return datetime.fromisoformat(ts.split('+')[0])
            return datetime.fromisoformat(ts.split('+')[0])
        except ValueError:
            return None

    return None


def format_timestamp(ts: Any, fmt: str = '%Y-%m-%d %H:%M') -> str:
    """Format a timestamp as a human-readable string."""
    dt = parse_timestamp(ts)
    if dt is None:
        return 'Unknown'
    return dt.strftime(fmt)


def format_timestamp_short(ts: Any) -> str:
    """Format a timestamp as a short time (HH:MM)."""
    return format_timestamp(ts, '%H:%M')


def format_timestamp_date(ts: Any) -> str:
    """Format a timestamp as a date (YYYY-MM-DD)."""
    return format_timestamp(ts, '%Y-%m-%d')


def format_relative_time(ts: Any) -> str:
    """Format a timestamp as relative time (e.g., '3 days ago')."""
    dt = parse_timestamp(ts)
    if dt is None:
        return 'Unknown'

    now = datetime.now()
    diff = now - dt

    if diff.total_seconds() < 0:
        return 'in the future'

    seconds = int(diff.total_seconds())
    minutes = seconds // 60
    hours = minutes // 60
    days = diff.days

    if seconds < 60:
        return 'just now'
    elif minutes < 60:
        return f'{minutes}m ago'
    elif hours < 24:
        return f'{hours}h ago'
    elif days == 1:
        return 'yesterday'
    elif days < 7:
        return f'{days} days ago'
    elif days < 30:
        weeks = days // 7
        return f'{weeks} week{"s" if weeks > 1 else ""} ago'
    elif days < 365:
        months = days // 30
        return f'{months} month{"s" if months > 1 else ""} ago'
    else:
        years = days // 365
        return f'{years} year{"s" if years > 1 else ""} ago'


def format_duration(ms: int) -> str:
    """Format a duration in milliseconds as human-readable string."""
    if ms < 0:
        return 'N/A'

    seconds = ms // 1000
    minutes = seconds // 60
    hours = minutes // 60
    days = hours // 24

    if days > 0:
        hours = hours % 24
        return f'{days}d {hours}h'
    elif hours > 0:
        minutes = minutes % 60
        return f'{hours}h {minutes}m'
    elif minutes > 0:
        seconds = seconds % 60
        return f'{minutes}m {seconds}s'
    else:
        return f'{seconds}s'


# ══════════════════════════════════════════════════════════════════════════════
# NUMBER FORMATTING
# ══════════════════════════════════════════════════════════════════════════════

def format_number(n: int) -> str:
    """Format a number with thousands separators."""
    return f'{n:,}'


def format_tokens(n: int) -> str:
    """Format token count with appropriate suffix (K, M)."""
    if n >= 1_000_000:
        return f'{n / 1_000_000:.1f}M'
    elif n >= 1_000:
        return f'{n / 1_000:.1f}K'
    else:
        return str(n)


def format_cost(amount: float) -> str:
    """Format a dollar amount."""
    if amount < 0.01:
        return f'${amount:.4f}'
    elif amount < 1:
        return f'${amount:.2f}'
    else:
        return f'${amount:,.2f}'


# ══════════════════════════════════════════════════════════════════════════════
# TEXT UTILITIES
# ══════════════════════════════════════════════════════════════════════════════

def truncate(text: str, max_length: int, suffix: str = '...') -> str:
    """Truncate text to max_length, adding suffix if truncated."""
    if not text:
        return ''

    # Remove newlines and collapse whitespace
    text = ' '.join(text.split())

    if len(text) <= max_length:
        return text

    return text[:max_length - len(suffix)] + suffix


def wrap_text(text: str, width: int, indent: int = 0) -> List[str]:
    """Wrap text to specified width with optional indent."""
    if not text:
        return []

    words = text.split()
    lines = []
    current_line = []
    current_length = 0
    indent_str = ' ' * indent

    for word in words:
        word_length = len(word)
        if current_length + word_length + len(current_line) > width - indent:
            if current_line:
                lines.append(indent_str + ' '.join(current_line))
                current_line = [word]
                current_length = word_length
            else:
                # Word is longer than width, force break
                lines.append(indent_str + word[:width - indent])
                current_line = []
                current_length = 0
        else:
            current_line.append(word)
            current_length += word_length

    if current_line:
        lines.append(indent_str + ' '.join(current_line))

    return lines


def highlight_match(text: str, pattern: str, color: str = Colors.BRIGHT_YELLOW) -> str:
    """Highlight pattern matches in text with color."""
    if not pattern:
        return text

    try:
        regex = re.compile(f'({re.escape(pattern)})', re.IGNORECASE)
        return regex.sub(f'{color}\\1{Colors.RESET}', text)
    except re.error:
        return text


# ══════════════════════════════════════════════════════════════════════════════
# TERMINAL OUTPUT - BOXES AND HEADERS
# ══════════════════════════════════════════════════════════════════════════════

def get_terminal_width() -> int:
    """Get the terminal width, defaulting to 80 if unavailable."""
    try:
        return os.get_terminal_size().columns
    except OSError:
        return 80


def get_display_width() -> int:
    """Get the display width for boxes and tables.

    Can be overridden with CLAUDE_TOOLS_WIDTH environment variable.
    """
    # Allow override via environment variable
    env_width = os.environ.get('CLAUDE_TOOLS_WIDTH')
    if env_width:
        try:
            return int(env_width)
        except ValueError:
            pass

    terminal_width = get_terminal_width()
    # Use full terminal width minus small margin, cap at 200 for readability
    return max(70, min(terminal_width - 2, 200))


def print_header(title: str, subtitle: str = '', width: int = None):
    """Print a beautiful header box."""
    if width is None:
        width = get_display_width()

    inner_width = width - 2  # Account for borders

    # Top border
    print(f'{Colors.CYAN}{Box.TOP_LEFT}{Box.HORIZONTAL * inner_width}{Box.TOP_RIGHT}{Colors.RESET}')

    # Title (centered)
    title_padded = title.center(inner_width)
    print(f'{Colors.CYAN}{Box.VERTICAL}{Colors.BOLD}{Colors.WHITE}{title_padded}{Colors.RESET}{Colors.CYAN}{Box.VERTICAL}{Colors.RESET}')

    # Subtitle if provided
    if subtitle:
        subtitle_padded = subtitle.center(inner_width)
        print(f'{Colors.CYAN}{Box.VERTICAL}{Colors.DIM}{subtitle_padded}{Colors.RESET}{Colors.CYAN}{Box.VERTICAL}{Colors.RESET}')

    # Bottom border
    print(f'{Colors.CYAN}{Box.BOTTOM_LEFT}{Box.HORIZONTAL * inner_width}{Box.BOTTOM_RIGHT}{Colors.RESET}')


def print_section(title: str, width: int = None):
    """Print a section header with a title."""
    if width is None:
        width = get_display_width()

    inner_width = width - 2
    title_str = f' {title} '
    padding = inner_width - len(title_str)
    left_pad = padding // 2
    right_pad = padding - left_pad

    print()
    print(f'{Colors.CYAN}{Box.TOP_LEFT}{Box.HORIZONTAL * left_pad}{title_str}{Box.HORIZONTAL * right_pad}{Box.TOP_RIGHT}{Colors.RESET}')


def print_section_end(width: int = None):
    """Print section end border."""
    if width is None:
        width = get_display_width()

    inner_width = width - 2
    print(f'{Colors.CYAN}{Box.BOTTOM_LEFT}{Box.HORIZONTAL * inner_width}{Box.BOTTOM_RIGHT}{Colors.RESET}')


def print_box_line(content: str, width: int = None, align: str = 'left'):
    """Print a line inside a box."""
    if width is None:
        width = get_display_width()

    inner_width = width - 4  # Account for borders and padding

    # Strip ANSI codes for length calculation
    visible_content = re.sub(r'\033\[[0-9;]*m', '', content)
    padding_needed = inner_width - len(visible_content)

    if padding_needed < 0:
        # Truncate if too long
        content = truncate(content, inner_width)
        padding_needed = 0

    if align == 'center':
        left_pad = padding_needed // 2
        right_pad = padding_needed - left_pad
        padded = ' ' * left_pad + content + ' ' * right_pad
    elif align == 'right':
        padded = ' ' * padding_needed + content
    else:
        padded = content + ' ' * padding_needed

    print(f'{Colors.CYAN}{Box.VERTICAL}{Colors.RESET} {padded} {Colors.CYAN}{Box.VERTICAL}{Colors.RESET}')


def print_empty_box_line(width: int = None):
    """Print an empty line inside a box."""
    print_box_line('', width)


# ══════════════════════════════════════════════════════════════════════════════
# TERMINAL OUTPUT - TABLES
# ══════════════════════════════════════════════════════════════════════════════

def print_table(rows: List[List[str]], headers: List[str] = None,
                colors: List[str] = None, indent: int = 2):
    """
    Print a formatted table with optional headers and colors.

    Args:
        rows: List of rows, each row is a list of cell values
        headers: Optional list of header names
        colors: Optional list of colors for each column
        indent: Number of spaces to indent the table
    """
    if not rows:
        return

    # Calculate column widths
    num_cols = len(rows[0])
    widths = [0] * num_cols

    if headers:
        for i, h in enumerate(headers):
            widths[i] = max(widths[i], len(str(h)))

    for row in rows:
        for i, cell in enumerate(row):
            # Strip ANSI codes for width calculation
            visible = re.sub(r'\033\[[0-9;]*m', '', str(cell))
            widths[i] = max(widths[i], len(visible))

    indent_str = ' ' * indent

    # Print headers
    if headers:
        header_line = '  '.join(
            f'{Colors.BOLD}{str(h).ljust(widths[i])}{Colors.RESET}'
            for i, h in enumerate(headers)
        )
        print(f'{indent_str}{header_line}')

        # Separator
        sep_line = '  '.join('─' * w for w in widths)
        print(f'{indent_str}{Colors.DIM}{sep_line}{Colors.RESET}')

    # Print rows
    for row in rows:
        cells = []
        for i, cell in enumerate(row):
            cell_str = str(cell)
            # Calculate visible length (without ANSI codes)
            visible = re.sub(r'\033\[[0-9;]*m', '', cell_str)
            padding = widths[i] - len(visible)

            # Apply column color if provided
            if colors and i < len(colors) and colors[i]:
                cell_str = f'{colors[i]}{cell_str}{Colors.RESET}'

            cells.append(cell_str + ' ' * padding)

        print(f'{indent_str}{"  ".join(cells)}')


# ══════════════════════════════════════════════════════════════════════════════
# TERMINAL OUTPUT - PROGRESS BARS AND CHARTS
# ══════════════════════════════════════════════════════════════════════════════

def make_bar(value: float, max_value: float, width: int = 20,
             filled_char: str = '█', empty_char: str = ' ',
             color: str = Colors.GREEN) -> str:
    """Create an ASCII progress/activity bar."""
    if max_value <= 0:
        return empty_char * width

    fill_width = int((value / max_value) * width)
    fill_width = min(fill_width, width)

    filled = filled_char * fill_width
    empty = empty_char * (width - fill_width)

    return f'{color}{filled}{Colors.DIM}{empty}{Colors.RESET}'


def make_sparkline(values: List[float], width: int = 20) -> str:
    """Create a sparkline from a list of values."""
    if not values:
        return ''

    chars = '▁▂▃▄▅▆▇█'
    min_val = min(values)
    max_val = max(values)

    if max_val == min_val:
        return chars[4] * min(len(values), width)

    result = []
    for v in values[:width]:
        normalized = (v - min_val) / (max_val - min_val)
        index = int(normalized * (len(chars) - 1))
        result.append(chars[index])

    return ''.join(result)


# ══════════════════════════════════════════════════════════════════════════════
# MESSAGE CARD DISPLAY
# ══════════════════════════════════════════════════════════════════════════════

def print_message_card(timestamp: str, session_id: str, project: str,
                       branch: str, content: str, width: int = None,
                       highlight: str = None):
    """Print a beautifully formatted message card."""
    if width is None:
        width = get_display_width()

    inner_width = width - 2

    # Header with timestamp
    header = f' {timestamp} '
    header_padding = inner_width - len(header)

    print()
    print(f'{Colors.CYAN}{Box.SHARP_TOP_LEFT}{Box.HORIZONTAL}{header}{Box.HORIZONTAL * (header_padding - 1)}{Box.SHARP_TOP_RIGHT}{Colors.RESET}')

    # Session and project info
    info = f'Session: {Colors.YELLOW}{session_id[:8]}{Colors.RESET} {Colors.DIM}│{Colors.RESET} Project: {Colors.GREEN}{project}{Colors.RESET}'
    print_box_line(info, width)

    # Branch if available
    if branch:
        print_box_line(f'Branch: {Colors.MAGENTA}{branch}{Colors.RESET}', width)

    # Separator
    print(f'{Colors.CYAN}{Box.T_RIGHT}{Box.HORIZONTAL * inner_width}{Box.T_LEFT}{Colors.RESET}')

    # Content
    if highlight:
        content = highlight_match(content, highlight)

    # Wrap and display content
    wrapped = wrap_text(content, inner_width - 2)
    for line in wrapped[:5]:  # Limit to 5 lines
        print_box_line(line, width)

    if len(wrapped) > 5:
        print_box_line(f'{Colors.DIM}... ({len(wrapped) - 5} more lines){Colors.RESET}', width)

    # Bottom border
    print(f'{Colors.CYAN}{Box.SHARP_BOTTOM_LEFT}{Box.HORIZONTAL * inner_width}{Box.SHARP_BOTTOM_RIGHT}{Colors.RESET}')


# ══════════════════════════════════════════════════════════════════════════════
# DATA EXTRACTION HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def extract_message_content(message: Dict) -> str:
    """Extract readable content from a message object."""
    if 'display' in message:
        return message['display']

    if 'message' in message:
        msg = message['message']
        if isinstance(msg, dict):
            content = msg.get('content', '')
            if isinstance(content, str):
                return content
            elif isinstance(content, list):
                # Extract text from content blocks
                texts = []
                for block in content:
                    if isinstance(block, dict):
                        if block.get('type') == 'text':
                            texts.append(block.get('text', ''))
                        elif block.get('type') == 'tool_use':
                            texts.append(f"[Tool: {block.get('name', 'unknown')}]")
                    elif isinstance(block, str):
                        texts.append(block)
                return ' '.join(texts)

    return ''


def get_session_messages(session_path: Path) -> List[Dict]:
    """Load all messages from a session JSONL file."""
    messages = list(load_jsonl(session_path))
    return messages


def get_all_sessions_index() -> List[Dict]:
    """Aggregate all sessions from all projects' sessions-index.json files."""
    all_sessions = []

    for project_dir in get_all_projects():
        index_path = project_dir / 'sessions-index.json'
        index_data = load_json(index_path)

        if index_data and 'entries' in index_data:
            project_name = get_project_name(project_dir)
            for entry in index_data['entries']:
                entry['_project_name'] = project_name
                entry['_project_dir'] = str(project_dir)
                all_sessions.append(entry)

    # Sort by modified date (most recent first)
    all_sessions.sort(key=lambda x: x.get('modified', ''), reverse=True)

    return all_sessions


def find_session_by_id(session_id: str) -> Optional[Tuple[Dict, Path]]:
    """
    Find a session by its ID (can be partial).
    Returns (session_entry, session_file_path) or None.
    """
    for project_dir in get_all_projects():
        index_path = project_dir / 'sessions-index.json'
        index_data = load_json(index_path)

        if index_data and 'entries' in index_data:
            for entry in index_data['entries']:
                if entry.get('sessionId', '').startswith(session_id):
                    # Find the session file
                    session_file = project_dir / f"{entry['sessionId']}.jsonl"
                    if session_file.exists():
                        entry['_project_name'] = get_project_name(project_dir)
                        entry['_project_dir'] = str(project_dir)
                        return (entry, session_file)

    return None

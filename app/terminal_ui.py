import os
import sys
from typing import List, Optional, Any, Dict

# ANSI Terminal Color Escapes
class Color:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    ITALIC = "\033[3m"
    UNDERLINE = "\033[4m"
    
    # Foreground Colors
    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"
    
    # Bright Foreground
    BRIGHT_RED = "\033[91m"
    BRIGHT_GREEN = "\033[92m"
    BRIGHT_YELLOW = "\033[93m"
    BRIGHT_BLUE = "\033[94m"
    BRIGHT_MAGENTA = "\033[95m"
    BRIGHT_CYAN = "\033[96m"
    BRIGHT_WHITE = "\033[97m"
    
    # Backgrounds
    BG_BLUE = "\033[44m"
    BG_CYAN = "\033[46m"
    BG_DARK = "\033[48;5;235m"

def colorize(text: str, color: str) -> str:
    """Wraps text with ANSI color code if stdout is a TTY."""
    if sys.stdout.isatty():
        return f"{color}{text}{Color.RESET}"
    return text

def print_header(title: str, subtitle: Optional[str] = None):
    """Prints a styled terminal banner."""
    width = 80
    print("\n" + colorize("═" * width, Color.CYAN))
    print(colorize(f"  {title.upper()}", Color.BOLD + Color.BRIGHT_WHITE))
    if subtitle:
        print(colorize(f"  {subtitle}", Color.DIM + Color.WHITE))
    print(colorize("═" * width, Color.CYAN) + "\n")

def print_section(title: str):
    """Prints a subsection header."""
    print(colorize(f"\n[▶] {title}", Color.BOLD + Color.BRIGHT_CYAN))
    print(colorize("─" * 70, Color.DIM))

def print_table(headers: List[str], rows: List[List[Any]], alignments: Optional[List[str]] = None):
    """
    Renders a formatted ASCII/Unicode data table with column alignment.
    Alignments can be 'L' (left) or 'R' (right).
    """
    if not headers and not rows:
        return

    col_count = len(headers)
    if not alignments:
        alignments = ["L"] * col_count

    # Determine maximum column widths (stripping ANSI escapes for width computation)
    import re
    ansi_regex = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")

    def visible_len(s: str) -> int:
        return len(ansi_regex.sub("", str(s)))

    widths = [visible_len(h) for h in headers]
    for row in rows:
        for i, val in enumerate(row):
            if i < col_count:
                widths[i] = max(widths[i], visible_len(val))

    # Formatter for a single row
    def format_row(values: List[Any], pad_char=" ", is_header=False) -> str:
        parts = []
        for i, val in enumerate(values):
            align = alignments[i] if i < len(alignments) else "L"
            s = str(val)
            v_len = visible_len(s)
            padding = widths[i] - v_len
            if align == "R":
                cell = (pad_char * padding) + s
            else:
                cell = s + (pad_char * padding)
            parts.append(cell)
        sep = " │ " if not is_header else " │ "
        return "│ " + sep.join(parts) + " │"

    # Border definitions
    top_border = "┌─" + "─┬─".join("─" * w for w in widths) + "─┐"
    header_sep = "├─" + "─┼─".join("─" * w for w in widths) + "─┤"
    bottom_border = "└─" + "─┴─".join("─" * w for w in widths) + "─┘"

    print(colorize(top_border, Color.DIM))
    colored_headers = [colorize(h, Color.BOLD + Color.BRIGHT_WHITE) for h in headers]
    print(format_row(colored_headers, is_header=True))
    print(colorize(header_sep, Color.DIM))

    for row in rows:
        print(format_row(row))

    print(colorize(bottom_border, Color.DIM))

def print_key_value(key: str, value: Any, width: int = 24):
    """Prints aligned key-value pair."""
    k_str = colorize(f"{key}:".ljust(width), Color.BOLD + Color.CYAN)
    print(f"  {k_str} {value}")

def print_step(current: int, total: int, message: str):
    """Prints a formatted test runner step."""
    tag = colorize(f"[{current}/{total}]", Color.BOLD + Color.BRIGHT_YELLOW)
    print(f"{tag} {message}")

def print_success(message: str):
    print(colorize(f"  [✓] {message}", Color.GREEN))

def print_warn(message: str):
    print(colorize(f"  [!] {message}", Color.YELLOW))

def print_error(message: str):
    print(colorize(f"  [✗] {message}", Color.RED))

def print_info(message: str):
    print(colorize(f"  [i] {message}", Color.DIM + Color.WHITE))


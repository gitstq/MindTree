"""
MindTree TUI Dashboard - Terminal User Interface for knowledge tree visualization.

Provides a rich terminal interface for browsing, searching, and managing
the knowledge tree using only standard library features.
"""

import os
import sys
import textwrap
import time
from datetime import datetime


# ANSI Color Codes
class Colors:
    """Terminal color constants."""
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    UNDERLINE = "\033[4m"

    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"

    BG_BLACK = "\033[40m"
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"
    BG_BLUE = "\033[44m"
    BG_MAGENTA = "\033[45m"
    BG_CYAN = "\033[46m"
    BG_WHITE = "\033[47m"

    # Bright variants
    BRIGHT_RED = "\033[91m"
    BRIGHT_GREEN = "\033[92m"
    BRIGHT_YELLOW = "\033[93m"
    BRIGHT_BLUE = "\033[94m"
    BRIGHT_MAGENTA = "\033[95m"
    BRIGHT_CYAN = "\033[96m"
    BRIGHT_WHITE = "\033[97m"


def supports_color():
    """Check if terminal supports color."""
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("TERM") in ("dumb", ""):
        return False
    if sys.platform == "win32":
        return os.environ.get("ANSICON") is not None or "256color" in os.environ.get("TERM", "")
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()


USE_COLOR = supports_color()


def c(text, color):
    """Apply color to text."""
    if not USE_COLOR:
        return text
    return f"{color}{text}{Colors.RESET}"


def bold(text):
    """Make text bold."""
    return c(text, Colors.BOLD)


def dim(text):
    """Make text dim."""
    return c(text, Colors.DIM)


def get_terminal_width():
    """Get terminal width, defaulting to 80."""
    try:
        return os.get_terminal_size().columns
    except (OSError, ValueError):
        return 80


class TreeRenderer:
    """Renders knowledge tree in terminal with box-drawing characters."""

    TYPE_ICONS = {
        "note": "📝",
        "concept": "💡",
        "reference": "📚",
        "task": "✅",
        "idea": "🚀",
    }

    TYPE_COLORS = {
        "note": Colors.CYAN,
        "concept": Colors.YELLOW,
        "reference": Colors.BLUE,
        "task": Colors.GREEN,
        "idea": Colors.MAGENTA,
    }

    @classmethod
    def render_tree(cls, trees, max_depth=3):
        """Render a list of tree structures."""
        if not trees:
            return c("  (empty knowledge tree - add your first node!)", Colors.DIM)

        lines = []
        for tree in trees:
            cls._render_node(tree, lines, "", True, max_depth, 0)
        return "\n".join(lines)

    @classmethod
    def _render_node(cls, node, lines, prefix, is_last, max_depth, depth):
        """Recursively render a tree node."""
        if depth > max_depth:
            return

        icon = cls.TYPE_ICONS.get(node.get("type", "note"), "📄")
        color = cls.TYPE_COLORS.get(node.get("type", "note"), Colors.WHITE)

        connector = "└── " if is_last else "├── "
        child_prefix = prefix + ("    " if is_last else "│   ")

        if depth == 0:
            lines.append(f"{prefix}{icon} {c(node['title'], color)}")
        else:
            lines.append(f"{prefix}{connector}{icon} {c(node['title'], color)}")

        # Show tags
        tags = node.get("tags", [])
        if tags:
            tag_str = " ".join(f"[{t}]" for t in tags[:3])
            tag_line = child_prefix + dim(tag_str)
            lines.append(tag_line)

        # Show importance
        importance = node.get("importance", 0)
        if importance > 0:
            bar = "★" * importance + "☆" * (10 - importance)
            imp_line = child_prefix + c(bar, Colors.YELLOW)
            lines.append(imp_line)

        # Show children count
        children_count = node.get("children_count", 0)
        if children_count > 0:
            count_line = child_prefix + dim(f"({children_count} children)")
            lines.append(count_line)

        # Render children
        children = node.get("children", [])
        for i, child in enumerate(children):
            is_last_child = (i == len(children) - 1)
            cls._render_node(child, lines, child_prefix, is_last_child, max_depth, depth + 1)


class SearchRenderer:
    """Renders search results in terminal."""

    @classmethod
    def render_results(cls, results, query):
        """Render search results."""
        if not results:
            return c(f"  No results found for: {query}", Colors.DIM)

        width = get_terminal_width()
        lines = [
            f"\n  {c('🔍 Search Results', Colors.BOLD)} for: {c(query, Colors.BRIGHT_CYAN)}",
            f"  {c('─' * min(width - 4, 60), Colors.DIM)}",
            f"  Found {c(str(len(results)), Colors.BRIGHT_GREEN)} results\n",
        ]

        for i, result in enumerate(results, 1):
            type_icon = TreeRenderer.TYPE_ICONS.get(result["type"], "📄")
            score_bar = cls._score_bar(result["score"])

            lines.append(f"  {c(f'{i}.', Colors.DIM)} {type_icon} {bold(result['title'])}")
            lines.append(f"     {dim('Type:')} {result['type']}  "
                        f"{dim('Score:')} {result['score']} {score_bar}")
            if result.get("tags"):
                lines.append(f"     {dim('Tags:')} {', '.join(result['tags'])}")
            if result.get("preview"):
                preview = textwrap.shorten(result["preview"], width=width - 10)
                lines.append(f"     {dim(preview)}")
            lines.append(f"     {dim('ID:')} {result['id']}  "
                        f"{dim('Updated:')} {result.get('updated_at', 'N/A')[:10]}")
            lines.append("")

        return "\n".join(lines)

    @classmethod
    def _score_bar(cls, score):
        """Create a visual score bar."""
        max_score = 5.0
        filled = min(int(score / max_score * 10), 10)
        bar = "█" * filled + "░" * (10 - filled)
        return c(bar, Colors.BRIGHT_GREEN if score > 3 else Colors.YELLOW)


class StatsRenderer:
    """Renders statistics dashboard."""

    @classmethod
    def render_dashboard(cls, stats):
        """Render the statistics dashboard."""
        width = get_terminal_width()
        sep = c("═" * min(width - 4, 60), Colors.CYAN)

        lines = [
            f"\n  {sep}",
            f"  {c('🌳 MindTree Dashboard', Colors.BOLD + Colors.BRIGHT_CYAN)}",
            f"  {sep}\n",
        ]

        # Core metrics
        lines.append(f"  📊 {bold('Core Metrics')}")
        lines.append(f"  ┌─────────────────────────────────────┐")
        lines.append(f"  │  Total Nodes:      {c(str(stats['total_nodes']).rjust(6), Colors.BRIGHT_GREEN)}            │")
        lines.append(f"  │  Root Nodes:       {c(str(stats['root_nodes']).rjust(6), Colors.BRIGHT_CYAN)}            │")
        lines.append(f"  │  Total Links:      {c(str(stats['total_links']).rjust(6), Colors.BRIGHT_YELLOW)}            │")
        lines.append(f"  │  Total Searches:   {c(str(stats['total_searches']).rjust(6), Colors.BRIGHT_MAGENTA)}            │")
        lines.append(f"  │  Content Size:     {c(cls._format_size(stats['total_content_chars']).rjust(6), Colors.BRIGHT_BLUE)}            │")
        lines.append(f"  └─────────────────────────────────────┘")

        # Node type distribution
        type_counts = stats.get("node_types", {})
        if type_counts:
            lines.append(f"\n  📋 {bold('Node Types')}")
            for ntype, count in sorted(type_counts.items(), key=lambda x: x[1], reverse=True):
                icon = TreeRenderer.TYPE_ICONS.get(ntype, "📄")
                bar_len = min(count * 3, 30)
                bar = c("█" * bar_len, Colors.BRIGHT_GREEN)
                lines.append(f"    {icon} {ntype.ljust(12)} {bar} {c(str(count), Colors.BOLD)}")

        # Top tags
        top_tags = stats.get("top_tags", {})
        if top_tags:
            lines.append(f"\n  🏷️  {bold('Top Tags')}")
            tag_items = list(top_tags.items())[:8]
            tag_line = "  "
            for tag, count in tag_items:
                tag_line += f"  [{c(tag, Colors.CYAN)}×{count}]"
            lines.append(tag_line)

        # Most accessed
        most_accessed = stats.get("most_accessed", [])
        if most_accessed and most_accessed[0][1] > 0:
            lines.append(f"\n  🔥 {bold('Most Accessed')}")
            for title, count in most_accessed[:3]:
                lines.append(f"    {c('▸', Colors.YELLOW)} {title} {dim(f'({count} views)')}")

        # Highest importance
        highest = stats.get("highest_importance", [])
        if highest and highest[0][1] > 0:
            lines.append(f"\n  ⭐ {bold('Highest Importance')}")
            for title, imp in highest[:3]:
                stars = c("★" * imp, Colors.YELLOW)
                lines.append(f"    {c('▸', Colors.YELLOW)} {title} {stars}")

        lines.append(f"\n  {sep}")
        return "\n".join(lines)

    @classmethod
    def _format_size(cls, chars):
        """Format character count to human-readable size."""
        if chars < 1024:
            return f"{chars}B"
        elif chars < 1024 * 1024:
            return f"{chars / 1024:.1f}KB"
        else:
            return f"{chars / (1024 * 1024):.1f}MB"


class NodeRenderer:
    """Renders individual node details."""

    @classmethod
    def render_node(cls, node, path=None):
        """Render detailed node view."""
        width = get_terminal_width()
        icon = TreeRenderer.TYPE_ICONS.get(node.node_type, "📄")
        color = TreeRenderer.TYPE_COLORS.get(node.node_type, Colors.WHITE)

        lines = [
            f"\n  {c('─' * min(width - 4, 60), Colors.DIM)}",
            f"  {icon} {c(node.title, color + Colors.BOLD)}",
            f"  {c('─' * min(width - 4, 60), Colors.DIM)}",
            f"",
            f"  {dim('Type:')}       {node.node_type}",
            f"  {dim('ID:')}         {node.id}",
            f"  {dim('Importance:')} {'★' * node.importance}{'☆' * (10 - node.importance)} ({node.importance}/10)",
            f"  {dim('Created:')}    {node.created_at[:19]}",
            f"  {dim('Updated:')}    {node.updated_at[:19]}",
            f"  {dim('Accessed:')}   {node.access_count} times",
        ]

        if path:
            lines.append(f"  {dim('Path:')}       {path}")

        if node.tags:
            lines.append(f"  {dim('Tags:')}       {', '.join(node.tags)}")

        if node.parent_id:
            lines.append(f"  {dim('Parent ID:')}  {node.parent_id}")

        if node.children_ids:
            lines.append(f"  {dim('Children:')}   {len(node.children_ids)} nodes")

        if node.content:
            lines.append(f"\n  {bold('Content:')}")
            content_lines = node.content.split("\n")
            for line in content_lines:
                wrapped = textwrap.wrap(line, width=width - 6)
                for w in (wrapped or [""]):
                    lines.append(f"    {w}")

        # Show links
        links = node.metadata.get("links", [])
        if links:
            lines.append(f"\n  {bold('Links:')}")
            for link in links:
                lines.append(f"    {c('→', Colors.CYAN)} {link['relation']}: {link['target']}")

        lines.append(f"\n  {c('─' * min(width - 4, 60), Colors.DIM)}")
        return "\n".join(lines)


def print_banner():
    """Print the MindTree banner."""
    banner = f"""
  {c('🌳', Colors.BRIGHT_GREEN)} {c('MindTree', Colors.BOLD + Colors.BRIGHT_CYAN)} {c('v1.0.0', Colors.DIM)}
  {c('Lightweight Terminal AI Personal Knowledge Memory Tree', Colors.DIM)}
  {c('轻量级终端AI个人知识记忆树与智能检索引擎', Colors.DIM)}
"""
    print(banner)


def print_help():
    """Print help information."""
    width = get_terminal_width()
    help_text = f"""
  {c('📖 Commands', Colors.BOLD + Colors.BRIGHT_CYAN)}
  {c('─' * min(width - 4, 60), Colors.DIM)}

  {bold('Tree Management:')}
    add <title> [--type TYPE] [--tags t1,t2] [--parent ID] [--content TEXT]
        Add a new knowledge node
    show <ID>              Show detailed node information
    edit <ID> [--title] [--content] [--tags] [--importance N]
        Edit an existing node
    delete <ID> [--recursive]   Delete a node
    link <ID1> <ID2> [--relation TEXT]  Link two nodes
    tree [--depth N]        Show knowledge tree structure
    path <ID>               Show full path to a node

  {bold('Search & Query:')}
    search <query> [--type TYPE] [--tags t1,t2] [--limit N]
        Search the knowledge tree
    tags                   List all tags with counts
    recent                 Show recently updated nodes

  {bold('Import & Export:')}
    export [--node ID] [--format md|json]  Export knowledge tree
    import <file>          Import knowledge tree from file

  {bold('System:')}
    stats                  Show statistics dashboard
    init                   Initialize a new knowledge tree
    help                   Show this help message
    version                Show version information

  {bold('Options:')}
    --data-dir <PATH>      Custom data directory
    --no-color             Disable colored output
"""
    print(help_text)

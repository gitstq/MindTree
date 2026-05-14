"""
MindTree CLI - Command-line interface for the knowledge tree engine.

Provides all user-facing commands for managing and querying
the personal knowledge tree.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

from .engine import MindTreeEngine
from .tui import (
    TreeRenderer, SearchRenderer, StatsRenderer, NodeRenderer,
    print_banner, print_help, c, bold, dim, supports_color, USE_COLOR,
)


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="mindtree",
        description="🌳 MindTree - Lightweight Terminal AI Personal Knowledge Memory Tree",
        add_help=False,
    )

    # Global options
    parser.add_argument("--data-dir", type=str, default=None,
                        help="Custom data directory for knowledge tree storage")
    parser.add_argument("--no-color", action="store_true",
                        help="Disable colored output")
    parser.add_argument("--version", action="store_true",
                        help="Show version information")

    # Subcommands
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # init
    subparsers.add_parser("init", help="Initialize a new knowledge tree")

    # add
    add_parser = subparsers.add_parser("add", help="Add a new knowledge node")
    add_parser.add_argument("title", type=str, help="Node title")
    add_parser.add_argument("--type", type=str, default="note",
                            choices=["note", "concept", "reference", "task", "idea"],
                            help="Node type (default: note)")
    add_parser.add_argument("--tags", type=str, default="",
                            help="Comma-separated tags")
    add_parser.add_argument("--parent", type=str, default=None,
                            help="Parent node ID")
    add_parser.add_argument("--content", type=str, default="",
                            help="Node content")
    add_parser.add_argument("--importance", type=int, default=5,
                            help="Importance level 0-10 (default: 5)")

    # show
    show_parser = subparsers.add_parser("show", help="Show node details")
    show_parser.add_argument("node_id", type=str, help="Node ID")

    # edit
    edit_parser = subparsers.add_parser("edit", help="Edit a node")
    edit_parser.add_argument("node_id", type=str, help="Node ID")
    edit_parser.add_argument("--title", type=str, default=None)
    edit_parser.add_argument("--content", type=str, default=None)
    edit_parser.add_argument("--tags", type=str, default=None)
    edit_parser.add_argument("--type", type=str, default=None,
                             choices=["note", "concept", "reference", "task", "idea"])
    edit_parser.add_argument("--importance", type=int, default=None)

    # delete
    delete_parser = subparsers.add_parser("delete", help="Delete a node")
    delete_parser.add_argument("node_id", type=str, help="Node ID")
    delete_parser.add_argument("--recursive", action="store_true",
                               help="Delete all children recursively")

    # link
    link_parser = subparsers.add_parser("link", help="Link two nodes")
    link_parser.add_argument("source_id", type=str, help="Source node ID")
    link_parser.add_argument("target_id", type=str, help="Target node ID")
    link_parser.add_argument("--relation", type=str, default="related",
                             help="Relation type (default: related)")

    # tree
    tree_parser = subparsers.add_parser("tree", help="Show tree structure")
    tree_parser.add_argument("--depth", type=int, default=3,
                             help="Max depth to display (default: 3)")

    # search
    search_parser = subparsers.add_parser("search", help="Search knowledge tree")
    search_parser.add_argument("query", type=str, help="Search query")
    search_parser.add_argument("--type", type=str, default=None,
                               help="Filter by node type")
    search_parser.add_argument("--tags", type=str, default=None,
                               help="Filter by tags (comma-separated)")
    search_parser.add_argument("--limit", type=int, default=20,
                               help="Max results (default: 20)")

    # path
    path_parser = subparsers.add_parser("path", help="Show path to node")
    path_parser.add_argument("node_id", type=str, help="Node ID")

    # tags
    subparsers.add_parser("tags", help="List all tags")

    # recent
    recent_parser = subparsers.add_parser("recent", help="Show recent nodes")
    recent_parser.add_argument("--limit", type=int, default=10,
                               help="Number of recent nodes (default: 10)")

    # export
    export_parser = subparsers.add_parser("export", help="Export knowledge tree")
    export_parser.add_argument("--node", type=str, default=None,
                               help="Export specific subtree")
    export_parser.add_argument("--format", type=str, default="md",
                               choices=["md", "json"],
                               help="Export format (default: md)")
    export_parser.add_argument("--output", type=str, default=None,
                               help="Output file path")

    # import
    import_parser = subparsers.add_parser("import", help="Import knowledge tree")
    import_parser.add_argument("file", type=str, help="Input file path")

    # stats
    subparsers.add_parser("stats", help="Show statistics dashboard")

    # help
    subparsers.add_parser("help", help="Show help information")

    return parser.parse_args()


def cmd_init(engine, args):
    """Initialize a new knowledge tree."""
    engine.initialize()
    engine.save()
    print(f"  {c('✅', Colors.BRIGHT_GREEN)} Knowledge tree initialized at: {engine.data_dir}")
    hint = 'mindtree add "Your First Note"'
    print(f"  {c('💡', Colors.YELLOW)} Start adding nodes with: {bold(hint)}")


def cmd_add(engine, args):
    """Add a new knowledge node."""
    tags = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else []
    node = engine.add_node(
        title=args.title,
        content=args.content,
        node_type=args.type,
        tags=tags,
        parent_id=args.parent,
        importance=args.importance,
    )
    engine.save()
    print(f"  {c('✅', Colors.BRIGHT_GREEN)} Node added successfully!")
    print(f"  {c('📝', Colors.CYAN)} Title:    {bold(node.title)}")
    print(f"  {c('🏷️', Colors.YELLOW)} Type:     {node.node_type}")
    print(f"  {c('🔑', Colors.DIM)} ID:       {node.id}")
    if tags:
        print(f"  {c('📌', Colors.MAGENTA)} Tags:     {', '.join(tags)}")
    if args.parent:
        print(f"  {c('🔗', Colors.BLUE)} Parent:   {args.parent}")


def cmd_show(engine, args):
    """Show node details."""
    node = engine.get_node(args.node_id)
    if not node:
        print(f"  {c('❌', Colors.RED)} Node not found: {args.node_id}")
        return

    path = engine.get_path(args.node_id)
    print(NodeRenderer.render_node(node, path))


def cmd_edit(engine, args):
    """Edit an existing node."""
    tags = None
    if args.tags is not None:
        tags = [t.strip() for t in args.tags.split(",") if t.strip()]

    try:
        node = engine.update_node(
            node_id=args.node_id,
            title=args.title,
            content=args.content,
            tags=tags,
            importance=args.importance,
            node_type=args.type,
        )
        engine.save()
        print(f"  {c('✅', Colors.BRIGHT_GREEN)} Node updated: {bold(node.title)}")
    except KeyError:
        print(f"  {c('❌', Colors.RED)} Node not found: {args.node_id}")


def cmd_delete(engine, args):
    """Delete a node."""
    try:
        node = engine.nodes.get(args.node_id)
        title = node.title if node else args.node_id
        engine.delete_node(args.node_id, recursive=args.recursive)
        engine.save()
        print(f"  {c('🗑️', Colors.RED)} Deleted: {bold(title)}")
    except KeyError:
        print(f"  {c('❌', Colors.RED)} Node not found: {args.node_id}")
    except ValueError as e:
        print(f"  {c('⚠️', Colors.YELLOW)} {e}")


def cmd_link(engine, args):
    """Link two nodes."""
    try:
        engine.link_nodes(args.source_id, args.target_id, args.relation)
        engine.save()
        print(f"  {c('🔗', Colors.BRIGHT_GREEN)} Linked {args.source_id} → {args.target_id} ({args.relation})")
    except KeyError as e:
        print(f"  {c('❌', Colors.RED)} {e}")


def cmd_tree(engine, args):
    """Show tree structure."""
    trees = engine.get_tree(depth=args.depth)
    print(f"\n{TreeRenderer.render_tree(trees, max_depth=args.depth)}")


def cmd_search(engine, args):
    """Search the knowledge tree."""
    tags = None
    if args.tags:
        tags = [t.strip() for t in args.tags.split(",") if t.strip()]

    results = engine.search(
        query=args.query,
        limit=args.limit,
        node_type=args.type,
        tags=tags,
    )
    print(SearchRenderer.render_results(results, args.query))


def cmd_path(engine, args):
    """Show path to a node."""
    node = engine.nodes.get(args.node_id)
    if not node:
        print(f"  {c('❌', Colors.RED)} Node not found: {args.node_id}")
        return

    path = engine.get_path(args.node_id)
    print(f"\n  {c('📍', Colors.CYAN)} {bold('Path:')} {path}")
    print(f"  {c('🔑', Colors.DIM)} ID: {args.node_id}")


def cmd_tags(engine, args):
    """List all tags."""
    stats = engine.get_stats()
    top_tags = stats.get("top_tags", {})
    if not top_tags:
        print(f"  {c('🏷️', Colors.DIM)} No tags found yet.")
        return

    print(f"\n  {bold('🏷️  All Tags')} ({len(top_tags)} total)\n")
    max_tag_len = max(len(t) for t in top_tags.keys()) + 2
    for tag, count in sorted(top_tags.items(), key=lambda x: x[1], reverse=True):
        bar = "█" * min(count * 2, 20)
        print(f"    {c(tag.ljust(max_tag_len), Colors.CYAN)} {c(bar, Colors.BRIGHT_GREEN)} {c(str(count), Colors.BOLD)}")


def cmd_recent(engine, args):
    """Show recently updated nodes."""
    nodes = sorted(engine.nodes.values(), key=lambda n: n.updated_at, reverse=True)
    recent = nodes[:args.limit]

    if not recent:
        print(f"  {c('📭', Colors.DIM)} No nodes yet. Add one with: mindtree add 'Your Note'")
        return

    print(f"\n  {bold('🕐 Recently Updated')} (top {len(recent)})\n")
    for i, node in enumerate(recent, 1):
        icon = TreeRenderer.TYPE_ICONS.get(node.node_type, "📄")
        print(f"  {c(f'{i}.', Colors.DIM)} {icon} {bold(node.title)}")
        print(f"     {dim(f'Updated: {node.updated_at[:19]} | ID: {node.id}')}")
        if node.tags:
            tag_str = ", ".join(node.tags)
            print(f"     {dim(f'Tags: {tag_str}')}")
        print()


def cmd_export(engine, args):
    """Export knowledge tree."""
    if args.format == "md":
        content = engine.export_markdown(node_id=args.node)
    elif args.format == "json":
        data = {
            "nodes": {nid: n.to_dict() for nid, n in engine.nodes.items()},
            "root_ids": engine.root_ids,
        }
        content = json.dumps(data, ensure_ascii=False, indent=2)
    else:
        print(f"  {c('❌', Colors.RED)} Unsupported format: {args.format}")
        return

    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(content, encoding="utf-8")
        print(f"  {c('✅', Colors.BRIGHT_GREEN)} Exported to: {bold(str(output_path))}")
    else:
        print(content)


def cmd_import(engine, args):
    """Import knowledge tree from file."""
    file_path = Path(args.file)
    if not file_path.exists():
        print(f"  {c('❌', Colors.RED)} File not found: {args.file}")
        return

    try:
        content = file_path.read_text(encoding="utf-8")
        data = json.loads(content)

        imported = 0
        for nid, ndata in data.get("nodes", {}).items():
            from .engine import KnowledgeNode
            node = KnowledgeNode.from_dict(ndata)
            if node.id not in engine.nodes:
                engine.nodes[node.id] = node
                engine.index.add_document(node.id, node.get_full_text())
                imported += 1

        engine.root_ids = data.get("root_ids", engine.root_ids)
        engine.save()
        print(f"  {c('✅', Colors.BRIGHT_GREEN)} Imported {bold(str(imported))} nodes from {args.file}")
    except (json.JSONDecodeError, KeyError) as e:
        print(f"  {c('❌', Colors.RED)} Import failed: {e}")


def cmd_stats(engine, args):
    """Show statistics dashboard."""
    stats = engine.get_stats()
    print(StatsRenderer.render_dashboard(stats))


# Color references for commands
class Colors:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"
    BRIGHT_GREEN = "\033[92m"
    BRIGHT_YELLOW = "\033[93m"
    BRIGHT_BLUE = "\033[94m"
    BRIGHT_CYAN = "\033[96m"
    BRIGHT_WHITE = "\033[97m"


def main():
    """Main entry point."""
    args = parse_args()

    # Handle version
    if args.version:
        from . import __version__
        print(f"  🌳 MindTree v{__version__}")
        return

    # Handle help
    if args.command == "help" or args.command is None:
        print_banner()
        print_help()
        return

    # Initialize engine
    engine = MindTreeEngine(data_dir=args.data_dir)
    engine.initialize()

    # Dispatch command
    commands = {
        "init": cmd_init,
        "add": cmd_add,
        "show": cmd_show,
        "edit": cmd_edit,
        "delete": cmd_delete,
        "link": cmd_link,
        "tree": cmd_tree,
        "search": cmd_search,
        "path": cmd_path,
        "tags": cmd_tags,
        "recent": cmd_recent,
        "export": cmd_export,
        "import": cmd_import,
        "stats": cmd_stats,
    }

    handler = commands.get(args.command)
    if handler:
        handler(engine, args)
    else:
        print(f"  {c('❌', Colors.RED)} Unknown command: {args.command}")
        print(f"  Run {bold('mindtree help')} for available commands")


if __name__ == "__main__":
    main()

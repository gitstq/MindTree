"""
MindTree Core Engine - Knowledge tree storage, indexing, and search.

Manages the hierarchical knowledge tree structure with nodes,
edges, tags, and full-text search capabilities.
"""

import json
import os
import re
import hashlib
import time
from datetime import datetime
from pathlib import Path
from collections import defaultdict


class KnowledgeNode:
    """A single node in the knowledge tree."""

    def __init__(self, node_id, title, content="", node_type="note",
                 tags=None, metadata=None, parent_id=None, importance=0):
        self.id = node_id
        self.title = title
        self.content = content
        self.node_type = node_type  # note, concept, reference, task, idea
        self.tags = tags or []
        self.metadata = metadata or {}
        self.parent_id = parent_id
        self.children_ids = []
        self.created_at = (metadata or {}).get("created_at", datetime.now().isoformat())
        self.updated_at = datetime.now().isoformat()
        self.access_count = 0
        self.importance = importance  # 0-10 scale

    def to_dict(self):
        """Serialize node to dictionary."""
        return {
            "id": self.id,
            "title": self.title,
            "content": self.content,
            "node_type": self.node_type,
            "tags": self.tags,
            "metadata": self.metadata,
            "parent_id": self.parent_id,
            "children_ids": self.children_ids,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "access_count": self.access_count,
            "importance": self.importance,
        }

    @classmethod
    def from_dict(cls, data):
        """Deserialize node from dictionary."""
        node = cls(
            node_id=data["id"],
            title=data["title"],
            content=data.get("content", ""),
            node_type=data.get("node_type", "note"),
            tags=data.get("tags", []),
            metadata=data.get("metadata", {}),
            parent_id=data.get("parent_id"),
        )
        node.children_ids = data.get("children_ids", [])
        node.created_at = data.get("created_at", node.created_at)
        node.updated_at = data.get("updated_at", node.updated_at)
        node.access_count = data.get("access_count", 0)
        node.importance = data.get("importance", 0)
        return node

    def get_full_text(self):
        """Get combined text for search indexing."""
        parts = [self.title, self.content, " ".join(self.tags)]
        return " ".join(parts)

    def generate_id(self, title=None):
        """Generate a deterministic ID from title."""
        text = title or self.title
        raw = f"{text}-{time.time()}"
        return hashlib.md5(raw.encode()).hexdigest()[:12]


class InvertedIndex:
    """Simple inverted index for full-text search."""

    def __init__(self):
        self.index = defaultdict(list)  # token -> [(node_id, score)]
        self.doc_lengths = {}  # node_id -> doc_length
        self.avg_doc_length = 0
        self.total_docs = 0

    def tokenize(self, text):
        """Tokenize text into lowercase terms."""
        text = text.lower()
        # Split on non-alphanumeric characters, keep CJK characters
        tokens = re.findall(r'[\w\u4e00-\u9fff]+', text)
        # Generate bigrams for better matching
        bigrams = []
        for i in range(len(tokens) - 1):
            bigrams.append(f"{tokens[i]}_{tokens[i+1]}")
        return tokens + bigrams

    def add_document(self, node_id, text):
        """Index a document."""
        tokens = self.tokenize(text)
        self.doc_lengths[node_id] = len(tokens)
        self.total_docs = len(self.doc_lengths)
        self.avg_doc_length = sum(self.doc_lengths.values()) / max(self.total_docs, 1)

        # Remove old entries for this document
        self.remove_document(node_id)

        # Count term frequencies
        tf_counts = defaultdict(int)
        for token in tokens:
            tf_counts[token] += 1

        # Calculate TF-IDF-like scores
        for token, count in tf_counts.items():
            tf = count / max(len(tokens), 1)
            # Approximate IDF
            df = len(self.index.get(token, []))
            idf = 1.0 + (self.total_docs / max(df + 1, 1))
            score = tf * idf
            self.index[token].append((node_id, score))

    def remove_document(self, node_id):
        """Remove a document from the index."""
        for token in list(self.index.keys()):
            self.index[token] = [
                (nid, score) for nid, score in self.index[token]
                if nid != node_id
            ]
            if not self.index[token]:
                del self.index[token]
        self.doc_lengths.pop(node_id, None)
        self.total_docs = len(self.doc_lengths)
        self.avg_doc_length = sum(self.doc_lengths.values()) / max(self.total_docs, 1)

    def search(self, query, limit=20):
        """Search for documents matching the query."""
        query_tokens = self.tokenize(query)
        if not query_tokens:
            return []

        scores = defaultdict(float)
        for token in query_tokens:
            if token in self.index:
                for node_id, score in self.index[token]:
                    scores[node_id] += score

        # Sort by score descending
        results = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return results[:limit]


class MindTreeEngine:
    """Core knowledge tree engine."""

    NODE_TYPES = ["note", "concept", "reference", "task", "idea"]

    def __init__(self, data_dir=None):
        self.nodes = {}  # id -> KnowledgeNode
        self.root_ids = []
        self.index = InvertedIndex()
        self.data_dir = Path(data_dir) if data_dir else Path.home() / ".mindtree"
        self.tree_file = self.data_dir / "mindtree.json"
        self.stats = {
            "total_nodes": 0,
            "total_searches": 0,
            "total_links": 0,
            "created_at": datetime.now().isoformat(),
        }

    def initialize(self):
        """Initialize the data directory and load existing data."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if self.tree_file.exists():
            self.load()

    def add_node(self, title, content="", node_type="note", tags=None,
                 parent_id=None, importance=5):
        """Add a new knowledge node."""
        if node_type not in self.NODE_TYPES:
            raise ValueError(f"Invalid node type: {node_type}. Must be one of: {self.NODE_TYPES}")

        node = KnowledgeNode(
            node_id="",
            title=title.strip(),
            content=content.strip(),
            node_type=node_type,
            tags=[t.strip().lower() for t in (tags or [])],
            parent_id=parent_id,
            importance=max(0, min(10, importance)),
        )
        node.id = node.generate_id(title)

        if node.id in self.nodes:
            # Regenerate with timestamp to avoid collision
            node.id = node.generate_id(f"{title}-{time.time()}")

        # Set parent-child relationship
        if parent_id and parent_id in self.nodes:
            self.nodes[parent_id].children_ids.append(node.id)
        else:
            self.root_ids.append(node.id)

        self.nodes[node.id] = node
        self.index.add_document(node.id, node.get_full_text())
        self._update_stats()
        return node

    def get_node(self, node_id):
        """Get a node by ID."""
        node = self.nodes.get(node_id)
        if node:
            node.access_count += 1
        return node

    def update_node(self, node_id, title=None, content=None, tags=None,
                    importance=None, node_type=None):
        """Update an existing node."""
        node = self.nodes.get(node_id)
        if not node:
            raise KeyError(f"Node not found: {node_id}")

        if title is not None:
            node.title = title.strip()
        if content is not None:
            node.content = content.strip()
        if tags is not None:
            node.tags = [t.strip().lower() for t in tags]
        if importance is not None:
            node.importance = max(0, min(10, importance))
        if node_type is not None and node_type in self.NODE_TYPES:
            node.node_type = node_type

        node.updated_at = datetime.now().isoformat()
        self.index.add_document(node.id, node.get_full_text())
        self._update_stats()
        return node

    def delete_node(self, node_id, recursive=False):
        """Delete a node. If recursive, also delete all children."""
        node = self.nodes.get(node_id)
        if not node:
            raise KeyError(f"Node not found: {node_id}")

        children = list(node.children_ids)
        if children and not recursive:
            raise ValueError(
                f"Node '{node.title}' has {len(children)} children. "
                f"Use recursive=True to delete all descendants."
            )

        # Recursively delete children
        for child_id in children:
            self.delete_node(child_id, recursive=True)

        # Remove from parent
        if node.parent_id and node.parent_id in self.nodes:
            parent = self.nodes[node.parent_id]
            if node_id in parent.children_ids:
                parent.children_ids.remove(node_id)

        # Remove from root
        if node_id in self.root_ids:
            self.root_ids.remove(node_id)

        # Remove from index and nodes
        self.index.remove_document(node_id)
        del self.nodes[node_id]
        self._update_stats()
        return True

    def link_nodes(self, source_id, target_id, relation="related"):
        """Create a link between two nodes."""
        if source_id not in self.nodes or target_id not in self.nodes:
            raise KeyError("Both nodes must exist to create a link")

        source = self.nodes[source_id]
        if "links" not in source.metadata:
            source.metadata["links"] = []

        # Avoid duplicate links
        existing = [l for l in source.metadata["links"] if l["target"] == target_id]
        if not existing:
            source.metadata["links"].append({
                "target": target_id,
                "relation": relation,
                "created_at": datetime.now().isoformat(),
            })
            self.stats["total_links"] += 1

        return True

    def search(self, query, limit=20, node_type=None, tags=None):
        """Search the knowledge tree."""
        self.stats["total_searches"] += 1

        # If query is empty but tags are provided, search all nodes
        if query.strip():
            results = self.index.search(query, limit=limit * 3)
        else:
            results = [(nid, 1.0) for nid in self.nodes.keys()]

        # Filter by node_type
        if node_type:
            results = [
                (nid, score) for nid, score in results
                if self.nodes[nid].node_type == node_type
            ]

        # Filter by tags
        if tags:
            tag_set = set(t.lower() for t in tags)
            results = [
                (nid, score) for nid, score in results
                if tag_set & set(self.nodes[nid].tags)
            ]

        # Build result objects
        output = []
        for node_id, score in results[:limit]:
            node = self.nodes[node_id]
            output.append({
                "id": node.id,
                "title": node.title,
                "type": node.node_type,
                "tags": node.tags,
                "score": round(score, 4),
                "importance": node.importance,
                "updated_at": node.updated_at,
                "preview": node.content[:120] + "..." if len(node.content) > 120 else node.content,
            })

        return output

    def get_tree(self, node_id=None, depth=3):
        """Get tree structure starting from a node."""
        if node_id is None:
            # Return forest of root nodes
            trees = []
            for rid in self.root_ids:
                if rid in self.nodes:
                    trees.append(self._build_tree(rid, depth))
            return trees
        elif node_id in self.nodes:
            return self._build_tree(node_id, depth)
        return None

    def _build_tree(self, node_id, depth, current_depth=0):
        """Recursively build tree structure."""
        node = self.nodes.get(node_id)
        if not node:
            return None

        result = {
            "id": node.id,
            "title": node.title,
            "type": node.node_type,
            "tags": node.tags,
            "importance": node.importance,
            "children_count": len(node.children_ids),
        }

        if current_depth < depth and node.children_ids:
            result["children"] = []
            for cid in node.children_ids:
                child = self._build_tree(cid, depth, current_depth + 1)
                if child:
                    result["children"].append(child)

        return result

    def get_stats(self):
        """Get knowledge tree statistics."""
        type_counts = defaultdict(int)
        tag_counts = defaultdict(int)
        total_content = 0

        for node in self.nodes.values():
            type_counts[node.node_type] += 1
            total_content += len(node.content)
            for tag in node.tags:
                tag_counts[tag] += 1

        return {
            "total_nodes": len(self.nodes),
            "root_nodes": len(self.root_ids),
            "total_links": self.stats.get("total_links", 0),
            "total_searches": self.stats.get("total_searches", 0),
            "total_content_chars": total_content,
            "node_types": dict(type_counts),
            "top_tags": dict(sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)[:15]),
            "most_accessed": sorted(
                [(n.title, n.access_count) for n in self.nodes.values()],
                key=lambda x: x[1], reverse=True
            )[:5],
            "highest_importance": sorted(
                [(n.title, n.importance) for n in self.nodes.values()],
                key=lambda x: x[1], reverse=True
            )[:5],
            "created_at": self.stats.get("created_at", ""),
        }

    def get_path(self, node_id):
        """Get the full path from root to a node."""
        path = []
        current = self.nodes.get(node_id)
        while current:
            path.append(current.title)
            current = self.nodes.get(current.parent_id) if current.parent_id else None
        return " > ".join(reversed(path))

    def export_markdown(self, node_id=None):
        """Export knowledge tree or subtree as Markdown."""
        lines = ["# 🌳 MindTree Knowledge Export\n"]

        if node_id:
            nodes_to_export = self._collect_descendants(node_id)
        else:
            nodes_to_export = list(self.nodes.values())

        for node in nodes_to_export:
            indent = "  " * self._get_depth(node.id)
            type_icon = {
                "note": "📝", "concept": "💡", "reference": "📚",
                "task": "✅", "idea": "🚀"
            }.get(node.node_type, "📄")

            lines.append(f"{indent}{type_icon} **{node.title}**")
            if node.tags:
                lines.append(f"{indent}  Tags: {', '.join(node.tags)}")
            if node.content:
                lines.append(f"{indent}  {node.content}")
            lines.append("")

        return "\n".join(lines)

    def _collect_descendants(self, node_id):
        """Collect a node and all its descendants."""
        result = []
        node = self.nodes.get(node_id)
        if not node:
            return result
        result.append(node)
        for cid in node.children_ids:
            result.extend(self._collect_descendants(cid))
        return result

    def _get_depth(self, node_id):
        """Get the depth of a node in the tree."""
        depth = 0
        current = self.nodes.get(node_id)
        while current and current.parent_id:
            depth += 1
            current = self.nodes.get(current.parent_id)
        return depth

    def _update_stats(self):
        """Update internal statistics."""
        self.stats["total_nodes"] = len(self.nodes)

    def save(self):
        """Save knowledge tree to disk."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        data = {
            "nodes": {nid: n.to_dict() for nid, n in self.nodes.items()},
            "root_ids": self.root_ids,
            "stats": self.stats,
            "version": "1.0.0",
            "saved_at": datetime.now().isoformat(),
        }
        with open(self.tree_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def load(self):
        """Load knowledge tree from disk."""
        if not self.tree_file.exists():
            return False

        try:
            with open(self.tree_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            self.nodes = {}
            for nid, ndata in data.get("nodes", {}).items():
                self.nodes[nid] = KnowledgeNode.from_dict(ndata)

            self.root_ids = data.get("root_ids", [])
            self.stats = data.get("stats", self.stats)

            # Rebuild index
            self.index = InvertedIndex()
            for nid, node in self.nodes.items():
                self.index.add_document(nid, node.get_full_text())

            return True
        except (json.JSONDecodeError, KeyError) as e:
            return False

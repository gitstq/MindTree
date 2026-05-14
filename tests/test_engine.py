"""Tests for MindTree core engine."""

import os
import sys
import json
import tempfile
import shutil
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from mindtree.engine import MindTreeEngine, KnowledgeNode, InvertedIndex


class TestKnowledgeNode:
    """Test KnowledgeNode class."""

    def test_create_node(self):
        node = KnowledgeNode(
            node_id="test123",
            title="Test Node",
            content="Test content here",
            node_type="note",
            tags=["python", "test"],
        )
        assert node.id == "test123"
        assert node.title == "Test Node"
        assert node.content == "Test content here"
        assert node.node_type == "note"
        assert node.tags == ["python", "test"]

    def test_to_dict_roundtrip(self):
        node = KnowledgeNode(
            node_id="abc123",
            title="Roundtrip Test",
            content="Some content",
            node_type="concept",
            tags=["ai"],
            importance=7,
        )
        d = node.to_dict()
        restored = KnowledgeNode.from_dict(d)
        assert restored.id == node.id
        assert restored.title == node.title
        assert restored.content == node.content
        assert restored.node_type == node.node_type
        assert restored.tags == node.tags
        assert restored.importance == 7

    def test_get_full_text(self):
        node = KnowledgeNode(
            node_id="test1",
            title="Python Tips",
            content="How to use decorators",
            tags=["python", "programming"],
        )
        text = node.get_full_text()
        assert "Python Tips" in text
        assert "How to use decorators" in text
        assert "python" in text
        assert "programming" in text

    def test_generate_id(self):
        node = KnowledgeNode(node_id="", title="Test Title")
        node_id = node.generate_id("Test Title")
        assert isinstance(node_id, str)
        assert len(node_id) == 12


class TestInvertedIndex:
    """Test InvertedIndex class."""

    def test_add_and_search(self):
        index = InvertedIndex()
        index.add_document("doc1", "Python programming language")
        index.add_document("doc2", "JavaScript web development")
        index.add_document("doc3", "Python machine learning")

        results = index.search("Python")
        assert len(results) >= 1
        doc_ids = [r[0] for r in results]
        assert "doc1" in doc_ids
        assert "doc3" in doc_ids

    def test_remove_document(self):
        index = InvertedIndex()
        index.add_document("doc1", "test document one")
        index.add_document("doc2", "test document two")
        index.remove_document("doc1")

        results = index.search("test")
        doc_ids = [r[0] for r in results]
        assert "doc1" not in doc_ids
        assert "doc2" in doc_ids

    def test_empty_search(self):
        index = InvertedIndex()
        results = index.search("")
        assert results == []

    def test_chinese_tokenization(self):
        index = InvertedIndex()
        index.add_document("doc1", "机器学习 深度学习 人工智能")
        results = index.search("机器学习")
        assert len(results) >= 1
        assert results[0][0] == "doc1"

    def test_search_limit(self):
        index = InvertedIndex()
        for i in range(10):
            index.add_document(f"doc{i}", f"test document number {i}")
        results = index.search("test", limit=3)
        assert len(results) <= 3


class TestMindTreeEngine:
    """Test MindTreeEngine class."""

    def setup_method(self):
        self.tmpdir = tempfile.mkdtemp()
        self.engine = MindTreeEngine(data_dir=self.tmpdir)
        self.engine.initialize()

    def teardown_method(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_initialize(self):
        assert self.engine.data_dir.exists()
        assert self.engine.nodes == {}

    def test_add_node(self):
        node = self.engine.add_node(
            title="Test Note",
            content="This is a test note",
            tags=["test"],
        )
        assert node.id in self.engine.nodes
        assert node.title == "Test Note"
        assert len(self.engine.nodes) == 1

    def test_add_node_with_parent(self):
        parent = self.engine.add_node(title="Parent", content="Parent content")
        child = self.engine.add_node(
            title="Child",
            content="Child content",
            parent_id=parent.id,
        )
        assert child.parent_id == parent.id
        assert child.id in parent.children_ids
        assert child.id not in self.engine.root_ids

    def test_get_node(self):
        node = self.engine.add_node(title="Get Test")
        retrieved = self.engine.get_node(node.id)
        assert retrieved is not None
        assert retrieved.title == "Get Test"
        assert retrieved.access_count == 1

    def test_update_node(self):
        node = self.engine.add_node(title="Original", content="Original content")
        updated = self.engine.update_node(
            node.id, title="Updated", content="New content"
        )
        assert updated.title == "Updated"
        assert updated.content == "New content"

    def test_delete_node(self):
        node = self.engine.add_node(title="Delete Me")
        self.engine.delete_node(node.id)
        assert node.id not in self.engine.nodes

    def test_delete_node_recursive(self):
        parent = self.engine.add_node(title="Parent")
        child = self.engine.add_node(title="Child", parent_id=parent.id)
        grandchild = self.engine.add_node(title="Grandchild", parent_id=child.id)

        self.engine.delete_node(parent.id, recursive=True)
        assert parent.id not in self.engine.nodes
        assert child.id not in self.engine.nodes
        assert grandchild.id not in self.engine.nodes

    def test_delete_node_non_recursive_fails(self):
        parent = self.engine.add_node(title="Parent")
        self.engine.add_node(title="Child", parent_id=parent.id)
        try:
            self.engine.delete_node(parent.id, recursive=False)
            assert False, "Should have raised ValueError"
        except ValueError:
            pass

    def test_link_nodes(self):
        node1 = self.engine.add_node(title="Node 1")
        node2 = self.engine.add_node(title="Node 2")
        self.engine.link_nodes(node1.id, node2.id, "related")
        assert len(node1.metadata["links"]) == 1
        assert node1.metadata["links"][0]["target"] == node2.id

    def test_search(self):
        self.engine.add_node(title="Python Programming", content="Learn Python basics", tags=["python"])
        self.engine.add_node(title="JavaScript Guide", content="Web development with JS", tags=["javascript"])
        self.engine.add_node(title="Python ML", content="Machine learning with Python", tags=["python", "ml"])

        results = self.engine.search("Python")
        assert len(results) >= 2

    def test_search_with_type_filter(self):
        self.engine.add_node(title="Note 1", node_type="note", tags=["python"])
        self.engine.add_node(title="Concept 1", node_type="concept", tags=["python"])

        results = self.engine.search("python", node_type="concept")
        assert len(results) == 1
        assert results[0]["type"] == "concept"

    def test_search_with_tag_filter(self):
        self.engine.add_node(title="AI Research", tags=["ai", "research"])
        self.engine.add_node(title="Web Dev", tags=["web", "dev"])

        results = self.engine.search("", tags=["ai"])
        assert len(results) == 1

    def test_get_tree(self):
        root = self.engine.add_node(title="Root")
        child1 = self.engine.add_node(title="Child 1", parent_id=root.id)
        child2 = self.engine.add_node(title="Child 2", parent_id=root.id)
        self.engine.add_node(title="Grandchild", parent_id=child1.id)

        tree = self.engine.get_tree()
        assert len(tree) == 1
        assert tree[0]["title"] == "Root"
        assert len(tree[0]["children"]) == 2

    def test_get_path(self):
        root = self.engine.add_node(title="Root")
        child = self.engine.add_node(title="Child", parent_id=root.id)
        grandchild = self.engine.add_node(title="Grandchild", parent_id=child.id)

        path = self.engine.get_path(grandchild.id)
        assert "Root > Child > Grandchild" == path

    def test_export_markdown(self):
        self.engine.add_node(title="Note 1", content="Content 1", tags=["test"])
        self.engine.add_node(title="Note 2", content="Content 2", tags=["demo"])

        md = self.engine.export_markdown()
        assert "# 🌳 MindTree Knowledge Export" in md
        assert "Note 1" in md
        assert "Note 2" in md

    def test_save_and_load(self):
        self.engine.add_node(title="Saved Node", content="Persisted content", tags=["save"])
        self.engine.save()

        new_engine = MindTreeEngine(data_dir=self.tmpdir)
        new_engine.initialize()
        assert len(new_engine.nodes) == 1
        node = list(new_engine.nodes.values())[0]
        assert node.title == "Saved Node"
        assert node.content == "Persisted content"

    def test_stats(self):
        self.engine.add_node(title="N1", node_type="note", tags=["a", "b"])
        self.engine.add_node(title="N2", node_type="concept", tags=["a", "c"])
        self.engine.add_node(title="N3", node_type="task", tags=["b"])

        stats = self.engine.get_stats()
        assert stats["total_nodes"] == 3
        assert stats["root_nodes"] == 3
        assert stats["node_types"]["note"] == 1
        assert stats["node_types"]["concept"] == 1
        assert stats["node_types"]["task"] == 1

    def test_invalid_node_type(self):
        try:
            self.engine.add_node(title="Bad", node_type="invalid")
            assert False, "Should have raised ValueError"
        except ValueError:
            pass

    def test_update_nonexistent_node(self):
        try:
            self.engine.update_node("nonexistent", title="New Title")
            assert False, "Should have raised KeyError"
        except KeyError:
            pass

    def test_import_export_json_roundtrip(self):
        self.engine.add_node(title="Export Test", content="Test content", tags=["export"])
        self.engine.save()

        # Export
        data = {
            "nodes": {nid: n.to_dict() for nid, n in self.engine.nodes.items()},
            "root_ids": self.engine.root_ids,
        }
        json_str = json.dumps(data, ensure_ascii=False, indent=2)

        # Import into new engine
        new_engine = MindTreeEngine(data_dir=tempfile.mkdtemp())
        new_engine.initialize()
        import_data = json.loads(json_str)
        for nid, ndata in import_data["nodes"].items():
            node = KnowledgeNode.from_dict(ndata)
            new_engine.nodes[node.id] = node
            new_engine.index.add_document(node.id, node.get_full_text())

        assert len(new_engine.nodes) == 1
        node = list(new_engine.nodes.values())[0]
        assert node.title == "Export Test"


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])

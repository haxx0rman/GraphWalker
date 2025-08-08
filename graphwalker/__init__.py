"""
GraphWalker: A powerful, domain-agnostic knowledge graph traversal library.
"""

from .core import Node, Edge, NodeType, TraversalResult, GraphBackend, GraphWalker
from .lightrag_backend import LightRAGBackend
from .traversal import (
    TraversalStrategy, 
    DepthFirstStrategy, 
    BreadthFirstStrategy, 
    MindMapStrategy,
    get_strategy
)
from .metrics import NodeImportanceCalculator
from .tree_mapper import TreeMapper, TreeNode
from .graph_splitter import GraphSplitter, SourceGraph
from .multi_graph_traversal import MultiGraphTraversal, GraphScope, MultiGraphTraversalResult

__version__ = "1.0.0"
__all__ = [
    "Node", "Edge", "NodeType", "TraversalResult", "GraphBackend", "GraphWalker",
    "LightRAGBackend",
    "TraversalStrategy", "DepthFirstStrategy", "BreadthFirstStrategy", "MindMapStrategy",
    "get_strategy",
    "NodeImportanceCalculator", 
    "TreeMapper", "TreeNode",
    "GraphSplitter", "SourceGraph",
    "MultiGraphTraversal", "GraphScope", "MultiGraphTraversalResult"
]

# CLI entry point
def main():
    """Entry point for the CLI."""
    from .cli import main as cli_main
    return cli_main()

from .core import GraphWalker, Node, Edge, TraversalResult
from .lightrag_backend import LightRAGBackend
from .traversal import (
    TraversalStrategy, 
    DepthFirstStrategy, 
    BreadthFirstStrategy,
    CoreNodeStrategy,
    MindMapStrategy
)
from .metrics import (
    NodeImportanceCalculator,
    CentralityMeasures,
    GraphMetrics
)
from .graph_splitter import GraphSplitter, SourceGraph

__version__ = "0.1.0"
__author__ = "GraphWalker Development Team"

__all__ = [
    "GraphWalker",
    "Node", 
    "Edge",
    "TraversalResult",
    "LightRAGBackend",
    "TraversalStrategy",
    "DepthFirstStrategy",
    "BreadthFirstStrategy", 
    "CoreNodeStrategy",
    "MindMapStrategy",
    "NodeImportanceCalculator",
    "CentralityMeasures",
    "GraphMetrics",
    "GraphSplitter",
    "SourceGraph"
]
"""
GraphWalker: A Python module for traversing knowledge graphs.

This module provides tools for identifying core nodes and traversing
knowledge graphs in a mind-map style fashion using LightRAG as the backend.
"""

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
    "GraphMetrics"
]
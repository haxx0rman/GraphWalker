"""
Core classes and interfaces for GraphWalker.
"""

from typing import Dict, List, Optional, Any, Set, Union, Tuple
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
import asyncio
from enum import Enum


class NodeType(Enum):
    """Types of nodes in the knowledge graph."""
    ENTITY = "entity"
    CONCEPT = "concept"
    RELATION = "relation"


@dataclass
class Node:
    """Represents a node in the knowledge graph."""
    id: str
    name: str
    node_type: NodeType
    description: Optional[str] = None
    properties: Dict[str, Any] = field(default_factory=dict)
    importance_score: float = 0.0
    centrality_scores: Dict[str, float] = field(default_factory=dict)
    
    def __hash__(self):
        return hash(self.id)


@dataclass 
class Edge:
    """Represents an edge between two nodes."""
    source: Node
    target: Node
    relationship_type: str
    weight: float = 1.0
    properties: Dict[str, Any] = field(default_factory=dict)
    
    def __hash__(self):
        return hash((self.source.id, self.target.id, self.relationship_type))


@dataclass
class TraversalResult:
    """Result of a graph traversal operation."""
    starting_nodes: List[Node]
    visited_nodes: List[Node]
    edges_traversed: List[Edge]
    traversal_path: List[str]
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def node_count(self) -> int:
        return len(self.visited_nodes)
    
    @property
    def edge_count(self) -> int:
        return len(self.edges_traversed)


class GraphBackend(ABC):
    """Abstract base class for knowledge graph backends."""
    
    @abstractmethod
    async def get_nodes(self, filters: Optional[Dict[str, Any]] = None) -> List[Node]:
        """Retrieve nodes from the graph."""
        pass
    
    @abstractmethod
    async def get_edges(self, node_ids: Optional[List[str]] = None) -> List[Edge]:
        """Retrieve edges from the graph."""
        pass
    
    @abstractmethod
    async def get_neighbors(self, node_id: str, max_depth: int = 1) -> List[Node]:
        """Get neighboring nodes."""
        pass
    
    @abstractmethod
    async def search_nodes(self, query: str, limit: int = 10) -> List[Node]:
        """Search for nodes based on a query."""
        pass
    
    @abstractmethod
    async def get_node_by_id(self, node_id: str) -> Optional[Node]:
        """Get a specific node by ID."""
        pass


class GraphWalker:
    """
    Main class for traversing knowledge graphs.
    
    Provides functionality to identify core nodes and traverse graphs
    in various patterns including mind-map style exploration.
    """
    
    def __init__(self, backend: GraphBackend):
        """
        Initialize GraphWalker with a backend.
        
        Args:
            backend: The graph backend to use for data access
        """
        self.backend = backend
        self._node_cache: Dict[str, Node] = {}
        self._edge_cache: Dict[str, List[Edge]] = {}
    
    async def find_core_nodes(
        self,
        criteria: str = "centrality",
        limit: int = 10000,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Node]:
        """
        Identify core nodes in the knowledge graph.
        
        Args:
            criteria: Method for identifying core nodes ("centrality", "degree", "importance")
            limit: Maximum number of core nodes to return
            filters: Optional filters to apply when searching for nodes
            
        Returns:
            List of core nodes
        """
        from .metrics import NodeImportanceCalculator
        
        # Get all nodes (or filtered subset)
        nodes = await self.backend.get_nodes(filters)
        
        if not nodes:
            return []
        
        # Calculate importance scores
        calculator = NodeImportanceCalculator(self.backend)
        scored_nodes = await calculator.calculate_importance(nodes, criteria)
        
        # Sort by importance and return top nodes
        scored_nodes.sort(key=lambda n: n.importance_score, reverse=True)
        return scored_nodes[:limit]
    
    async def traverse_from_core(
        self,
        strategy: str = "mindmap",
        max_depth: int = 500,
        max_nodes: int = 20000,
        core_node_criteria: str = "centrality",
        core_node_limit: int = 2000
    ) -> TraversalResult:
        """
        Start traversal from core nodes using specified strategy.
        
        Args:
            strategy: Traversal strategy ("mindmap", "breadth_first", "depth_first")
            max_depth: Maximum depth to traverse
            max_nodes: Maximum number of nodes to visit
            core_node_criteria: Criteria for identifying core nodes
            core_node_limit: Number of core nodes to start from
            
        Returns:
            TraversalResult containing the traversal information
        """
        from .traversal import get_strategy
        
        # Find core nodes to start from
        core_nodes = await self.find_core_nodes(
            criteria=core_node_criteria,
            limit=core_node_limit
        )
        
        if not core_nodes:
            return TraversalResult(
                starting_nodes=[],
                visited_nodes=[],
                edges_traversed=[],
                traversal_path=[]
            )
        
        # Get traversal strategy
        traversal_strategy = get_strategy(strategy)
        
        # Perform traversal
        result = await traversal_strategy.traverse(
            self.backend,
            starting_nodes=core_nodes,
            max_depth=max_depth,
            max_nodes=max_nodes
        )
        
        return result
    
    async def explore_around_node(
        self,
        node_id: str,
        strategy: str = "mindmap",
        max_depth: int = 500,
        max_nodes: int = 10000
    ) -> TraversalResult:
        """
        Explore the graph around a specific node.
        
        Args:
            node_id: ID of the node to explore around
            strategy: Traversal strategy to use
            max_depth: Maximum depth to explore
            max_nodes: Maximum number of nodes to visit
            
        Returns:
            TraversalResult containing the exploration information
        """
        from .traversal import get_strategy
        
        # Get the starting node
        node = await self.backend.get_node_by_id(node_id)
        if not node:
            raise ValueError(f"Node with ID '{node_id}' not found")
        
        # Get traversal strategy
        traversal_strategy = get_strategy(strategy)
        
        # Perform traversal
        result = await traversal_strategy.traverse(
            self.backend,
            starting_nodes=[node],
            max_depth=max_depth,
            max_nodes=max_nodes
        )
        
        return result
    
    async def search_and_explore(
        self,
        query: str,
        strategy: str = "mindmap",
        max_depth: int = 2,
        max_nodes: int = 25,
        search_limit: int = 5
    ) -> TraversalResult:
        """
        Search for nodes matching a query and explore around them.
        
        Args:
            query: Search query
            strategy: Traversal strategy to use
            max_depth: Maximum depth to explore
            max_nodes: Maximum number of nodes to visit
            search_limit: Maximum number of search results to use as starting points
            
        Returns:
            TraversalResult containing the exploration information
        """
        from .traversal import get_strategy
        
        # Search for relevant nodes
        search_results = await self.backend.search_nodes(query, limit=search_limit)
        
        if not search_results:
            return TraversalResult(
                starting_nodes=[],
                visited_nodes=[],
                edges_traversed=[],
                traversal_path=[]
            )
        
        # Get traversal strategy
        traversal_strategy = get_strategy(strategy)
        
        # Perform traversal
        result = await traversal_strategy.traverse(
            self.backend,
            starting_nodes=search_results,
            max_depth=max_depth,
            max_nodes=max_nodes
        )
        
        return result
    
    def clear_cache(self):
        """Clear the internal node and edge cache."""
        self._node_cache.clear()
        self._edge_cache.clear()
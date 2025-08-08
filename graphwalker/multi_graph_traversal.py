"""
Multi-graph traversal system that integrates with graph splitter for seamless navigation
across combined graphs and individual source sub-graphs.
"""

import json
import os
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
from enum import Enum

from .core import Node, Edge, TraversalResult, GraphBackend
from .graph_splitter import GraphSplitter, SourceGraph
from .traversal import get_strategy


class GraphScope(Enum):
    """Defines the scope of graph traversal."""
    COMBINED = "combined"           # Traverse the complete unified graph
    SINGLE_SOURCE = "single_source" # Traverse a specific source graph
    CROSS_DOCUMENT = "cross_document" # Traverse only cross-document relationships
    ALL_SOURCES = "all_sources"     # Traverse all individual source graphs


@dataclass
class MultiGraphTraversalResult:
    """Result of multi-graph traversal containing comprehensive information."""
    scope: GraphScope
    source_names: List[str]
    combined_result: Optional[TraversalResult]
    source_results: Dict[str, TraversalResult]
    cross_document_result: Optional[TraversalResult]
    total_nodes: int
    total_edges: int
    execution_time: float
    metadata: Dict[str, Any]


class MultiGraphTraversal:
    """
    Enhanced traversal system that seamlessly works with both combined and split graphs.
    
    Provides unified access to traverse:
    1. The complete combined graph
    2. Individual source-based sub-graphs
    3. Cross-document relationships only
    4. All source graphs in parallel
    """
    
    def __init__(self, backend: GraphBackend, split_graphs_dir: str = "./split_graphs"):
        """
        Initialize multi-graph traversal system.
        
        Args:
            backend: Graph backend for accessing the complete graph
            split_graphs_dir: Directory containing split graph files
        """
        self.backend = backend
        self.split_graphs_dir = split_graphs_dir
        self.splitter = GraphSplitter(backend)
        self._source_graphs: Dict[str, SourceGraph] = {}
        self._source_graphs_loaded = False
    
    async def load_source_graphs(self) -> Dict[str, SourceGraph]:
        """Load available source graphs from the split graphs directory."""
        if self._source_graphs_loaded:
            return self._source_graphs
        
        self._source_graphs = {}
        
        if not os.path.exists(self.split_graphs_dir):
            print(f"   ⚠️  Split graphs directory not found: {self.split_graphs_dir}")
            return self._source_graphs
        
        # Find all JSON files in the split graphs directory
        json_files = [f for f in os.listdir(self.split_graphs_dir) if f.endswith('.json')]
        
        for json_file in json_files:
            source_name = json_file.replace('.json', '')
            json_path = os.path.join(self.split_graphs_dir, json_file)
            
            try:
                with open(json_path, 'r', encoding='utf-8') as f:
                    graph_data = json.load(f)
                
                # Convert JSON data back to SourceGraph
                source_graph = self._json_to_source_graph(graph_data, source_name)
                self._source_graphs[source_name] = source_graph
                
                print(f"   ✅ Loaded source graph: {source_name} ({len(source_graph.nodes)} nodes)")
                
            except Exception as e:
                print(f"   ⚠️  Failed to load {json_file}: {e}")
        
        self._source_graphs_loaded = True
        return self._source_graphs
    
    def _json_to_source_graph(self, graph_data: Dict[str, Any], source_name: str) -> SourceGraph:
        """Convert JSON graph data back to SourceGraph object."""
        from .core import NodeType
        
        # Convert nodes
        nodes = []
        for node_data in graph_data.get('nodes', []):
            # Determine node type
            if node_data['type'] == 'entity':
                node_type = NodeType.ENTITY
            elif node_data['type'] == 'concept':
                node_type = NodeType.CONCEPT
            else:
                node_type = NodeType.RELATION
            
            node = Node(
                id=node_data['id'],
                name=node_data['name'],
                node_type=node_type,
                description=node_data.get('description'),
                properties=node_data.get('properties', {}),
                importance_score=node_data.get('importance_score', 0.0)
            )
            nodes.append(node)
        
        # Create node lookup for edges
        node_map = {node.id: node for node in nodes}
        
        # Convert edges
        edges = []
        for edge_data in graph_data.get('edges', []):
            # Handle both possible formats: source/target vs source_id/target_id
            source_id = edge_data.get('source') or edge_data.get('source_id')
            target_id = edge_data.get('target') or edge_data.get('target_id')
            
            source_node = node_map.get(source_id)
            target_node = node_map.get(target_id)
            
            if source_node and target_node:
                edge = Edge(
                    source=source_node,
                    target=target_node,
                    relationship_type=edge_data.get('relationship_type') or edge_data.get('type', 'related'),
                    properties=edge_data.get('properties', {}),
                    weight=edge_data.get('weight', 1.0)
                )
                edges.append(edge)
        
        return SourceGraph(
            source_id=source_name,
            source_name=source_name,
            file_path=graph_data.get('file_path'),
            nodes=nodes,
            edges=edges
        )
    
    async def get_available_sources(self) -> List[str]:
        """Get list of available source graph names."""
        await self.load_source_graphs()
        return list(self._source_graphs.keys())
    
    async def traverse(
        self,
        scope: GraphScope = GraphScope.COMBINED,
        source_names: Optional[List[str]] = None,
        strategy: str = "mindmap",
        max_depth: int = 500,
        max_nodes: int = 20000,
        starting_node_ids: Optional[List[str]] = None,
        core_node_criteria: str = "centrality",
        core_node_limit: int = 2000
    ) -> MultiGraphTraversalResult:
        """
        Perform multi-graph traversal with specified scope and parameters.
        
        Args:
            scope: Scope of traversal (combined, single_source, etc.)
            source_names: Names of specific sources to traverse (for single_source/all_sources)
            strategy: Traversal strategy ("mindmap", "breadth_first", "depth_first")
            max_depth: Maximum depth to traverse
            max_nodes: Maximum number of nodes to visit per graph
            starting_node_ids: Specific node IDs to start from (optional)
            core_node_criteria: Criteria for finding core nodes if no starting nodes provided
            core_node_limit: Number of core nodes to find
            
        Returns:
            MultiGraphTraversalResult with comprehensive traversal information
        """
        import time
        start_time = time.time()
        
        print(f"🚀 Starting multi-graph traversal with scope: {scope.value}")
        
        combined_result = None
        source_results = {}
        cross_document_result = None
        total_nodes = 0
        total_edges = 0
        
        if scope == GraphScope.COMBINED:
            # Traverse the complete unified graph
            combined_result = await self._traverse_combined_graph(
                strategy, max_depth, max_nodes, starting_node_ids,
                core_node_criteria, core_node_limit
            )
            total_nodes = len(combined_result.visited_nodes)
            total_edges = len(combined_result.edges_traversed)
            
        elif scope == GraphScope.SINGLE_SOURCE:
            # Traverse a specific source graph
            if not source_names:
                raise ValueError("source_names must be provided for SINGLE_SOURCE scope")
            
            await self.load_source_graphs()
            
            for source_name in source_names:
                if source_name not in self._source_graphs:
                    print(f"   ⚠️  Source graph not found: {source_name}")
                    continue
                
                result = await self._traverse_source_graph(
                    self._source_graphs[source_name], strategy,
                    max_depth, max_nodes, starting_node_ids,
                    core_node_criteria, core_node_limit
                )
                source_results[source_name] = result
                total_nodes += len(result.visited_nodes)
                total_edges += len(result.edges_traversed)
        
        elif scope == GraphScope.CROSS_DOCUMENT:
            # Traverse only cross-document relationships
            await self.load_source_graphs()
            
            if "cross_document" in self._source_graphs:
                cross_document_result = await self._traverse_source_graph(
                    self._source_graphs["cross_document"], strategy,
                    max_depth, max_nodes, starting_node_ids,
                    core_node_criteria, core_node_limit
                )
                total_nodes = len(cross_document_result.visited_nodes)
                total_edges = len(cross_document_result.edges_traversed)
            
        elif scope == GraphScope.ALL_SOURCES:
            # Traverse all individual source graphs in parallel
            await self.load_source_graphs()
            
            # Filter out cross_document if we only want source documents
            document_sources = {k: v for k, v in self._source_graphs.items() 
                              if k != "cross_document"}
            
            # Traverse all sources in parallel
            tasks = []
            for source_name, source_graph in document_sources.items():
                task = self._traverse_source_graph(
                    source_graph, strategy, max_depth, max_nodes,
                    starting_node_ids, core_node_criteria, core_node_limit
                )
                tasks.append((source_name, task))
            
            # Execute all traversals concurrently
            for source_name, task in tasks:
                result = await task
                source_results[source_name] = result
                total_nodes += len(result.visited_nodes)
                total_edges += len(result.edges_traversed)
        
        execution_time = time.time() - start_time
        
        result_source_names = source_names or list(source_results.keys())
        if scope == GraphScope.COMBINED:
            result_source_names = ["combined"]
        elif scope == GraphScope.CROSS_DOCUMENT:
            result_source_names = ["cross_document"]
        
        return MultiGraphTraversalResult(
            scope=scope,
            source_names=result_source_names,
            combined_result=combined_result,
            source_results=source_results,
            cross_document_result=cross_document_result,
            total_nodes=total_nodes,
            total_edges=total_edges,
            execution_time=execution_time,
            metadata={
                "strategy": strategy,
                "max_depth": max_depth,
                "max_nodes": max_nodes,
                "core_node_criteria": core_node_criteria,
                "available_sources": list(self._source_graphs.keys())
            }
        )
    
    async def _traverse_combined_graph(
        self,
        strategy: str,
        max_depth: int,
        max_nodes: int,
        starting_node_ids: Optional[List[str]],
        core_node_criteria: str,
        core_node_limit: int
    ) -> TraversalResult:
        """Traverse the complete combined graph."""
        from .core import GraphWalker
        
        walker = GraphWalker(self.backend)
        
        if starting_node_ids:
            # Start from specific nodes
            starting_nodes = []
            for node_id in starting_node_ids:
                nodes = await self.backend.search_nodes(node_id, limit=1)
                if nodes:
                    starting_nodes.extend(nodes)
            
            if starting_nodes:
                traversal_strategy = get_strategy(strategy)
                return await traversal_strategy.traverse(
                    self.backend, starting_nodes, max_depth, max_nodes
                )
        
        # Start from core nodes
        return await walker.traverse_from_core(
            strategy=strategy,
            max_depth=max_depth,
            max_nodes=max_nodes,
            core_node_criteria=core_node_criteria,
            core_node_limit=core_node_limit
        )
    
    async def _traverse_source_graph(
        self,
        source_graph: SourceGraph,
        strategy: str,
        max_depth: int,
        max_nodes: int,
        starting_node_ids: Optional[List[str]],
        core_node_criteria: str,
        core_node_limit: int
    ) -> TraversalResult:
        """Traverse a specific source graph."""
        # Create a limited backend for this source graph
        source_backend = SourceGraphBackend(source_graph)
        
        # Determine starting nodes
        starting_nodes = []
        
        if starting_node_ids:
            # Use specific starting nodes if provided
            for node_id in starting_node_ids:
                node = next((n for n in source_graph.nodes if n.id == node_id), None)
                if node:
                    starting_nodes.append(node)
        
        if not starting_nodes:
            # Find core nodes within this source graph
            from .metrics import NodeImportanceCalculator
            
            calculator = NodeImportanceCalculator(source_backend)
            scored_nodes = await calculator.calculate_importance(
                source_graph.nodes, core_node_criteria
            )
            scored_nodes.sort(key=lambda n: n.importance_score, reverse=True)
            starting_nodes = scored_nodes[:min(core_node_limit, len(scored_nodes))]
        
        if not starting_nodes:
            # Fall back to first few nodes
            starting_nodes = source_graph.nodes[:min(10, len(source_graph.nodes))]
        
        # Perform traversal using the source backend
        traversal_strategy = get_strategy(strategy)
        return await traversal_strategy.traverse(
            source_backend,
            starting_nodes=starting_nodes,
            max_depth=max_depth,
            max_nodes=min(max_nodes, len(source_graph.nodes))
        )
    
    async def find_nodes_across_sources(
        self,
        search_term: str,
        source_names: Optional[List[str]] = None
    ) -> Dict[str, List[Node]]:
        """
        Search for nodes across multiple source graphs.
        
        Args:
            search_term: Term to search for in node names/descriptions
            source_names: Specific sources to search (None for all)
            
        Returns:
            Dictionary mapping source names to matching nodes
        """
        await self.load_source_graphs()
        
        search_sources = source_names or list(self._source_graphs.keys())
        results = {}
        
        for source_name in search_sources:
            if source_name not in self._source_graphs:
                continue
            
            source_graph = self._source_graphs[source_name]
            matching_nodes = []
            
            search_lower = search_term.lower()
            for node in source_graph.nodes:
                if (search_lower in node.name.lower() or 
                    (node.description and search_lower in node.description.lower())):
                    matching_nodes.append(node)
            
            if matching_nodes:
                results[source_name] = matching_nodes
        
        return results
    
    async def get_source_statistics(self) -> Dict[str, Dict[str, Any]]:
        """Get statistics for all available source graphs."""
        await self.load_source_graphs()
        
        stats = {}
        for source_name, source_graph in self._source_graphs.items():
            # Count node types
            entity_count = sum(1 for n in source_graph.nodes if n.node_type.value == 'entity')
            concept_count = sum(1 for n in source_graph.nodes if n.node_type.value == 'concept')
            
            stats[source_name] = {
                "total_nodes": len(source_graph.nodes),
                "total_edges": len(source_graph.edges),
                "entity_nodes": entity_count,
                "concept_nodes": concept_count,
                "edge_node_ratio": len(source_graph.edges) / len(source_graph.nodes) if source_graph.nodes else 0
            }
        
        return stats


class SourceGraphBackend(GraphBackend):
    """
    Limited backend implementation that operates on a single SourceGraph.
    Used for traversing individual source graphs.
    """
    
    def __init__(self, source_graph: SourceGraph):
        """Initialize with a source graph."""
        self.source_graph = source_graph
        self._node_map = {node.id: node for node in source_graph.nodes}
        self._adjacency = self._build_adjacency()
    
    def _build_adjacency(self) -> Dict[str, List[Node]]:
        """Build adjacency list for efficient neighbor lookups."""
        adjacency = {node.id: [] for node in self.source_graph.nodes}
        
        for edge in self.source_graph.edges:
            adjacency[edge.source.id].append(edge.target)
            adjacency[edge.target.id].append(edge.source)
        
        return adjacency
    
    async def get_nodes(self, filters: Optional[Dict[str, Any]] = None) -> List[Node]:
        """Get all nodes in this source graph."""
        nodes = self.source_graph.nodes
        
        if filters:
            # Apply basic filtering
            filtered_nodes = []
            for node in nodes:
                match = True
                for key, value in filters.items():
                    if key == "node_type" and node.node_type.value != value:
                        match = False
                        break
                    elif key == "name_contains" and value.lower() not in node.name.lower():
                        match = False
                        break
                if match:
                    filtered_nodes.append(node)
            return filtered_nodes
        
        return nodes
    
    async def get_edges(self, node_ids: Optional[List[str]] = None) -> List[Edge]:
        """Get edges in this source graph, optionally filtered by node IDs."""
        edges = self.source_graph.edges
        
        if node_ids:
            # Filter edges that involve any of the specified node IDs
            node_id_set = set(node_ids)
            filtered_edges = []
            for edge in edges:
                if edge.source.id in node_id_set or edge.target.id in node_id_set:
                    filtered_edges.append(edge)
            return filtered_edges
        
        return edges
    
    async def get_neighbors(self, node_id: str, max_depth: int = 1) -> List[Node]:
        """Get neighbors of a specific node."""
        if node_id not in self._adjacency:
            return []
        
        if max_depth == 1:
            return self._adjacency[node_id]
        
        # For deeper traversal, use BFS
        visited = set()
        queue = [(node_id, 0)]
        neighbors = []
        
        while queue:
            current_id, depth = queue.pop(0)
            
            if depth >= max_depth:
                continue
            
            if current_id in visited:
                continue
                
            visited.add(current_id)
            
            for neighbor in self._adjacency.get(current_id, []):
                if neighbor.id not in visited:
                    neighbors.append(neighbor)
                    queue.append((neighbor.id, depth + 1))
        
        return neighbors
    
    async def search_nodes(self, query: str, limit: int = 100) -> List[Node]:
        """Search for nodes by name or description."""
        query_lower = query.lower()
        matches = []
        
        for node in self.source_graph.nodes:
            if (query_lower in node.name.lower() or 
                (node.description and query_lower in node.description.lower())):
                matches.append(node)
                
                if len(matches) >= limit:
                    break
        
        return matches
    
    async def get_node_by_id(self, node_id: str) -> Optional[Node]:
        """Get a specific node by ID."""
        return self._node_map.get(node_id)

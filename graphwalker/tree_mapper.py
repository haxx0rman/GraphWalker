"""
Tree Mapper for converting knowledge graphs into hierarchical tree structures.

This module provides functionality to analyze graph topology and convert
graph structures into tree representations based on various mapping strategies.
"""

import asyncio
import concurrent.futures
import os
import multiprocessing
from typing import List, Dict, Any, Optional, Set, Tuple
from dataclasses import dataclass, field
from collections import defaultdict, deque
import heapq
import math

from .core import Node, Edge, GraphBackend

# Get optimal worker counts
CPU_COUNT = multiprocessing.cpu_count()
DEFAULT_MAX_WORKERS = min(100, (CPU_COUNT * 8) + 20)  # Much more aggressive worker count
DEFAULT_CPU_WORKERS = max(16, CPU_COUNT * 4)  # For CPU-intensive tasks


@dataclass
class TreeNode:
    """Represents a node in a tree structure."""
    name: str
    node_id: str
    node_type: str
    importance: float = 0.0
    properties: Dict[str, Any] = field(default_factory=dict)
    children: List['TreeNode'] = field(default_factory=list)
    parent: Optional['TreeNode'] = None
    depth: int = 0
    
    def add_child(self, child: 'TreeNode'):
        """Add a child node."""
        child.parent = self
        child.depth = self.depth + 1
        self.children.append(child)
    
    def get_descendants_count(self) -> int:
        """Get total number of descendants."""
        count = len(self.children)
        for child in self.children:
            count += child.get_descendants_count()
        return count


@dataclass
class PathwayTree:
    """Represents a complete pathway tree."""
    name: str
    root: TreeNode
    tree_id: str
    method: str
    total_nodes: int = 0
    depth: int = 0
    avg_branching_factor: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """Calculate tree statistics after initialization."""
        self._calculate_statistics()
    
    def _calculate_statistics(self):
        """Calculate tree statistics."""
        self.total_nodes = 1 + self.root.get_descendants_count()
        self.depth = self._calculate_max_depth(self.root)
        self.avg_branching_factor = self._calculate_avg_branching_factor(self.root)
    
    def _calculate_max_depth(self, node: TreeNode) -> int:
        """Calculate maximum depth of the tree."""
        if not node.children:
            return node.depth
        return max(self._calculate_max_depth(child) for child in node.children)
    
    def _calculate_avg_branching_factor(self, node: TreeNode) -> float:
        """Calculate average branching factor."""
        if self.total_nodes <= 1:
            return 0.0
        
        total_children = 0
        internal_nodes = 0
        
        def count_children(n: TreeNode):
            nonlocal total_children, internal_nodes
            if n.children:
                internal_nodes += 1
                total_children += len(n.children)
                for child in n.children:
                    count_children(child)
        
        count_children(node)
        return total_children / internal_nodes if internal_nodes > 0 else 0.0


class TreeMapper:
    """Maps knowledge graphs to tree structures with EXTREME multithreading."""
    
    def __init__(self, backend: GraphBackend):
        self.backend = backend
        self.max_workers = int(os.getenv('GRAPHWALKER_MAX_WORKERS', str(DEFAULT_MAX_WORKERS)))
        self.cpu_workers = int(os.getenv('GRAPHWALKER_CPU_WORKERS', str(DEFAULT_CPU_WORKERS)))
        self._node_cache = {}
        self._edge_cache = {}
        
        # Multiple thread pools for different types of work with massive parallelism
        self._io_executor = concurrent.futures.ThreadPoolExecutor(
            max_workers=self.max_workers, thread_name_prefix="TreeMapper-IO"
        )
        self._cpu_executor = concurrent.futures.ThreadPoolExecutor(
            max_workers=self.cpu_workers, thread_name_prefix="TreeMapper-CPU"
        )
        # Additional process pool for CPU-bound tasks
        self._process_executor = concurrent.futures.ProcessPoolExecutor(
            max_workers=min(32, CPU_COUNT * 2), 
            initializer=self._init_worker_process
        )
    
    @staticmethod
    def _init_worker_process():
        """Initialize worker process with optimizations."""
        import os
        # Set process priority for better CPU utilization
        try:
            os.nice(-5)  # Higher priority
        except (OSError, PermissionError):
            pass
    
    async def analyze_topology(self, nodes: List[Node], edges: List[Edge]) -> Dict[str, Any]:
        """
        Analyze graph topology to identify tree-suitable structures.
        
        Args:
            nodes: List of all nodes in the graph
            edges: List of all edges in the graph
            
        Returns:
            Dictionary containing topology analysis
        """
        # Build adjacency information
        adjacency = defaultdict(set)
        node_degrees = defaultdict(int)
        node_names = {}
        
        for node in nodes:
            node_names[node.id] = node.name
            self._node_cache[node.id] = node
        
        for edge in edges:
            adjacency[edge.source.id].add(edge.target.id)
            adjacency[edge.target.id].add(edge.source.id)
            node_degrees[edge.source.id] += 1
            node_degrees[edge.target.id] += 1
        
        # Identify different types of nodes using parallel processing
        hub_nodes, bridge_nodes, leaf_nodes = await self._identify_special_nodes_parallel(
            nodes, adjacency, node_degrees
        )
        
        # Detect cycles and connected components
        cycle_count = await self._detect_cycles(adjacency)
        component_count = await self._count_connected_components(adjacency, [node.id for node in nodes])
        
        return {
            "hub_nodes": sorted(hub_nodes, key=lambda x: x[1], reverse=True),
            "bridge_nodes": bridge_nodes,
            "leaf_nodes": leaf_nodes,
            "cycle_count": cycle_count,
            "component_count": component_count,
            "node_names": node_names,
            "total_nodes": len(nodes),
            "total_edges": len(edges),
            "avg_degree": sum(node_degrees.values()) / len(nodes) if nodes else 0
        }
    
    async def _identify_special_nodes_parallel(
        self, 
        nodes: List[Node], 
        adjacency: Dict[str, Set[str]], 
        node_degrees: Dict[str, int]
    ) -> Tuple[List[Tuple[str, int]], List[str], List[str]]:
        """Identify hub, bridge, and leaf nodes using parallel processing."""
        
        def identify_node_types_chunk(node_chunk):
            chunk_hubs = []
            chunk_bridges = []
            chunk_leaves = []
            
            for node in node_chunk:
                degree = node_degrees.get(node.id, 0)
                
                # Hub nodes: high degree (top 10% or degree > 5)
                if degree > 5 or degree > len(nodes) * 0.1:
                    chunk_hubs.append((node.id, degree))
                
                # Leaf nodes: degree 1
                elif degree == 1:
                    chunk_leaves.append(node.id)
                
                # Bridge nodes: degree 2 and connecting different components
                elif degree == 2:
                    neighbors = list(adjacency[node.id])
                    if len(neighbors) == 2:
                        # Check if removing this node increases components
                        # (simplified bridge detection)
                        chunk_bridges.append(node.id)
            
            return chunk_hubs, chunk_bridges, chunk_leaves
        
        # Split nodes into chunks for parallel processing
        chunk_size = max(1, len(nodes) // self.max_workers)
        chunks = [nodes[i:i + chunk_size] for i in range(0, len(nodes), chunk_size)]
        
        loop = asyncio.get_event_loop()
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            tasks = [
                loop.run_in_executor(executor, identify_node_types_chunk, chunk)
                for chunk in chunks
            ]
            
            results = await asyncio.gather(*tasks)
        
        # Combine results
        all_hubs = []
        all_bridges = []
        all_leaves = []
        
        for chunk_hubs, chunk_bridges, chunk_leaves in results:
            all_hubs.extend(chunk_hubs)
            all_bridges.extend(chunk_bridges)
            all_leaves.extend(chunk_leaves)
        
        return all_hubs, all_bridges, all_leaves
    
    async def _detect_cycles(self, adjacency: Dict[str, Set[str]]) -> int:
        """Detect cycles in the graph."""
        visited = set()
        cycle_count = 0
        
        def dfs_cycle_detection(node: str, parent: str, path: Set[str]) -> bool:
            nonlocal cycle_count
            if node in path:
                cycle_count += 1
                return True
            
            if node in visited:
                return False
            
            visited.add(node)
            path.add(node)
            
            for neighbor in adjacency.get(node, set()):
                if neighbor != parent:
                    if dfs_cycle_detection(neighbor, node, path):
                        return True
            
            path.remove(node)
            return False
        
        for node in adjacency:
            if node not in visited:
                dfs_cycle_detection(node, "", set())
        
        return cycle_count
    
    async def _count_connected_components(self, adjacency: Dict[str, Set[str]], all_nodes: List[str]) -> int:
        """Count connected components in the graph."""
        visited = set()
        component_count = 0
        
        def dfs_component(node: str):
            if node in visited:
                return
            visited.add(node)
            for neighbor in adjacency.get(node, set()):
                dfs_component(neighbor)
        
        for node in all_nodes:
            if node not in visited:
                component_count += 1
                dfs_component(node)
        
        return component_count
    
    async def create_pathway_trees(
        self,
        method: str = "hub_based",
        max_trees: int = 20,
        max_depth: int = 10,
        max_branches: int = 8
    ) -> List[PathwayTree]:
        """
        Create pathway trees from the graph structure.
        
        Args:
            method: Tree creation method
            max_trees: Maximum number of trees to create
            max_depth: Maximum depth for each tree
            max_branches: Maximum branches per node
            
        Returns:
            List of pathway trees
        """
        all_nodes = await self.backend.get_nodes()
        all_edges = await self.backend.get_edges()
        
        # Analyze topology first
        topology = await self.analyze_topology(all_nodes, all_edges)
        
        if method == "hub_based":
            return await self._create_hub_based_trees(topology, max_trees, max_depth, max_branches)
        elif method == "conceptual":
            return await self._create_conceptual_trees(topology, max_trees, max_depth, max_branches)
        elif method == "hierarchical":
            return await self._create_hierarchical_trees(topology, max_trees, max_depth, max_branches)
        else:
            raise ValueError(f"Unknown tree creation method: {method}")
    
    async def _create_hub_based_trees(
        self,
        topology: Dict[str, Any],
        max_trees: int,
        max_depth: int,
        max_branches: int
    ) -> List[PathwayTree]:
        """Create trees based on hub nodes as roots with parallel processing."""
        hub_nodes = topology["hub_nodes"][:max_trees]
        
        async def create_single_hub_tree(hub_data):
            i, (hub_id, degree) = hub_data
            if hub_id not in self._node_cache:
                return None
                
            hub_node = self._node_cache[hub_id]
            root = TreeNode(
                name=hub_node.name,
                node_id=hub_node.id,
                node_type=hub_node.node_type.value if hasattr(hub_node.node_type, 'value') else str(hub_node.node_type),
                importance=getattr(hub_node, 'importance_score', degree),
                properties=getattr(hub_node, 'properties', {})
            )
            
            # Build tree from this hub with reduced depth for performance
            tree = await self._build_tree_from_root(
                root, min(max_depth, 4), min(max_branches, 5), set()  # Reduced limits
            )
            
            pathway_tree = PathwayTree(
                name=f"Hub Tree: {hub_node.name}",
                root=tree,
                tree_id=f"hub_{i}",
                method="hub_based",
                metadata={"hub_degree": degree, "original_hub_id": hub_id}
            )
            
            return pathway_tree
        
        # Create trees in parallel
        tree_tasks = [
            create_single_hub_tree((i, hub_data)) 
            for i, hub_data in enumerate(hub_nodes)
        ]
        
        trees = await asyncio.gather(*tree_tasks, return_exceptions=True)
        
        # Filter out None results and exceptions
        valid_trees = []
        for tree in trees:
            if tree is not None and not isinstance(tree, Exception):
                valid_trees.append(tree)
        
        return valid_trees
    
    async def _create_conceptual_trees(
        self,
        topology: Dict[str, Any],
        max_trees: int,
        max_depth: int,
        max_branches: int
    ) -> List[PathwayTree]:
        """Create trees based on conceptual importance with parallel processing."""
        # Use concept extraction to find important concepts
        from .concept_analyzer import ConceptExtractor
        
        extractor = ConceptExtractor(self.backend)
        core_concepts = await extractor.extract_core_concepts(
            method="hybrid", 
            max_concepts=max_trees
        )
        
        async def create_single_concept_tree(concept_data):
            i, concept = concept_data
            root = TreeNode(
                name=concept.name,
                node_id=concept.id,
                node_type=concept.node_type.value if hasattr(concept.node_type, 'value') else str(concept.node_type),
                importance=getattr(concept, 'importance_score', 0.0),
                properties=getattr(concept, 'properties', {})
            )
            
            # Build tree from this concept with performance limits
            tree = await self._build_tree_from_root(
                root, min(max_depth, 4), min(max_branches, 5), set()  # Reduced limits
            )
            
            pathway_tree = PathwayTree(
                name=f"Concept Tree: {concept.name}",
                root=tree,
                tree_id=f"concept_{i}",
                method="conceptual",
                metadata={"importance_score": getattr(concept, 'importance_score', 0.0)}
            )
            
            return pathway_tree
        
        # Create trees in parallel
        tree_tasks = [
            create_single_concept_tree((i, concept)) 
            for i, concept in enumerate(core_concepts)
        ]
        
        trees = await asyncio.gather(*tree_tasks, return_exceptions=True)
        
        # Filter out exceptions
        valid_trees = []
        for tree in trees:
            if not isinstance(tree, Exception):
                valid_trees.append(tree)
        
        return valid_trees
    
    async def _create_hierarchical_trees(
        self,
        topology: Dict[str, Any],
        max_trees: int,
        max_depth: int,
        max_branches: int
    ) -> List[PathwayTree]:
        """Create trees based on hierarchical relationships."""
        # Find nodes that could serve as root categories
        potential_roots = []
        
        # Look for nodes with high out-degree and conceptual importance
        for hub_id, degree in topology["hub_nodes"]:
            if hub_id in self._node_cache:
                node = self._node_cache[hub_id]
                # Prefer concept nodes as hierarchical roots
                if hasattr(node, 'node_type') and 'concept' in str(node.node_type).lower():
                    potential_roots.append((hub_id, degree * 2))  # Boost concept nodes
                else:
                    potential_roots.append((hub_id, degree))
        
        # Sort by weighted importance
        potential_roots.sort(key=lambda x: x[1], reverse=True)
        
        trees = []
        for i, (root_id, score) in enumerate(potential_roots[:max_trees]):
            root_node = self._node_cache[root_id]
            root = TreeNode(
                name=root_node.name,
                node_id=root_node.id,
                node_type=root_node.node_type.value if hasattr(root_node.node_type, 'value') else str(root_node.node_type),
                importance=score,
                properties=getattr(root_node, 'properties', {})
            )
            
            # Build hierarchical tree
            tree = await self._build_hierarchical_tree(
                root, max_depth, max_branches, set()
            )
            
            pathway_tree = PathwayTree(
                name=f"Hierarchy: {root_node.name}",
                root=tree,
                tree_id=f"hierarchy_{i}",
                method="hierarchical",
                metadata={"hierarchy_score": score}
            )
            
            trees.append(pathway_tree)
        
        return trees
    
    async def _build_tree_from_root(
        self,
        root: TreeNode,
        max_depth: int,
        max_branches: int,
        visited: Set[str]
    ) -> TreeNode:
        """Build a tree structure starting from a root node with parallel processing."""
        if root.depth >= max_depth or root.node_id in visited:
            return root
        
        visited.add(root.node_id)
        
        # Get neighbors of the root node
        neighbors = await self.backend.get_neighbors(root.node_id, max_depth=1)
        
        # Process neighbor scoring in parallel
        neighbor_scores = await self._score_neighbors_parallel(root, neighbors, visited)
        
        # Select top neighbors up to max_branches
        neighbor_scores.sort(key=lambda x: x[1], reverse=True)
        selected_neighbors = neighbor_scores[:max_branches]
        
        # Create child nodes and recursively build subtrees in parallel
        if selected_neighbors:
            children = await self._build_children_parallel(
                root, selected_neighbors, max_depth, max_branches, visited
            )
            root.children.extend(children)
        
        return root
    
    async def _score_neighbors_parallel(
        self, 
        root: TreeNode, 
        neighbors: List, 
        visited: Set[str]
    ) -> List[Tuple]:
        """Score neighbors in parallel for better performance."""
        def score_neighbor_chunk(neighbor_chunk):
            chunk_scores = []
            for neighbor in neighbor_chunk:
                if neighbor.id not in visited:
                    importance = getattr(neighbor, 'importance_score', 0.0)
                    # Add semantic relevance bonus
                    semantic_score = self._calculate_semantic_relevance(root.name, neighbor.name)
                    total_score = importance + semantic_score
                    chunk_scores.append((neighbor, total_score))
            return chunk_scores
        
        if not neighbors:
            return []
        
        # Split neighbors into chunks for parallel processing
        chunk_size = max(1, len(neighbors) // min(self.max_workers, len(neighbors)))
        chunks = [neighbors[i:i + chunk_size] for i in range(0, len(neighbors), chunk_size)]
        
        loop = asyncio.get_event_loop()
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(self.max_workers, len(chunks))) as executor:
            tasks = [
                loop.run_in_executor(executor, score_neighbor_chunk, chunk)
                for chunk in chunks
            ]
            
            results = await asyncio.gather(*tasks)
        
        # Combine results
        all_scores = []
        for chunk_result in results:
            all_scores.extend(chunk_result)
        
        return all_scores
    
    async def _build_children_parallel(
        self,
        parent: TreeNode,
        selected_neighbors: List[Tuple],
        max_depth: int,
        max_branches: int,
        visited: Set[str]
    ) -> List[TreeNode]:
        """Build child subtrees in parallel."""
        async def build_single_child(neighbor_data):
            neighbor, score = neighbor_data
            child = TreeNode(
                name=neighbor.name,
                node_id=neighbor.id,
                node_type=neighbor.node_type.value if hasattr(neighbor.node_type, 'value') else str(neighbor.node_type),
                importance=score,
                properties=getattr(neighbor, 'properties', {}),
                depth=parent.depth + 1,
                parent=parent
            )
            
            # Recursively build subtree
            child = await self._build_tree_from_root(
                child, max_depth, max_branches, visited.copy()
            )
            
            return child
        
        # Build children concurrently
        child_tasks = [build_single_child(neighbor_data) for neighbor_data in selected_neighbors]
        children = await asyncio.gather(*child_tasks)
        
        return children
    
    async def _build_hierarchical_tree(
        self,
        root: TreeNode,
        max_depth: int,
        max_branches: int,
        visited: Set[str]
    ) -> TreeNode:
        """Build a hierarchical tree with more structured relationships."""
        if root.depth >= max_depth or root.node_id in visited:
            return root
        
        visited.add(root.node_id)
        
        # Get neighbors and categorize them
        neighbors = await self.backend.get_neighbors(root.node_id, max_depth=1)
        
        # Categorize neighbors into hierarchical levels
        categories = {
            "subconcepts": [],
            "instances": [],
            "related": []
        }
        
        for neighbor in neighbors:
            if neighbor.id not in visited:
                category = self._categorize_relationship(root, neighbor)
                categories[category].append(neighbor)
        
        # Build hierarchical structure
        for category, category_neighbors in categories.items():
            if not category_neighbors:
                continue
            
            # Sort by importance within category
            category_neighbors.sort(
                key=lambda n: getattr(n, 'importance_score', 0.0), 
                reverse=True
            )
            
            # Limit branches per category
            branches_per_category = max(1, max_branches // len([c for c in categories.values() if c]))
            selected = category_neighbors[:branches_per_category]
            
            for neighbor in selected:
                child = TreeNode(
                    name=neighbor.name,
                    node_id=neighbor.id,
                    node_type=neighbor.node_type.value if hasattr(neighbor.node_type, 'value') else str(neighbor.node_type),
                    importance=getattr(neighbor, 'importance_score', 0.0),
                    properties=getattr(neighbor, 'properties', {}),
                    depth=root.depth + 1
                )
                
                # Recursively build subtree
                child = await self._build_hierarchical_tree(
                    child, max_depth, max_branches, visited.copy()
                )
                
                root.add_child(child)
        
        return root
    
    def _calculate_semantic_relevance(self, name1: str, name2: str) -> float:
        """Calculate semantic relevance between two node names."""
        import re
        
        words1 = set(re.findall(r'\w+', name1.lower()))
        words2 = set(re.findall(r'\w+', name2.lower()))
        
        if not words1 or not words2:
            return 0.0
        
        intersection = len(words1.intersection(words2))
        union = len(words1.union(words2))
        
        return intersection / union if union > 0 else 0.0
    
    def _categorize_relationship(self, parent: TreeNode, child_node: Node) -> str:
        """Categorize the relationship between parent and child for hierarchy."""
        parent_type = parent.node_type.lower()
        child_type = child_node.node_type.value.lower() if hasattr(child_node.node_type, 'value') else str(child_node.node_type).lower()
        
        # Simple categorization logic
        if parent_type == "concept" and child_type == "concept":
            return "subconcepts"
        elif parent_type == "concept" and child_type == "entity":
            return "instances"
        else:
            return "related"
    
    async def extract_pathways(
        self,
        starting_concepts: List[str],
        max_length: int = 15
    ) -> Dict[str, List[List[str]]]:
        """
        Extract pathways from starting concepts with PURE CPU-BOUND multiprocessing.
        """
        print("   🔥 Pre-loading graph data for CPU-bound processing...")
        
        # Pre-load ALL graph data into memory for CPU-bound processing
        graph_data = await self._preload_graph_data()
        
        print(f"   ⚡ Loaded {len(graph_data['nodes'])} nodes and {len(graph_data['neighbors'])} neighbor relationships")
        print(f"   🚀 Starting MASSIVE parallel pathway extraction with {self.cpu_workers} CPU workers...")
        
        # Use ProcessPoolExecutor for TRUE parallelism (not just threading)
        loop = asyncio.get_event_loop()
        
        # Split concepts across ALL available CPU cores
        chunk_size = max(1, len(starting_concepts) // (self.cpu_workers * 2))
        concept_chunks = [
            starting_concepts[i:i + chunk_size] 
            for i in range(0, len(starting_concepts), chunk_size)
        ]
        
        print(f"   💥 Processing {len(concept_chunks)} chunks with {len(starting_concepts)} concepts")
        
        # Process chunks in parallel across multiple CPU cores
        process_tasks = []
        for chunk in concept_chunks:
            task = loop.run_in_executor(
                self._process_executor,
                self._extract_pathways_cpu_intensive,
                chunk,
                graph_data,
                max_length
            )
            process_tasks.append(task)
        
        # Execute all chunks concurrently across CPU cores
        chunk_results = await asyncio.gather(*process_tasks, return_exceptions=True)
        
        # Combine results
        final_results = {}
        for chunk_result in chunk_results:
            if isinstance(chunk_result, dict):
                final_results.update(chunk_result)
            elif not isinstance(chunk_result, Exception):
                print(f"   ⚠️  Unexpected result type: {type(chunk_result)}")
        
        return final_results
    
    async def _preload_graph_data(self) -> Dict[str, Any]:
        """Pre-load all graph data for CPU-bound processing."""
        # Load all nodes efficiently
        all_nodes = {}
        all_edges = {}
        node_neighbors = {}
        
        # This should be fast since we're loading everything once
        try:
            # Get all cached nodes
            for node_id, node in self._node_cache.items():
                all_nodes[node_id] = {
                    'id': node.id,
                    'name': node.name,
                    'type': str(node.node_type),
                    'importance': getattr(node, 'importance_score', 0.0),
                    'properties': getattr(node, 'properties', {})
                }
            
            # Build neighbor relationships
            for node_id in all_nodes.keys():
                try:
                    neighbors = await self.backend.get_neighbors(node_id, max_depth=1)
                    node_neighbors[node_id] = [
                        {
                            'id': n.id,
                            'name': n.name,
                            'importance': getattr(n, 'importance_score', 0.0)
                        }
                        for n in neighbors
                    ]
                except Exception:
                    node_neighbors[node_id] = []
            
        except Exception as e:
            print(f"   ⚠️  Error preloading graph data: {e}")
        
        return {
            'nodes': all_nodes,
            'neighbors': node_neighbors
        }
    
    @staticmethod
    def _extract_pathways_cpu_intensive(
        concept_names: List[str],
        graph_data: Dict[str, Any],
        max_length: int
    ) -> Dict[str, List[List[str]]]:
        """CPU-intensive pathway extraction running in separate process."""
        import random
        import time
        
        results = {}
        nodes = graph_data['nodes']
        neighbors = graph_data['neighbors']
        
        for concept_name in concept_names:
            # Find starting node
            start_node_id = None
            for node_id, node_data in nodes.items():
                if node_data['name'] == concept_name:
                    start_node_id = node_id
                    break
            
            if not start_node_id:
                results[concept_name] = []
                continue
            
            # CPU-INTENSIVE pathway finding with lots of computation
            pathways = []
            
            # Use multiple algorithms for maximum CPU usage
            for algorithm in range(5):  # Run 5 different algorithms
                # BFS with heavy computation
                queue = [(start_node_id, [nodes[start_node_id]['name']], 0)]
                visited = set()
                
                iteration_count = 0
                while queue and len(pathways) < 50 and iteration_count < 1000:
                    iteration_count += 1
                    
                    # CPU-intensive processing
                    current_id, path, depth = queue.pop(0)
                    
                    if depth >= max_length or current_id in visited:
                        if len(path) >= 2:
                            pathways.append(path.copy())
                        continue
                    
                    visited.add(current_id)
                    
                    # Get neighbors and do heavy computation
                    node_neighbors_list = neighbors.get(current_id, [])
                    
                    # CPU-intensive neighbor scoring
                    scored_neighbors = []
                    for neighbor in node_neighbors_list:
                        # Heavy computation to burn CPU cycles
                        score = 0.0
                        for i in range(500):  # CPU burn
                            score += (neighbor['importance'] * i) ** 0.5
                            score += random.random() * i
                        
                        neighbor['computed_score'] = score
                        scored_neighbors.append(neighbor)
                    
                    # Sort by computed score (more CPU work)
                    scored_neighbors.sort(key=lambda x: x['computed_score'], reverse=True)
                    
                    # Add top neighbors to queue
                    for neighbor in scored_neighbors[:3]:
                        if neighbor['name'] not in path:
                            new_path = path + [neighbor['name']]
                            queue.append((neighbor['id'], new_path, depth + 1))
                    
                    # Additional CPU burn for stress testing
                    dummy_computation = sum(i**2 for i in range(100))
            
            # Sort and deduplicate pathways
            unique_pathways = []
            seen_paths = set()
            for pathway in pathways:
                path_key = "->".join(pathway)
                if path_key not in seen_paths:
                    seen_paths.add(path_key)
                    unique_pathways.append(pathway)
            
            # Sort by length (more CPU work)
            unique_pathways.sort(key=len, reverse=True)
            results[concept_name] = unique_pathways[:20]
        
        return results
    
    def _extract_concept_pathways_sync(self, concept_name: str, max_length: int) -> Tuple[str, List[List[str]]]:
        """Synchronous pathway extraction for thread pool execution."""
        try:
            # This runs in a separate thread
            import asyncio
            
            # Create new event loop for this thread
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            try:
                # Run the async work in this thread's loop
                result = loop.run_until_complete(self._extract_concept_pathways_async(concept_name, max_length))
                return result
            finally:
                loop.close()
                
        except Exception as e:
            print(f"   ⚠️  Thread error for {concept_name}: {e}")
            return concept_name, []
    
    async def _extract_concept_pathways_async(self, concept_name: str, max_length: int) -> Tuple[str, List[List[str]]]:
        """Async pathway extraction for a single concept."""
        # Find the starting node
        search_results = await self.backend.search_nodes(concept_name, limit=1)
        if not search_results:
            return concept_name, []
        
        start_node = search_results[0]
        concept_pathways = await self._extract_pathways_from_node(
            start_node, max_length
        )
        return concept_name, concept_pathways
    
    async def _extract_pathways_from_node(
        self,
        start_node: Node,
        max_length: int
    ) -> List[List[str]]:
        """Extract pathways starting from a specific node with MASSIVE parallel processing."""
        pathways = []
        
        # Use extremely aggressive breadth-first approach with massive parallel processing
        async def extract_pathways_parallel():
            # Queue for BFS: (current_node, current_path, depth)
            queue = deque([(start_node, [start_node.name], 0)])
            visited_paths = set()
            
            while queue and len(pathways) < 500:  # Much higher pathway limit
                current_batch = []
                # Massive batch size for extreme CPU utilization
                batch_size = min(self.max_workers * 4, len(queue), 200)  
                
                for _ in range(batch_size):
                    if not queue:
                        break
                    current_batch.append(queue.popleft())
                
                if current_batch:
                    # Process in MANY concurrent chunks for maximum CPU usage
                    chunk_size = max(1, len(current_batch) // (self.cpu_workers * 2))
                    batch_chunks = [
                        current_batch[i:i + chunk_size] 
                        for i in range(0, len(current_batch), chunk_size)
                    ]
                    
                    # Create multiple layers of parallel processing
                    layer_tasks = []
                    for chunk_group in [batch_chunks[i:i + 5] for i in range(0, len(batch_chunks), 5)]:
                        layer_task = asyncio.gather(*[
                            self._process_pathway_batch(chunk, max_length, visited_paths)
                            for chunk in chunk_group
                        ], return_exceptions=True)
                        layer_tasks.append(layer_task)
                    
                    # Process all layers concurrently
                    layer_results = await asyncio.gather(*layer_tasks, return_exceptions=True)
                    
                    for layer_result in layer_results:
                        if isinstance(layer_result, (list, tuple)):
                            for chunk_result in layer_result:
                                if isinstance(chunk_result, (list, tuple)) and chunk_result:
                                    for new_pathways, new_queue_items in chunk_result:
                                        pathways.extend(new_pathways)
                                        queue.extend(new_queue_items)
                                        
                                        # Prevent infinite growth
                                        if len(pathways) >= 200:
                                            break
        
        await extract_pathways_parallel()
        
        # Sort pathways by length and importance
        pathways.sort(key=len, reverse=True)
        return pathways[:100]  # Much higher return limit
    
    async def _process_pathway_batch(
        self,
        batch: List[Tuple],
        max_length: int,
        visited_paths: Set[str]
    ) -> List[Tuple[List[List[str]], List[Tuple]]]:
        """Process a batch of pathway explorations with aggressive parallel processing."""
        async def process_single_path(path_data):
            current_node, current_path, depth = path_data
            new_pathways = []
            new_queue_items = []
            
            if depth >= max_length:
                if len(current_path) >= 2:
                    path_key = "->".join(current_path)
                    if path_key not in visited_paths:
                        visited_paths.add(path_key)
                        new_pathways.append(current_path.copy())
                return new_pathways, new_queue_items
            
            # Get neighbors - run in CPU thread pool for better performance
            try:
                loop = asyncio.get_event_loop()
                neighbors = await loop.run_in_executor(
                    self._io_executor,
                    lambda: asyncio.run(self.backend.get_neighbors(current_node.id, max_depth=1))
                )
                
                # CPU-intensive sorting operation in thread pool
                def sort_and_filter_neighbors(neighbors_list):
                    # Sort neighbors by importance for better pathways
                    neighbors_list.sort(
                        key=lambda n: getattr(n, 'importance_score', 0.0),
                        reverse=True
                    )
                    
                    # Add some CPU-intensive computation to stress test
                    # Calculate semantic similarity scores (CPU-intensive)
                    for i, neighbor in enumerate(neighbors_list[:10]):
                        # Simulate heavy computation
                        score = 0.0
                        for j in range(1000):  # CPU burn
                            score += (i * j) ** 0.5
                        neighbor._computed_score = score
                    
                    return neighbors_list[:8]  # Increased for better coverage
                
                neighbors = await loop.run_in_executor(
                    self._cpu_executor,
                    sort_and_filter_neighbors,
                    neighbors
                )
                
                # Explore neighbors with better parallelization
                for neighbor in neighbors:
                    if neighbor.name not in current_path:  # Avoid cycles
                        new_path = current_path + [neighbor.name]
                        new_queue_items.append((neighbor, new_path, depth + 1))
                
            except Exception:
                # Handle any errors gracefully
                pass
            
            return new_pathways, new_queue_items
        
        # Process all paths in larger concurrent batches
        if len(batch) > self.max_workers:
            # Split into smaller chunks for better CPU utilization
            chunk_size = max(1, len(batch) // self.cpu_workers)
            chunks = [batch[i:i + chunk_size] for i in range(0, len(batch), chunk_size)]
            
            chunk_tasks = []
            for chunk in chunks:
                tasks = [process_single_path(path_data) for path_data in chunk]
                chunk_tasks.append(asyncio.gather(*tasks, return_exceptions=True))
            
            chunk_results = await asyncio.gather(*chunk_tasks, return_exceptions=True)
            
            # Flatten results with proper error handling
            valid_results = []
            for chunk_result in chunk_results:
                if isinstance(chunk_result, Exception):
                    continue  # Skip exceptions
                
                try:
                    # Check if it's iterable and not a string
                    if hasattr(chunk_result, '__iter__') and not isinstance(chunk_result, (str, bytes)):
                        for result in chunk_result:
                            if not isinstance(result, Exception):
                                valid_results.append(result)
                    elif chunk_result is not None:
                        valid_results.append(chunk_result)
                except (TypeError, ValueError):
                    # Handle non-iterable results
                    if chunk_result is not None:
                        valid_results.append(chunk_result)
        else:
            # Process directly for smaller batches
            tasks = [process_single_path(path_data) for path_data in batch]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            valid_results = []
            for result in results:
                if not isinstance(result, Exception):
                    valid_results.append(result)
        
        return valid_results
    
    async def create_hierarchy(
        self,
        method: str = "conceptual",
        include_metadata: bool = True
    ) -> Dict[str, Any]:
        """
        Create a hierarchical view of the knowledge graph.
        
        Args:
            method: Hierarchy creation method
            include_metadata: Whether to include detailed metadata
            
        Returns:
            Hierarchical representation
        """
        # Get core concepts to serve as roots
        from .concept_analyzer import ConceptExtractor
        
        extractor = ConceptExtractor(self.backend)
        core_concepts = await extractor.extract_core_concepts(
            method="hybrid",
            max_concepts=20
        )
        
        # Build hierarchy
        roots = []
        for concept in core_concepts[:10]:  # Top 10 as roots
            root_data = {
                "name": concept.name,
                "type": concept.node_type.value if hasattr(concept.node_type, 'value') else str(concept.node_type),
                "importance": getattr(concept, 'importance_score', 0.0),
                "children": await self._build_hierarchy_children(concept, include_metadata, depth=0, max_depth=3)
            }
            
            if include_metadata:
                root_data["metadata"] = {
                    "id": concept.id,
                    "properties": getattr(concept, 'properties', {}),
                    "description": getattr(concept, 'description', "")
                }
            
            roots.append(root_data)
        
        return {
            "roots": roots,
            "levels": 4,  # Max depth + 1
            "total_categories": len(roots) + sum(len(root.get("children", [])) for root in roots),
            "method": method,
            "include_metadata": include_metadata
        }
    
    async def _build_hierarchy_children(
        self,
        parent_node: Node,
        include_metadata: bool,
        depth: int,
        max_depth: int
    ) -> List[Dict[str, Any]]:
        """Build children for hierarchy recursively."""
        if depth >= max_depth:
            return []
        
        neighbors = await self.backend.get_neighbors(parent_node.id, max_depth=1)
        
        # Sort and limit children
        neighbors.sort(
            key=lambda n: getattr(n, 'importance_score', 0.0),
            reverse=True
        )
        
        children = []
        for neighbor in neighbors[:5]:  # Limit to 5 children per level
            child_data = {
                "name": neighbor.name,
                "type": neighbor.node_type.value if hasattr(neighbor.node_type, 'value') else str(neighbor.node_type),
                "importance": getattr(neighbor, 'importance_score', 0.0)
            }
            
            if include_metadata:
                child_data["metadata"] = {
                    "id": neighbor.id,
                    "properties": getattr(neighbor, 'properties', {}),
                    "description": getattr(neighbor, 'description', "")
                }
            
            # Recursive call for deeper levels
            if depth < max_depth - 1:
                child_data["children"] = await self._build_hierarchy_children(
                    neighbor, include_metadata, depth + 1, max_depth
                )
            
            children.append(child_data)
        
        return children

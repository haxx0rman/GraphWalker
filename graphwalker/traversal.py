"""
Traversal strategies for exploring knowledge graphs with parallel processing support.
"""

from typing import List, Set, Tuple, Optional, Union
from abc import ABC, abstractmethod
from collections import deque
import heapq
import re
import asyncio
import concurrent.futures
import os

from .core import Node, Edge, TraversalResult, GraphBackend


class TraversalStrategy(ABC):
    """Abstract base class for graph traversal strategies."""
    
    @abstractmethod
    async def traverse(
        self,
        backend: GraphBackend,
        starting_nodes: List[Node],
        max_depth: int = 500,
        max_nodes: int = 20000
    ) -> TraversalResult:
        """
        Traverse the graph starting from given nodes.
        
        Args:
            backend: Graph backend to use for data access
            starting_nodes: Nodes to start traversal from
            max_depth: Maximum depth to traverse
            max_nodes: Maximum number of nodes to visit
            
        Returns:
            TraversalResult containing traversal information
        """
        pass


class DepthFirstStrategy(TraversalStrategy):
    """Depth-first traversal strategy."""
    
    async def traverse(
        self,
        backend: GraphBackend,
        starting_nodes: List[Node],
        max_depth: int = 500,
        max_nodes: int = 20000
    ) -> TraversalResult:
        """Perform depth-first traversal."""
        visited_nodes = []
        edges_traversed = []
        traversal_path = []
        visited_ids = set()
        
        async def dfs_recursive(node: Node, depth: int):
            if len(visited_nodes) >= max_nodes or depth > max_depth:
                return
            
            if node.id in visited_ids:
                return
            
            visited_ids.add(node.id)
            visited_nodes.append(node)
            traversal_path.append(f"depth_{depth}:{node.name}")
            
            if depth < max_depth:
                neighbors = await backend.get_neighbors(node.id, max_depth=1)
                for neighbor in neighbors:
                    if neighbor.id not in visited_ids and len(visited_nodes) < max_nodes:
                        # Create edge (simplified - in real implementation you'd get actual edge data)
                        edge = Edge(
                            source=node,
                            target=neighbor,
                            relationship_type="connected_to"
                        )
                        edges_traversed.append(edge)
                        await dfs_recursive(neighbor, depth + 1)
        
        # Start DFS from each starting node
        for start_node in starting_nodes:
            if len(visited_nodes) < max_nodes:
                await dfs_recursive(start_node, 0)
        
        return TraversalResult(
            starting_nodes=starting_nodes,
            visited_nodes=visited_nodes,
            edges_traversed=edges_traversed,
            traversal_path=traversal_path,
            metadata={"strategy": "depth_first", "max_depth": max_depth}
        )


class BreadthFirstStrategy(TraversalStrategy):
    """Breadth-first traversal strategy."""
    
    async def traverse(
        self,
        backend: GraphBackend,
        starting_nodes: List[Node],
        max_depth: int = 500,
        max_nodes: int = 20000
    ) -> TraversalResult:
        """Perform breadth-first traversal."""
        visited_nodes = []
        edges_traversed = []
        traversal_path = []
        visited_ids = set()
        
        # Initialize queue with starting nodes
        queue = deque([(node, 0) for node in starting_nodes])
        
        # Add starting nodes to visited
        for node in starting_nodes:
            if node.id not in visited_ids:
                visited_ids.add(node.id)
                visited_nodes.append(node)
                traversal_path.append(f"depth_0:{node.name}")
        
        while queue and len(visited_nodes) < max_nodes:
            current_node, depth = queue.popleft()
            
            if depth < max_depth:
                neighbors = await backend.get_neighbors(current_node.id, max_depth=1)
                
                for neighbor in neighbors:
                    if neighbor.id not in visited_ids and len(visited_nodes) < max_nodes:
                        visited_ids.add(neighbor.id)
                        visited_nodes.append(neighbor)
                        traversal_path.append(f"depth_{depth+1}:{neighbor.name}")
                        
                        # Add to queue for next level
                        queue.append((neighbor, depth + 1))
                        
                        # Create edge
                        edge = Edge(
                            source=current_node,
                            target=neighbor,
                            relationship_type="connected_to"
                        )
                        edges_traversed.append(edge)
        
        return TraversalResult(
            starting_nodes=starting_nodes,
            visited_nodes=visited_nodes,
            edges_traversed=edges_traversed,
            traversal_path=traversal_path,
            metadata={"strategy": "breadth_first", "max_depth": max_depth}
        )


class CoreNodeStrategy(TraversalStrategy):
    """Strategy that focuses on high-importance nodes."""
    
    async def traverse(
        self,
        backend: GraphBackend,
        starting_nodes: List[Node],
        max_depth: int = 500,
        max_nodes: int = 20000
    ) -> TraversalResult:
        """Traverse focusing on core/important nodes."""
        from .metrics import NodeImportanceCalculator
        
        visited_nodes = []
        edges_traversed = []
        traversal_path = []
        visited_ids = set()
        
        # Priority queue: (negative_importance_score, node, depth)
        priority_queue = []
        
        # Add starting nodes to queue with unique counter to avoid comparison issues
        import itertools
        counter = itertools.count()
        
        for node in starting_nodes:
            heapq.heappush(priority_queue, (-node.importance_score, next(counter), node, 0))
        
        calculator = NodeImportanceCalculator(backend)
        
        while priority_queue and len(visited_nodes) < max_nodes:
            neg_importance, _, current_node, depth = heapq.heappop(priority_queue)
            
            if current_node.id in visited_ids or depth > max_depth:
                continue
            
            visited_ids.add(current_node.id)
            visited_nodes.append(current_node)
            traversal_path.append(f"importance_{-neg_importance:.2f}:{current_node.name}")
            
            if depth < max_depth:
                neighbors = await backend.get_neighbors(current_node.id, max_depth=1)
                
                # Calculate importance for neighbors
                neighbors_with_scores = await calculator.calculate_importance(neighbors)
                
                for neighbor in neighbors_with_scores:
                    if neighbor.id not in visited_ids:
                        heapq.heappush(priority_queue, (-neighbor.importance_score, next(counter), neighbor, depth + 1))
                        
                        # Create edge
                        edge = Edge(
                            source=current_node,
                            target=neighbor,
                            relationship_type="important_connection"
                        )
                        edges_traversed.append(edge)
        
        return TraversalResult(
            starting_nodes=starting_nodes,
            visited_nodes=visited_nodes,
            edges_traversed=edges_traversed,
            traversal_path=traversal_path,
            metadata={"strategy": "core_node", "max_depth": max_depth}
        )


class MindMapStrategy(TraversalStrategy):
    """
    Mind-map style traversal that explores outward from core concepts,
    following conceptual relationships and organizing by themes.
    """
    
    def __init__(self, branching_factor: int = 3, theme_depth: int = 2):
        """
        Initialize mind-map strategy.
        
        Args:
            branching_factor: Number of branches to explore from each node
            theme_depth: How deep to explore each thematic branch
        """
        self.branching_factor = branching_factor
        self.theme_depth = theme_depth
    
    async def traverse(
        self,
        backend: GraphBackend,
        starting_nodes: List[Node],
        max_depth: int = 500,
        max_nodes: int = 20000
    ) -> TraversalResult:
        """Perform mind-map style traversal."""
        visited_nodes = []
        edges_traversed = []
        traversal_path = []
        visited_ids = set()
        
        # Organize by themes/clusters
        themes = {}
        current_theme_id = 0
        
        for start_node in starting_nodes:
            if len(visited_nodes) >= max_nodes:
                break
            
            # Start a new theme from each starting node
            theme_name = f"theme_{current_theme_id}_{start_node.name}"
            current_theme_id += 1
            
            # Explore this theme
            theme_nodes = await self._explore_theme(
                backend, start_node, theme_name, max_depth, 
                max_nodes - len(visited_nodes), visited_ids
            )
            
            themes[theme_name] = theme_nodes
            
            # Add theme nodes to overall results
            for node_info in theme_nodes:
                node, depth, connections = node_info
                if node.id not in visited_ids:
                    visited_ids.add(node.id)
                    visited_nodes.append(node)
                    traversal_path.append(f"{theme_name}_depth_{depth}:{node.name}")
                    
                    # Add edges from connections
                    edges_traversed.extend(connections)
        
        return TraversalResult(
            starting_nodes=starting_nodes,
            visited_nodes=visited_nodes,
            edges_traversed=edges_traversed,
            traversal_path=traversal_path,
            metadata={
                "strategy": "mindmap", 
                "max_depth": max_depth,
                "themes": list(themes.keys()),
                "branching_factor": self.branching_factor
            }
        )
    
    async def _explore_theme(
        self,
        backend: GraphBackend,
        root_node: Node,
        theme_name: str,
        max_depth: int,
        max_nodes_for_theme: int,
        global_visited_ids: Set[str]
    ) -> List[Tuple[Node, int, List[Edge]]]:
        """
        Explore a single theme/branch of the mind map.
        
        Returns:
            List of (node, depth, edges) tuples for this theme
        """
        theme_nodes = []
        theme_visited = set()
        
        # Queue: (node, depth, parent_node)
        queue = deque([(root_node, 0, None)])
        
        while queue and len(theme_nodes) < max_nodes_for_theme:
            current_node, depth, parent_node = queue.popleft()
            
            if (current_node.id in theme_visited or 
                current_node.id in global_visited_ids or 
                depth > max_depth):
                continue
            
            theme_visited.add(current_node.id)
            
            # Get connections
            connections = []
            if parent_node:
                edge = Edge(
                    source=parent_node,
                    target=current_node,
                    relationship_type="thematic_connection"
                )
                connections.append(edge)
            
            theme_nodes.append((current_node, depth, connections))
            
            # Get neighbors for next level
            if depth < max_depth:
                neighbors = await backend.get_neighbors(current_node.id, max_depth=1)
                
                # Sort neighbors by relevance/importance and take top branching_factor
                sorted_neighbors = sorted(
                    neighbors, 
                    key=lambda n: n.importance_score, 
                    reverse=True
                )[:self.branching_factor]
                
                for neighbor in sorted_neighbors:
                    if (neighbor.id not in theme_visited and 
                        neighbor.id not in global_visited_ids):
                        queue.append((neighbor, depth + 1, current_node))
        
        return theme_nodes


class ConceptualMindMapStrategy(TraversalStrategy):
    """
    Advanced mind-map strategy that focuses on conceptual relationships
    and domain-specific patterns for truly domain-agnostic traversal.
    """
    
    def __init__(self, 
                 branching_factor: int = 4, 
                 concept_depth: int = 3,
                 diversity_weight: float = 0.3):
        """
        Initialize conceptual mind-map strategy with parallel processing support.
        
        Args:
            branching_factor: Number of concepts to explore from each node
            concept_depth: How deep to explore each conceptual branch
            diversity_weight: Weight for promoting conceptual diversity
        """
        self.branching_factor = branching_factor
        self.concept_depth = concept_depth
        self.diversity_weight = diversity_weight
        self.max_workers = int(os.getenv('GRAPHWALKER_MAX_WORKERS', '10'))
    
    async def traverse(
        self,
        backend: GraphBackend,
        starting_nodes: List[Node],
        max_depth: int = 500,
        max_nodes: int = 20000
    ) -> TraversalResult:
        """Perform conceptual mind-map traversal."""
        from .concept_analyzer import ConceptExtractor, ConceptClusterer
        
        visited_nodes = []
        edges_traversed = []
        traversal_path = []
        visited_ids = set()
        
        # If no starting nodes provided, find core concepts automatically
        if not starting_nodes:
            extractor = ConceptExtractor(backend)
            starting_nodes = await extractor.extract_core_concepts(
                method="hybrid", 
                max_concepts=min(5, max_nodes // 10)
            )
        
        # Analyze and cluster concepts for better traversal
        clusterer = ConceptClusterer(backend)
        concept_clusters = await clusterer.cluster_concepts(starting_nodes, max_clusters=3)
        
        # Organize exploration by conceptual themes
        themes = {}
        current_theme_id = 0
        
        # Process concept clusters first
        for cluster in concept_clusters:
            if len(visited_nodes) >= max_nodes:
                break
                
            theme_name = f"concept_cluster_{current_theme_id}_{cluster.name}"
            current_theme_id += 1
            
            # Explore this conceptual theme
            theme_nodes = await self._explore_conceptual_theme(
                backend, cluster.core_concepts, theme_name, max_depth,
                max_nodes - len(visited_nodes), visited_ids
            )
            
            themes[theme_name] = theme_nodes
            
            # Add theme nodes to overall results
            for node_info in theme_nodes:
                node, depth, connections, theme_score = node_info
                if node.id not in visited_ids:
                    visited_ids.add(node.id)
                    visited_nodes.append(node)
                    traversal_path.append(f"{theme_name}_d{depth}_s{theme_score:.2f}:{node.name}")
                    edges_traversed.extend(connections)
        
        # If we still have room, explore remaining starting nodes individually
        for start_node in starting_nodes:
            if len(visited_nodes) >= max_nodes:
                break
                
            if start_node.id not in visited_ids:
                theme_name = f"individual_{current_theme_id}_{start_node.name}"
                current_theme_id += 1
                
                theme_nodes = await self._explore_conceptual_theme(
                    backend, [start_node], theme_name, max_depth,
                    max_nodes - len(visited_nodes), visited_ids
                )
                
                themes[theme_name] = theme_nodes
                
                for node_info in theme_nodes:
                    node, depth, connections, theme_score = node_info
                    if node.id not in visited_ids:
                        visited_ids.add(node.id)
                        visited_nodes.append(node)
                        traversal_path.append(f"{theme_name}_d{depth}_s{theme_score:.2f}:{node.name}")
                        edges_traversed.extend(connections)
        
        return TraversalResult(
            starting_nodes=starting_nodes,
            visited_nodes=visited_nodes,
            edges_traversed=edges_traversed,
            traversal_path=traversal_path,
            metadata={
                "strategy": "conceptual_mindmap",
                "max_depth": max_depth,
                "themes": list(themes.keys()),
                "branching_factor": self.branching_factor,
                "concept_clusters": len(concept_clusters),
                "diversity_weight": self.diversity_weight
            }
        )
    
    async def _explore_conceptual_theme(
        self,
        backend: GraphBackend,
        root_nodes: List[Node],
        theme_name: str,
        max_depth: int,
        max_nodes_for_theme: int,
        global_visited_ids: Set[str]
    ) -> List[Tuple[Node, int, List[Edge], float]]:
        """
        Explore a conceptual theme with sophisticated relationship analysis using parallel processing.
        
        Returns:
            List of (node, depth, edges, theme_relevance_score) tuples
        """
        theme_nodes = []
        theme_visited = set()
        
        # Priority queue: (negative_priority, node, depth, parent_node)
        import heapq
        import itertools
        
        counter = itertools.count()
        priority_queue = []
        
        # Process root nodes in parallel
        if len(root_nodes) > 1:
            await self._process_root_nodes_parallel(root_nodes, priority_queue, counter)
        else:
            # Single root node processing
            for root_node in root_nodes:
                priority = self._calculate_node_priority(root_node, 0, theme_name)
                heapq.heappush(priority_queue, (-priority, next(counter), root_node, 0, None))
        
        # Add root nodes with high priority
        for root_node in root_nodes:
            priority = self._calculate_conceptual_priority(root_node, theme_name, 0)
            heapq.heappush(priority_queue, (-priority, next(counter), root_node, 0, None))
        
        while priority_queue and len(theme_nodes) < max_nodes_for_theme:
            neg_priority, _, current_node, depth, parent_node = heapq.heappop(priority_queue)
            
            if (current_node.id in theme_visited or 
                current_node.id in global_visited_ids or 
                depth > max_depth):
                continue
            
            theme_visited.add(current_node.id)
            
            # Calculate theme relevance score
            theme_score = -neg_priority
            
            # Get connections
            connections = []
            if parent_node:
                edge = Edge(
                    source=parent_node,
                    target=current_node,
                    relationship_type="conceptual_connection",
                    weight=theme_score
                )
                connections.append(edge)
            
            theme_nodes.append((current_node, depth, connections, theme_score))
            
            # Get neighbors for next level
            if depth < max_depth:
                neighbors = await backend.get_neighbors(current_node.id, max_depth=1)
                
                # Score and sort neighbors by conceptual relevance
                neighbor_scores = []
                for neighbor in neighbors:
                    if (neighbor.id not in theme_visited and 
                        neighbor.id not in global_visited_ids):
                        
                        priority = self._calculate_conceptual_priority(
                            neighbor, theme_name, depth + 1, current_node
                        )
                        neighbor_scores.append((priority, neighbor))
                
                # Take top neighbors based on branching factor
                neighbor_scores.sort(key=lambda x: x[0], reverse=True)
                top_neighbors = neighbor_scores[:self.branching_factor]
                
                for priority, neighbor in top_neighbors:
                    heapq.heappush(priority_queue, 
                                 (-priority, next(counter), neighbor, depth + 1, current_node))
        
        return theme_nodes
    
    def _calculate_conceptual_priority(
        self, 
        node: Node, 
        theme_name: str, 
        depth: int,
        parent_node: Optional[Node] = None
    ) -> float:
        """
        Calculate conceptual priority for a node in a theme.
        
        This is the key method that makes the traversal domain-agnostic
        by analyzing conceptual relationships rather than structural ones.
        """
        priority = 0.0
        
        # Base importance score
        priority += getattr(node, 'importance_score', 1.0)
        
        # Depth penalty (prefer concepts closer to root)
        priority *= (1.0 - 0.1 * depth)
        
        # Conceptual relevance to theme
        theme_relevance = self._calculate_theme_relevance(node, theme_name)
        priority += theme_relevance * 2.0
        
        # Semantic similarity to parent (if any)
        if parent_node:
            semantic_similarity = self._calculate_semantic_similarity(node, parent_node)
            priority += semantic_similarity * 1.5
        
        # Entity type bonus (prefer concept nodes)
        if hasattr(node, 'node_type'):
            if node.node_type.value == 'concept':
                priority += 1.0
            elif node.node_type.value == 'entity':
                priority += 0.5
        
        # Description quality bonus
        if node.description and len(node.description) > 30:
            priority += 0.5
        
        # Diversity bonus (encourage exploring different types of concepts)
        diversity_bonus = self._calculate_diversity_bonus(node, theme_name)
        priority += diversity_bonus * self.diversity_weight
        
        return max(0.0, priority)
    
    def _calculate_theme_relevance(self, node: Node, theme_name: str) -> float:
        """Calculate how relevant a node is to the current theme."""
        relevance = 0.0
        
        # Extract theme keywords
        theme_words = set(re.findall(r'\w+', theme_name.lower()))
        
        # Check name overlap
        node_words = set(re.findall(r'\w+', node.name.lower()))
        name_overlap = len(theme_words.intersection(node_words))
        if name_overlap > 0:
            relevance += name_overlap * 0.5
        
        # Check description overlap
        if node.description:
            desc_words = set(re.findall(r'\w+', node.description.lower()))
            desc_overlap = len(theme_words.intersection(desc_words))
            relevance += desc_overlap * 0.3
        
        # Check entity type relevance
        if hasattr(node, 'properties') and node.properties:
            entity_type = node.properties.get('entity_type', '').lower()
            if any(word in entity_type for word in theme_words):
                relevance += 0.5
        
        return relevance
    
    def _calculate_semantic_similarity(self, node1: Node, node2: Node) -> float:
        """Calculate semantic similarity between two nodes."""
        # Simple word overlap similarity
        words1 = set(re.findall(r'\w+', node1.name.lower()))
        words2 = set(re.findall(r'\w+', node2.name.lower()))
        
        if node1.description:
            words1.update(re.findall(r'\w+', node1.description.lower()[:100]))
        if node2.description:
            words2.update(re.findall(r'\w+', node2.description.lower()[:100]))
        
        if not words1 or not words2:
            return 0.0
        
        intersection = len(words1.intersection(words2))
        union = len(words1.union(words2))
        
        return intersection / union if union > 0 else 0.0
    
    def _calculate_diversity_bonus(self, node: Node, theme_name: str) -> float:
        """Calculate bonus for promoting conceptual diversity."""
        # This could be enhanced with more sophisticated diversity metrics
        # For now, give bonus to nodes with unique entity types or characteristics
        
        bonus = 0.0
        
        # Bonus for unique entity types
        if hasattr(node, 'properties') and node.properties:
            entity_type = node.properties.get('entity_type', '')
            if entity_type and entity_type not in theme_name:
                bonus += 0.3
        
        # Bonus for nodes with rich descriptions (likely important concepts)
        if node.description and len(node.description) > 100:
            bonus += 0.2
        
        return bonus
    
    async def _process_root_nodes_parallel(self, root_nodes: List[Node], priority_queue: list, counter):
        """Process multiple root nodes in parallel for initial priority calculation."""
        def calculate_root_priority(node):
            return self._calculate_node_priority(node, 0, "root_theme")
        
        loop = asyncio.get_event_loop()
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(root_nodes), self.max_workers)) as executor:
            # Calculate priorities in parallel
            priority_tasks = [
                loop.run_in_executor(executor, calculate_root_priority, node)
                for node in root_nodes
            ]
            
            priorities = await asyncio.gather(*priority_tasks)
            
            # Add to priority queue
            for node, priority in zip(root_nodes, priorities):
                heapq.heappush(priority_queue, (-priority, next(counter), node, 0, None))
    
    def _calculate_node_priority(self, node: Node, depth: int, theme_name: str) -> float:
        """Calculate basic node priority for initial processing."""
        priority = 0.0
        
        # Base importance score
        priority += getattr(node, 'importance_score', 1.0)
        
        # Depth penalty
        priority *= (1.0 - 0.1 * depth)
        
        # Entity type bonus
        if hasattr(node, 'node_type'):
            if node.node_type.value == 'concept':
                priority += 1.0
            elif node.node_type.value == 'entity':
                priority += 0.5
        
        return max(0.0, priority)


def get_strategy(strategy_name: str, **kwargs) -> TraversalStrategy:
    """
    Factory function to get a traversal strategy by name.
    
    Args:
        strategy_name: Name of the strategy
        **kwargs: Additional arguments for strategy initialization
        
    Returns:
        TraversalStrategy instance
    """
    strategies = {
        "depth_first": DepthFirstStrategy,
        "breadth_first": BreadthFirstStrategy,
        "core_node": CoreNodeStrategy,
        "mindmap": MindMapStrategy,
        "conceptual_mindmap": ConceptualMindMapStrategy
    }
    
    if strategy_name not in strategies:
        raise ValueError(f"Unknown strategy: {strategy_name}. Available: {list(strategies.keys())}")
    
    strategy_class = strategies[strategy_name]
    
    # Handle strategies with initialization parameters
    if strategy_name == "mindmap":
        return strategy_class(
            branching_factor=kwargs.get("branching_factor", 3),
            theme_depth=kwargs.get("theme_depth", 2)
        )
    elif strategy_name == "conceptual_mindmap":
        return strategy_class(
            branching_factor=kwargs.get("branching_factor", 4),
            concept_depth=kwargs.get("concept_depth", 3),
            diversity_weight=kwargs.get("diversity_weight", 0.3)
        )
    else:
        return strategy_class()
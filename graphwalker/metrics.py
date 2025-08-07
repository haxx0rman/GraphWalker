"""
Metrics and calculations for node importance and graph analysis.
"""

from typing import Dict, List, Optional, Set, Any
import asyncio
import math
from collections import defaultdict, deque

from .core import Node, Edge, GraphBackend


class CentralityMeasures:
    """Calculate various centrality measures for nodes."""
    
    @staticmethod
    def degree_centrality(node: Node, edges: List[Edge]) -> float:
        """Calculate degree centrality for a node."""
        degree = sum(1 for edge in edges if edge.source.id == node.id or edge.target.id == node.id)
        return float(degree)
    
    @staticmethod
    def betweenness_centrality(nodes: List[Node], edges: List[Edge]) -> Dict[str, float]:
        """Calculate betweenness centrality for all nodes."""
        # Build adjacency list
        adj = defaultdict(set)
        for edge in edges:
            adj[edge.source.id].add(edge.target.id)
            adj[edge.target.id].add(edge.source.id)
        
        node_ids = [node.id for node in nodes]
        centrality = {node_id: 0.0 for node_id in node_ids}
        
        # For each pair of nodes, find shortest paths
        for s in node_ids:
            # Single source shortest paths
            stack = []
            paths = defaultdict(list)
            sigma = defaultdict(int)
            distance = defaultdict(lambda: -1)
            delta = defaultdict(float)
            
            sigma[s] = 1
            distance[s] = 0
            queue = deque([s])
            
            # BFS
            while queue:
                v = queue.popleft()
                stack.append(v)
                
                for w in adj[v]:
                    if distance[w] < 0:
                        queue.append(w)
                        distance[w] = distance[v] + 1
                    
                    if distance[w] == distance[v] + 1:
                        sigma[w] += sigma[v]
                        paths[w].append(v)
            
            # Accumulation
            while stack:
                w = stack.pop()
                for v in paths[w]:
                    delta[v] += (sigma[v] / sigma[w]) * (1 + delta[w])
                if w != s:
                    centrality[w] += delta[w]
        
        # Normalize
        n = len(node_ids)
        if n > 2:
            scale = 2.0 / ((n - 1) * (n - 2))
            for node_id in centrality:
                centrality[node_id] *= scale
        
        return centrality
    
    @staticmethod
    def closeness_centrality(nodes: List[Node], edges: List[Edge]) -> Dict[str, float]:
        """Calculate closeness centrality for all nodes."""
        # Build adjacency list
        adj = defaultdict(set)
        for edge in edges:
            adj[edge.source.id].add(edge.target.id)
            adj[edge.target.id].add(edge.source.id)
        
        node_ids = [node.id for node in nodes]
        centrality = {}
        
        for node_id in node_ids:
            # BFS to find shortest distances
            distances = {node_id: 0}
            queue = deque([node_id])
            
            while queue:
                current = queue.popleft()
                for neighbor in adj[current]:
                    if neighbor not in distances:
                        distances[neighbor] = distances[current] + 1
                        queue.append(neighbor)
            
            # Calculate closeness centrality
            total_distance = sum(distances.values())
            if total_distance > 0:
                centrality[node_id] = (len(distances) - 1) / total_distance
            else:
                centrality[node_id] = 0.0
        
        return centrality


class NodeImportanceCalculator:
    """Calculate importance scores for nodes using various methods."""
    
    def __init__(self, backend: GraphBackend):
        self.backend = backend
    
    async def calculate_importance(
        self,
        nodes: List[Node],
        method: str = "combined"
    ) -> List[Node]:
        """
        Calculate importance scores for nodes.
        
        Args:
            nodes: List of nodes to score
            method: Scoring method ("degree", "centrality", "betweenness", "closeness", "combined")
            
        Returns:
            List of nodes with updated importance scores
        """
        if not nodes:
            return []
        
        # Get all edges for centrality calculations
        edges = await self.backend.get_edges()
        
        # Calculate various centrality measures
        centrality_scores = {}
        
        if method in ["degree", "combined"]:
            for node in nodes:
                degree = CentralityMeasures.degree_centrality(node, edges)
                centrality_scores.setdefault(node.id, {})["degree"] = degree
        
        if method in ["betweenness", "combined"]:
            betweenness = CentralityMeasures.betweenness_centrality(nodes, edges)
            for node_id, score in betweenness.items():
                centrality_scores.setdefault(node_id, {})["betweenness"] = score
        
        if method in ["closeness", "combined"]:
            closeness = CentralityMeasures.closeness_centrality(nodes, edges)
            for node_id, score in closeness.items():
                centrality_scores.setdefault(node_id, {})["closeness"] = score
        
        # Update node importance scores
        for node in nodes:
            node.centrality_scores = centrality_scores.get(node.id, {})
            
            if method == "degree":
                node.importance_score = node.centrality_scores.get("degree", 0.0)
            elif method == "betweenness":
                node.importance_score = node.centrality_scores.get("betweenness", 0.0)
            elif method == "closeness":
                node.importance_score = node.centrality_scores.get("closeness", 0.0)
            elif method == "combined":
                # Combine multiple measures
                degree = node.centrality_scores.get("degree", 0.0)
                betweenness = node.centrality_scores.get("betweenness", 0.0)
                closeness = node.centrality_scores.get("closeness", 0.0)
                
                # Weighted combination (adjust weights as needed)
                node.importance_score = (
                    0.4 * degree + 
                    0.3 * betweenness + 
                    0.3 * closeness
                )
            else:
                # Default to degree centrality
                node.importance_score = node.centrality_scores.get("degree", 0.0)
        
        return nodes


class GraphMetrics:
    """Calculate overall graph metrics and statistics."""
    
    def __init__(self, backend: GraphBackend):
        self.backend = backend
    
    async def calculate_graph_density(self) -> float:
        """Calculate the density of the graph."""
        nodes = await self.backend.get_nodes()
        edges = await self.backend.get_edges()
        
        n = len(nodes)
        if n < 2:
            return 0.0
        
        max_edges = n * (n - 1) / 2  # For undirected graph
        actual_edges = len(edges)
        
        return actual_edges / max_edges
    
    async def find_clusters(self, min_cluster_size: int = 3) -> List[List[Node]]:
        """
        Find clusters of nodes using simple connected components.
        
        Args:
            min_cluster_size: Minimum size for a cluster to be included
            
        Returns:
            List of clusters, where each cluster is a list of nodes
        """
        nodes = await self.backend.get_nodes()
        edges = await self.backend.get_edges()
        
        # Build adjacency list
        adj = defaultdict(set)
        for edge in edges:
            adj[edge.source.id].add(edge.target.id)
            adj[edge.target.id].add(edge.source.id)
        
        # Find connected components
        visited = set()
        clusters = []
        
        node_map = {node.id: node for node in nodes}
        
        for node in nodes:
            if node.id not in visited:
                # BFS to find connected component
                component = []
                queue = deque([node.id])
                visited.add(node.id)
                
                while queue:
                    current_id = queue.popleft()
                    component.append(node_map[current_id])
                    
                    for neighbor_id in adj[current_id]:
                        if neighbor_id not in visited:
                            visited.add(neighbor_id)
                            queue.append(neighbor_id)
                
                if len(component) >= min_cluster_size:
                    clusters.append(component)
        
        return clusters
    
    async def get_summary_statistics(self) -> Dict[str, Any]:
        """Get summary statistics about the graph."""
        nodes = await self.backend.get_nodes()
        edges = await self.backend.get_edges()
        
        # Basic counts
        stats = {
            "node_count": len(nodes),
            "edge_count": len(edges),
            "density": await self.calculate_graph_density()
        }
        
        # Node type distribution
        node_types = defaultdict(int)
        for node in nodes:
            node_types[node.node_type.value] += 1
        stats["node_type_distribution"] = dict(node_types)
        
        # Degree distribution
        degree_counts = defaultdict(int)
        for node in nodes:
            degree = sum(1 for edge in edges if edge.source.id == node.id or edge.target.id == node.id)
            degree_counts[degree] += 1
        
        degrees = list(degree_counts.keys())
        if degrees:
            stats["degree_statistics"] = {
                "min_degree": min(degrees),
                "max_degree": max(degrees),
                "avg_degree": sum(d * count for d, count in degree_counts.items()) / len(nodes)
            }
        else:
            stats["degree_statistics"] = {"min_degree": 0, "max_degree": 0, "avg_degree": 0}
        
        return stats
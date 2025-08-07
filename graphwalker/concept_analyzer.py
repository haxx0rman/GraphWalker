"""
Advanced concept analysis for domain-agnostic graph traversal.

This module provides sophisticated analysis capabilities to automatically
identify core concepts and cluster them in knowledge graphs.
"""

from typing import Dict, List, Tuple
from collections import defaultdict, Counter
import re
import asyncio
import concurrent.futures
import os
from dataclasses import dataclass, field

from .core import Node, Edge, GraphBackend


@dataclass
class ConceptCluster:
    """Represents a cluster of related concepts."""
    id: str
    name: str
    core_concepts: List[Node]
    related_concepts: List[Node]
    strength: float = 0.0
    keywords: List[str] = field(default_factory=list)
    
    @property
    def total_concepts(self) -> int:
        return len(self.core_concepts) + len(self.related_concepts)


class ConceptExtractor:
    """Extract and analyze core concepts from knowledge graphs."""
    
    def __init__(self, backend: GraphBackend):
        self.backend = backend
        self._concept_cache: Dict[str, List[Node]] = {}
        self.max_workers = int(os.getenv('GRAPHWALKER_MAX_WORKERS', '10'))
        
    async def extract_core_concepts(
        self,
        method: str = "hybrid",
        min_connections: int = 2,
        max_concepts: int = 10000
    ) -> List[Node]:
        """
        Extract core concepts from the knowledge graph using parallel processing.
        
        Args:
            method: Extraction method ("centrality", "frequency", "hybrid")
            min_connections: Minimum connections for a concept to be considered core
            max_concepts: Maximum number of core concepts to return
            
        Returns:
            List of core concept nodes
        """
        all_nodes = await self.backend.get_nodes()
        all_edges = await self.backend.get_edges()
        
        if not all_nodes:
            return []
        
        if method == "centrality":
            return await self._extract_by_centrality(all_nodes, all_edges, min_connections, max_concepts)
        elif method == "frequency":
            return await self._extract_by_frequency(all_nodes, all_edges, min_connections, max_concepts)
        elif method == "hybrid":
            return await self._extract_hybrid(all_nodes, all_edges, min_connections, max_concepts)
        else:
            raise ValueError(f"Unknown extraction method: {method}")
    
    async def _extract_by_centrality(
        self, 
        nodes: List[Node], 
        edges: List[Edge],
        min_connections: int,
        max_concepts: int
    ) -> List[Node]:
        """Extract concepts based on graph centrality measures."""
        from .metrics import NodeImportanceCalculator
        
        # Calculate centrality-based importance
        calculator = NodeImportanceCalculator(self.backend)
        scored_nodes = await calculator.calculate_importance(nodes, "combined")
        
        # Filter by minimum connections and sort by importance
        core_concepts = []
        for node in scored_nodes:
            connections = sum(1 for edge in edges 
                            if edge.source.id == node.id or edge.target.id == node.id)
            if connections >= min_connections:
                core_concepts.append(node)
        
        core_concepts.sort(key=lambda n: n.importance_score, reverse=True)
        return core_concepts[:max_concepts]
    
    async def _extract_by_frequency(
        self, 
        nodes: List[Node], 
        edges: List[Edge],
        min_connections: int,
        max_concepts: int
    ) -> List[Node]:
        """Extract concepts based on connection frequency."""
        # Count connections for each node
        connection_counts = defaultdict(int)
        for edge in edges:
            connection_counts[edge.source.id] += 1
            connection_counts[edge.target.id] += 1
        
        # Score nodes by connection frequency
        scored_nodes = []
        for node in nodes:
            connections = connection_counts.get(node.id, 0)
            if connections >= min_connections:
                node.importance_score = float(connections)
                scored_nodes.append(node)
        
        scored_nodes.sort(key=lambda n: n.importance_score, reverse=True)
        return scored_nodes[:max_concepts]
    
    async def _extract_hybrid(
        self, 
        nodes: List[Node], 
        edges: List[Edge],
        min_connections: int,
        max_concepts: int
    ) -> List[Node]:
        """Extract concepts using a hybrid approach combining centrality and frequency with parallel processing."""
        # Run both methods concurrently using thread pool
        loop = asyncio.get_event_loop()
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(2, self.max_workers)) as executor:
            # Submit both tasks to run in parallel
            centrality_future = loop.run_in_executor(
                executor, 
                self._run_centrality_sync, 
                nodes, edges, min_connections, max_concepts * 2
            )
            frequency_future = loop.run_in_executor(
                executor, 
                self._run_frequency_sync, 
                nodes, edges, min_connections, max_concepts * 2
            )
            
            # Wait for both to complete
            centrality_concepts, frequency_concepts = await asyncio.gather(
                centrality_future, frequency_future
            )
        
        # Create a combined scoring system
        node_scores = defaultdict(list)
        
        # Process centrality scores
        def process_centrality_scores(concepts):
            for i, node in enumerate(concepts):
                node_scores[node.id].append(('centrality', len(concepts) - i, node.importance_score))
        
        # Process frequency scores  
        def process_frequency_scores(concepts):
            for i, node in enumerate(concepts):
                node_scores[node.id].append(('frequency', len(concepts) - i, node.importance_score))
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(2, self.max_workers)) as executor:
            await asyncio.gather(
                loop.run_in_executor(executor, process_centrality_scores, centrality_concepts),
                loop.run_in_executor(executor, process_frequency_scores, frequency_concepts)
            )
        
        # Calculate combined scores with parallel processing
        final_scores = await self._calculate_combined_scores_parallel(node_scores, nodes)
        
        # Sort and return top concepts
        sorted_concepts = sorted(final_scores.items(), key=lambda x: x[1], reverse=True)
        result = []
        
        for node_id, score in sorted_concepts[:max_concepts]:
            node_map = {node.id: node for node in nodes}
            if node_id in node_map:
                node = node_map[node_id]
                node.importance_score = score
                result.append(node)
        
        return result
    
    def _run_centrality_sync(self, nodes: List[Node], edges: List[Edge], min_connections: int, max_concepts: int) -> List[Node]:
        """Synchronous wrapper for centrality extraction."""
        # This is a simplified synchronous version for thread pool execution
        connection_counts = defaultdict(int)
        for edge in edges:
            connection_counts[edge.source.id] += 1
            connection_counts[edge.target.id] += 1
        
        # Basic centrality approximation using connection counts
        scored_nodes = []
        for node in nodes:
            connections = connection_counts.get(node.id, 0)
            if connections >= min_connections:
                # Simple centrality score based on connections
                node.importance_score = float(connections) * 1.5  # Weight for centrality
                scored_nodes.append(node)
        
        scored_nodes.sort(key=lambda n: n.importance_score, reverse=True)
        return scored_nodes[:max_concepts]
    
    def _run_frequency_sync(self, nodes: List[Node], edges: List[Edge], min_connections: int, max_concepts: int) -> List[Node]:
        """Synchronous wrapper for frequency extraction."""
        connection_counts = defaultdict(int)
        for edge in edges:
            connection_counts[edge.source.id] += 1
            connection_counts[edge.target.id] += 1
        
        scored_nodes = []
        for node in nodes:
            connections = connection_counts.get(node.id, 0)
            if connections >= min_connections:
                node.importance_score = float(connections)
                scored_nodes.append(node)
        
        scored_nodes.sort(key=lambda n: n.importance_score, reverse=True)
        return scored_nodes[:max_concepts]
    
    async def _calculate_combined_scores_parallel(self, node_scores: Dict, nodes: List[Node]) -> Dict[str, float]:
        """Calculate combined scores using parallel processing."""
        def calculate_scores_chunk(score_items):
            final_scores = {}
            centrality_weight = 0.6
            frequency_weight = 0.4
            
            for node_id, scores in score_items:
                if len(scores) >= 1:
                    combined_score = 0.0
                    method_count = 0
                    
                    for method, rank, score in scores:
                        if method == 'centrality':
                            combined_score += centrality_weight * score
                            method_count += 1
                        elif method == 'frequency':
                            combined_score += frequency_weight * score
                            method_count += 1
                    
                    if method_count > 1:
                        combined_score *= 1.3
                    
                    final_scores[node_id] = combined_score
            
            return final_scores
        
        # Split work into chunks for parallel processing
        items = list(node_scores.items())
        chunk_size = max(1, len(items) // self.max_workers)
        chunks = [items[i:i + chunk_size] for i in range(0, len(items), chunk_size)]
        
        loop = asyncio.get_event_loop()
        final_scores = {}
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            tasks = [
                loop.run_in_executor(executor, calculate_scores_chunk, chunk)
                for chunk in chunks
            ]
            
            results = await asyncio.gather(*tasks)
            
            # Combine results from all chunks
            for chunk_result in results:
                final_scores.update(chunk_result)
        
        return final_scores


class ConceptClusterer:
    """Cluster related concepts together with parallel processing support."""
    
    def __init__(self, backend: GraphBackend):
        self.backend = backend
        self.max_workers = int(os.getenv('GRAPHWALKER_MAX_WORKERS', '10'))
    
    async def cluster_concepts(
        self,
        concepts: List[Node],
        similarity_threshold: float = 0.3,
        max_clusters: int = 5000
    ) -> List[ConceptCluster]:
        """
        Cluster concepts based on relationships and semantic similarity using parallel processing.
        
        Args:
            concepts: List of concept nodes to cluster
            similarity_threshold: Minimum similarity for clustering
            max_clusters: Maximum number of clusters to create
            
        Returns:
            List of concept clusters
        """
        if not concepts:
            return []
        
        # Get all edges for the concepts
        concept_ids = [concept.id for concept in concepts]
        edges = await self.backend.get_edges(concept_ids)
        
        # Build similarity matrix based on shared connections using parallel processing
        similarity_matrix = await self._build_similarity_matrix_parallel(concepts, edges)
        
        # Perform clustering with parallel processing
        clusters = await self._perform_clustering_parallel(
            concepts, similarity_matrix, similarity_threshold, max_clusters
        )
        
        return clusters
    
    async def _build_similarity_matrix_parallel(
        self, 
        concepts: List[Node], 
        edges: List[Edge]
    ) -> Dict[Tuple[str, str], float]:
        """Build a similarity matrix between concepts using parallel processing."""
        concept_neighbors = defaultdict(set)
        
        # Find neighbors for each concept
        for edge in edges:
            if edge.source.id in [c.id for c in concepts]:
                concept_neighbors[edge.source.id].add(edge.target.id)
            if edge.target.id in [c.id for c in concepts]:
                concept_neighbors[edge.target.id].add(edge.source.id)
        
        # Generate concept pairs for parallel processing
        concept_pairs = []
        for i, concept1 in enumerate(concepts):
            for j, concept2 in enumerate(concepts[i+1:], i+1):
                concept_pairs.append((concept1, concept2))
        
        # Process similarity calculations in parallel chunks
        def calculate_similarity_chunk(pairs_chunk):
            chunk_similarities = {}
            for concept1, concept2 in pairs_chunk:
                neighbors1 = concept_neighbors[concept1.id]
                neighbors2 = concept_neighbors[concept2.id]
                
                if not neighbors1 and not neighbors2:
                    similarity = 0.0
                else:
                    intersection = len(neighbors1.intersection(neighbors2))
                    union = len(neighbors1.union(neighbors2))
                    similarity = intersection / union if union > 0 else 0.0
                
                # Add name similarity boost
                name_similarity = self._calculate_name_similarity(concept1.name, concept2.name)
                similarity = 0.7 * similarity + 0.3 * name_similarity
                
                chunk_similarities[(concept1.id, concept2.id)] = similarity
            
            return chunk_similarities
        
        # Split pairs into chunks for parallel processing
        chunk_size = max(1, len(concept_pairs) // self.max_workers)
        chunks = [concept_pairs[i:i + chunk_size] for i in range(0, len(concept_pairs), chunk_size)]
        
        loop = asyncio.get_event_loop()
        similarity_matrix = {}
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            tasks = [
                loop.run_in_executor(executor, calculate_similarity_chunk, chunk)
                for chunk in chunks
            ]
            
            results = await asyncio.gather(*tasks)
            
            # Combine results from all chunks
            for chunk_result in results:
                similarity_matrix.update(chunk_result)
        
        return similarity_matrix
    
    def _calculate_name_similarity(self, name1: str, name2: str) -> float:
        """Calculate similarity between concept names."""
        # Simple word overlap similarity
        words1 = set(re.findall(r'\w+', name1.lower()))
        words2 = set(re.findall(r'\w+', name2.lower()))
        
        if not words1 and not words2:
            return 0.0
        
        intersection = len(words1.intersection(words2))
        union = len(words1.union(words2))
        
        return intersection / union if union > 0 else 0.0
    
    async def _perform_clustering_parallel(
        self,
        concepts: List[Node],
        similarity_matrix: Dict[Tuple[str, str], float],
        threshold: float,
        max_clusters: int
    ) -> List[ConceptCluster]:
        """Perform concept clustering with parallel processing."""
        # Process concepts in parallel chunks for cluster formation
        def find_clusters_chunk(concept_chunk):
            chunk_clusters = []
            chunk_used = set()
            
            for concept in concept_chunk:
                if concept.id in chunk_used:
                    continue
                
                # Find similar concepts for this cluster
                cluster_concepts = [concept]
                chunk_used.add(concept.id)
                
                for other_concept in concepts:
                    if other_concept.id in chunk_used:
                        continue
                    
                    # Check similarity
                    pair_key = (concept.id, other_concept.id) if concept.id < other_concept.id else (other_concept.id, concept.id)
                    similarity = similarity_matrix.get(pair_key, 0.0)
                    
                    if similarity >= threshold:
                        cluster_concepts.append(other_concept)
                        chunk_used.add(other_concept.id)
                
                if len(cluster_concepts) > 1:  # Only create cluster if it has multiple concepts
                    chunk_clusters.append((cluster_concepts, chunk_used))
            
            return chunk_clusters
        
        # Split concepts into chunks for parallel processing
        chunk_size = max(1, len(concepts) // self.max_workers)
        concept_chunks = [concepts[i:i + chunk_size] for i in range(0, len(concepts), chunk_size)]
        
        loop = asyncio.get_event_loop()
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            tasks = [
                loop.run_in_executor(executor, find_clusters_chunk, chunk)
                for chunk in concept_chunks
            ]
            
            chunk_results = await asyncio.gather(*tasks)
        
        # Combine results and resolve overlaps
        all_cluster_data = []
        for chunk_result in chunk_results:
            all_cluster_data.extend(chunk_result)
        
        # Remove overlapping clusters (keep largest ones)
        final_clusters = []
        all_used = set()
        
        # Sort by cluster size (largest first)
        all_cluster_data.sort(key=lambda x: len(x[0]), reverse=True)
        
        for cluster_concepts, cluster_used in all_cluster_data:
            # Check for overlap with already processed clusters
            if not any(c.id in all_used for c in cluster_concepts):
                # Create cluster
                cluster_id = f"cluster_{len(final_clusters)}"
                cluster_name = self._generate_cluster_name(cluster_concepts)
                
                cluster = ConceptCluster(
                    id=cluster_id,
                    name=cluster_name,
                    core_concepts=cluster_concepts[:5],  # Top 5 as core
                    related_concepts=cluster_concepts[5:] if len(cluster_concepts) > 5 else [],
                    strength=len(cluster_concepts) / len(concepts),
                    keywords=self._extract_cluster_keywords(cluster_concepts)
                )
                
                final_clusters.append(cluster)
                all_used.update(c.id for c in cluster_concepts)
                
                if len(final_clusters) >= max_clusters:
                    break
        
        return final_clusters
    
    def _generate_cluster_name(self, concepts: List[Node]) -> str:
        """Generate a descriptive name for a cluster."""
        # Extract common words from concept names
        all_words = []
        for concept in concepts:
            words = re.findall(r'\w+', concept.name.lower())
            all_words.extend(words)
        
        # Count word frequency
        word_counts = Counter(all_words)
        
        # Get most common words (excluding very common ones)
        common_words = [word for word, count in word_counts.most_common(3) 
                       if count > 1 and word not in {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by'}]
        
        if common_words:
            return f"Cluster: {', '.join(common_words[:2])}"
        else:
            return f"Cluster: {concepts[0].name.split()[0] if concepts else 'Unknown'}"
    
    def _extract_cluster_keywords(self, concepts: List[Node]) -> List[str]:
        """Extract keywords that represent the cluster."""
        all_words = []
        for concept in concepts:
            # Extract words from name and description
            words = re.findall(r'\w+', concept.name.lower())
            if concept.description:
                words.extend(re.findall(r'\w+', concept.description.lower()))
            all_words.extend(words)
        
        # Count word frequency and return top keywords
        word_counts = Counter(all_words)
        return [word for word, count in word_counts.most_common(10) 
                if count > 1 and len(word) > 2]
    
    async def _perform_clustering(
        self,
        concepts: List[Node],
        similarity_matrix: Dict[Tuple[str, str], float],
        threshold: float,
        max_clusters: int
    ) -> List[ConceptCluster]:
        """Perform agglomerative clustering on concepts."""
        # Start with each concept as its own cluster
        clusters = [[concept] for concept in concepts]
        
        while len(clusters) > max_clusters:
            best_similarity = -1
            best_pair = None
            
            # Find the most similar pair of clusters
            for i in range(len(clusters)):
                for j in range(i + 1, len(clusters)):
                    similarity = self._cluster_similarity(
                        clusters[i], clusters[j], similarity_matrix
                    )
                    
                    if similarity > best_similarity and similarity >= threshold:
                        best_similarity = similarity
                        best_pair = (i, j)
            
            if best_pair is None:
                break  # No more clusters can be merged
            
            # Merge the best pair
            i, j = best_pair
            merged_cluster = clusters[i] + clusters[j]
            
            # Remove the original clusters (remove j first to maintain indices)
            clusters.pop(j)
            clusters.pop(i)
            clusters.append(merged_cluster)
        
        # Convert to ConceptCluster objects
        result_clusters = []
        for i, cluster_concepts in enumerate(clusters):
            if len(cluster_concepts) >= 2:  # Only include clusters with multiple concepts
                # Determine core vs related concepts
                core_concepts = cluster_concepts[:max(1, len(cluster_concepts) // 2)]
                related_concepts = cluster_concepts[len(core_concepts):]
                
                # Generate cluster name from most important concept
                cluster_name = core_concepts[0].name if core_concepts else f"Cluster_{i}"
                
                # Calculate cluster strength
                strength = sum(c.importance_score for c in cluster_concepts) / len(cluster_concepts)
                
                # Extract keywords
                keywords = self._extract_cluster_keywords(cluster_concepts)
                
                cluster = ConceptCluster(
                    id=f"cluster_{i}",
                    name=cluster_name,
                    core_concepts=core_concepts,
                    related_concepts=related_concepts,
                    strength=strength,
                    keywords=keywords
                )
                result_clusters.append(cluster)
        
        return result_clusters
    
    def _cluster_similarity(
        self,
        cluster1: List[Node],
        cluster2: List[Node],
        similarity_matrix: Dict[Tuple[str, str], float]
    ) -> float:
        """Calculate similarity between two clusters."""
        total_similarity = 0.0
        count = 0
        
        for concept1 in cluster1:
            for concept2 in cluster2:
                similarity = similarity_matrix.get((concept1.id, concept2.id), 0.0)
                total_similarity += similarity
                count += 1
        
        return total_similarity / count if count > 0 else 0.0
    
    def _extract_cluster_keywords(self, concepts: List[Node]) -> List[str]:
        """Extract keywords that characterize a cluster."""
        word_counts = Counter()
        
        for concept in concepts:
            # Extract words from name and description
            words = re.findall(r'\w+', concept.name.lower())
            if concept.description:
                words.extend(re.findall(r'\w+', concept.description.lower()))
            
            for word in words:
                if len(word) > 3:  # Filter out short words
                    word_counts[word] += 1
        
        # Return most common words
        return [word for word, count in word_counts.most_common(10)]

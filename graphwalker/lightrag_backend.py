"""
LightRAG backend implementation for GraphWalker.

This module provides integration with LightRAG for knowledge graph operations.
"""

import json
import os
import numpy as np
from typing import Dict, List, Optional, Any, Union, TYPE_CHECKING

if TYPE_CHECKING:
    from lightrag import LightRAG as LightRAGClass, QueryParam as QueryParamClass
    from lightrag.utils import EmbeddingFunc
    
try:
    from lightrag import LightRAG as LightRAGClass, QueryParam as QueryParamClass
    from lightrag.utils import EmbeddingFunc
    LIGHTRAG_AVAILABLE = True
except ImportError:
    LIGHTRAG_AVAILABLE = False
    LightRAGClass = None
    QueryParamClass = None
    EmbeddingFunc = None

from .core import Node, Edge, GraphBackend, NodeType


class LightRAGBackend(GraphBackend):
    """
    LightRAG backend implementation for GraphWalker.
    
    Provides access to LightRAG's knowledge graph functionality.
    """
    
    def __init__(
        self,
        working_dir: str = "./lightrag_workspace",
        llm_model_func=None,
        embedding_func=None,
        **lightrag_kwargs
    ):
        """
        Initialize LightRAG backend.
        
        Args:
            working_dir: Directory for LightRAG storage
            llm_model_func: LLM function for LightRAG  
            embedding_func: Embedding function for LightRAG
            **lightrag_kwargs: Additional arguments for LightRAG initialization
        """
        if not LIGHTRAG_AVAILABLE:
            raise ImportError("LightRAG is not available. Please install it with: pip install lightrag-hku")
        
        self.working_dir = working_dir
        self._lightrag = None
        self._initialized = False
        
        # Use simple defaults that don't require API keys for read-only operations
        self.llm_model_func = llm_model_func or self._dummy_llm
        self.embedding_func = embedding_func  # Don't create dummy embedding func
        
        self.lightrag_kwargs = lightrag_kwargs
        
        # Cache for nodes and edges to improve performance
        self._node_cache: Dict[str, Node] = {}
        self._edge_cache: List[Edge] = []
        self._nodes_cache_valid = False
        self._edges_cache_valid = False
    
    def _dummy_llm(self, prompt, **kwargs):
        """Dummy LLM function for read-only operations."""
        return "Read-only mode - LLM not needed for graph exploration"
    
    async def _dummy_embed(self, texts, **kwargs):
        """Dummy embedding function for read-only operations."""
        if isinstance(texts, str):
            texts = [texts]
        # Return dummy embeddings
        return [np.random.rand(1536).tolist() for _ in texts]
    
    async def initialize(self):
        """Initialize the LightRAG instance."""
        if self._initialized:
            return
        
        # Ensure working directory exists
        if not os.path.exists(self.working_dir):
            os.makedirs(self.working_dir, exist_ok=True)
        
        # Skip LightRAG initialization for now - just work with files directly
        self._lightrag = None
        print("Warning: Running in file-only mode without LightRAG initialization")
        
        self._initialized = True
    
    async def _ensure_initialized(self):
        """Ensure LightRAG is initialized."""
        if not self._initialized:
            await self.initialize()
    
    async def get_nodes(self, filters: Optional[Dict[str, Any]] = None) -> List[Node]:
        """
        Retrieve nodes from the LightRAG knowledge graph.
        
        Args:
            filters: Optional filters to apply (not fully implemented yet)
            
        Returns:
            List of Node objects
        """
        await self._ensure_initialized()
        
        if self._nodes_cache_valid and not filters:
            return list(self._node_cache.values())
        
        nodes = []
        
        try:
            # First try to load from GraphML file which has the most complete entity data
            nodes = await self._extract_entities_from_graphml()
            
            # If GraphML doesn't exist or is empty, try other storage files
            if not nodes:
                nodes = await self._extract_entities_from_files()
            
        except Exception as e:
            print(f"Warning: Could not retrieve nodes from LightRAG: {e}")
            # Return empty list if we can't access the graph
            nodes = []
        
        # Apply filters if provided
        if filters and nodes:
            nodes = self._apply_node_filters(nodes, filters)
        
        # Update cache
        for node in nodes:
            self._node_cache[node.id] = node
        
        self._nodes_cache_valid = True
        return nodes
    
    async def _extract_entities_from_graphml(self) -> List[Node]:
        """
        Extract entities from LightRAG GraphML file.
        
        Returns:
            List of Node objects extracted from GraphML
        """
        nodes = []
        graphml_path = os.path.join(self.working_dir, "graph_chunk_entity_relation.graphml")
        
        if not os.path.exists(graphml_path):
            return nodes
        
        try:
            import xml.etree.ElementTree as ET
            
            tree = ET.parse(graphml_path)
            root = tree.getroot()
            
            # Define namespace for GraphML
            ns = {'graphml': 'http://graphml.graphdrawing.org/xmlns'}
            
            # Extract all nodes from GraphML
            for node_elem in root.findall('.//graphml:node', ns):
                node_id = node_elem.get('id')
                if not node_id:
                    continue
                
                # Extract node attributes
                entity_id = None
                entity_type = None
                description = ""
                source_id = None
                file_path = None
                
                for data_elem in node_elem.findall('graphml:data', ns):
                    key = data_elem.get('key')
                    value = data_elem.text or ""
                    
                    if key == 'd0':  # entity_id
                        entity_id = value
                    elif key == 'd1':  # entity_type
                        entity_type = value
                    elif key == 'd2':  # description
                        description = value
                    elif key == 'd3':  # source_id
                        source_id = value
                    elif key == 'd4':  # file_path
                        file_path = value
                
                # Map entity types to our NodeType enum
                if entity_type == 'organization':
                    node_type = NodeType.ENTITY
                elif entity_type == 'category':
                    node_type = NodeType.CONCEPT
                elif entity_type == 'location':
                    node_type = NodeType.ENTITY
                elif entity_type == 'person':
                    node_type = NodeType.ENTITY
                else:
                    node_type = NodeType.CONCEPT  # Default for unknown types
                
                # Create Node object
                node = Node(
                    id=node_id,
                    name=entity_id or node_id,
                    node_type=node_type,
                    description=description,
                    properties={
                        'entity_id': entity_id,
                        'entity_type': entity_type,
                        'source_id': source_id,
                        'file_path': file_path
                    }
                )
                
                nodes.append(node)
                self._node_cache[node_id] = node
                
        except Exception as e:
            print(f"Error parsing GraphML file: {e}")
        
        return nodes

    async def _extract_entities_from_files(self) -> List[Node]:
        """
        Extract entities from LightRAG storage files.
        
        Returns:
            List of Node objects extracted from files
        """
        nodes = []
        
        # Try to read from various LightRAG storage files
        storage_files = [
            "kv_store_full_docs.json",
            "vdb_entities.json", 
            "graph_chunk_entity_relation.graphml"
        ]
        
        for filename in storage_files:
            file_path = os.path.join(self.working_dir, filename)
            if os.path.exists(file_path):
                try:
                    nodes.extend(await self._parse_storage_file(file_path))
                except Exception as e:
                    print(f"Warning: Could not parse {filename}: {e}")
        
        return nodes
    
    async def _parse_storage_file(self, file_path: str) -> List[Node]:
        """
        Parse a LightRAG storage file to extract nodes.
        
        Args:
            file_path: Path to the storage file
            
        Returns:
            List of Node objects
        """
        nodes = []
        
        try:
            if file_path.endswith('.json'):
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    
                    # Handle different JSON structures
                    if isinstance(data, dict):
                        for key, value in data.items():
                            if isinstance(value, dict):
                                # Try to extract entity information
                                entity_name = value.get('entity_name', key)
                                description = value.get('description', '')
                                
                                node = Node(
                                    id=key,
                                    name=entity_name,
                                    node_type=NodeType.ENTITY,
                                    description=description,
                                    properties=value
                                )
                                nodes.append(node)
                                self._node_cache[key] = node
            
            elif file_path.endswith('.graphml'):
                # Parse GraphML file for entities
                # This is a simplified parser - you might want to use a proper XML parser
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    # Simple extraction - this should be improved with proper XML parsing
                    if 'node' in content:
                        # Extract basic node information from GraphML
                        # This is a placeholder - implement proper GraphML parsing
                        pass
        
        except Exception as e:
            print(f"Error parsing file {file_path}: {e}")
        
        return nodes
    
    def _apply_node_filters(self, nodes: List[Node], filters: Dict[str, Any]) -> List[Node]:
        """Apply filters to the node list."""
        filtered_nodes = nodes
        
        if 'node_type' in filters:
            node_type = filters['node_type']
            if isinstance(node_type, str):
                node_type = NodeType(node_type)
            filtered_nodes = [n for n in filtered_nodes if n.node_type == node_type]
        
        if 'name_contains' in filters:
            name_filter = filters['name_contains'].lower()
            filtered_nodes = [n for n in filtered_nodes if name_filter in n.name.lower()]
        
        return filtered_nodes
    
    async def get_edges(self, node_ids: Optional[List[str]] = None) -> List[Edge]:
        """
        Retrieve edges from the LightRAG knowledge graph.
        
        Args:
            node_ids: Optional list of node IDs to filter edges
            
        Returns:
            List of Edge objects
        """
        await self._ensure_initialized()
        
        if self._edges_cache_valid and not node_ids:
            return self._edge_cache
        
        edges = []
        
        try:
            # Extract edges from GraphML file
            edges = await self._extract_edges_from_graphml()
        except Exception as e:
            print(f"Warning: Could not retrieve edges from LightRAG: {e}")
        
        # Filter by node_ids if provided
        if node_ids and edges:
            node_id_set = set(node_ids)
            edges = [e for e in edges if e.source.id in node_id_set or e.target.id in node_id_set]
        else:
            # Only cache the full edge list if we're not filtering
            self._edge_cache = edges
            self._edges_cache_valid = True

        return edges
    
    async def _extract_edges_from_graphml(self) -> List[Edge]:
        """
        Extract edges from LightRAG GraphML file.
        
        Returns:
            List of Edge objects extracted from GraphML
        """
        edges = []
        graphml_path = os.path.join(self.working_dir, "graph_chunk_entity_relation.graphml")
        
        if not os.path.exists(graphml_path):
            return edges
        
        try:
            import xml.etree.ElementTree as ET
            
            tree = ET.parse(graphml_path)
            root = tree.getroot()
            
            # Define namespace for GraphML
            ns = {'graphml': 'http://graphml.graphdrawing.org/xmlns'}
            
            # First pass: collect all nodes to create node objects
            nodes_map = {}
            for node_elem in root.findall('.//graphml:node', ns):
                node_id = node_elem.get('id')
                if not node_id:
                    continue
                
                # Get basic node info for edge creation
                entity_id = None
                entity_type = None
                
                for data_elem in node_elem.findall('graphml:data', ns):
                    key = data_elem.get('key')
                    value = data_elem.text or ""
                    
                    if key == 'd0':  # entity_id
                        entity_id = value
                    elif key == 'd1':  # entity_type
                        entity_type = value
                
                # Map entity types to our NodeType enum
                if entity_type == 'organization':
                    node_type = NodeType.ENTITY
                elif entity_type == 'category':
                    node_type = NodeType.CONCEPT
                elif entity_type == 'location':
                    node_type = NodeType.ENTITY
                elif entity_type == 'person':
                    node_type = NodeType.ENTITY
                else:
                    node_type = NodeType.CONCEPT
                
                node = Node(
                    id=node_id,
                    name=entity_id or node_id,
                    node_type=node_type,
                    description="",
                    properties={'entity_type': entity_type}
                )
                nodes_map[node_id] = node
            
            # Second pass: extract edges using both namespaced and non-namespaced queries
            edge_queries = [
                './/graphml:edge',  # Try with namespace first
                './/edge'          # Fallback to no namespace
            ]
            
            for query in edge_queries:
                edge_elements = root.findall(query, ns if 'graphml:' in query else {})
                if edge_elements:
                    print(f"Found {len(edge_elements)} edges using query: {query}")
                    break
            else:
                print("No edges found with any query")
                return edges
            
            for edge_elem in edge_elements:
                source_id = edge_elem.get('source')
                target_id = edge_elem.get('target')
                
                if not source_id or not target_id:
                    continue
                
                # Create nodes if they don't exist (in case we missed them)
                if source_id not in nodes_map:
                    nodes_map[source_id] = Node(
                        id=source_id,
                        name=source_id,
                        node_type=NodeType.ENTITY,
                        description="",
                        properties={}
                    )
                
                if target_id not in nodes_map:
                    nodes_map[target_id] = Node(
                        id=target_id,
                        name=target_id,
                        node_type=NodeType.ENTITY,
                        description="",
                        properties={}
                    )
                
                # Extract edge attributes
                weight = 1.0
                description = ""
                keywords = ""
                
                data_queries = [
                    'graphml:data',  # Try with namespace first
                    'data'           # Fallback to no namespace
                ]
                
                data_elements = []
                for data_query in data_queries:
                    data_elements = edge_elem.findall(data_query, ns if 'graphml:' in data_query else {})
                    if data_elements:
                        break
                
                for data_elem in data_elements:
                    key = data_elem.get('key')
                    value = data_elem.text or ""
                    
                    if key == 'd6':  # weight
                        try:
                            weight = float(value)
                        except ValueError:
                            weight = 1.0
                    elif key == 'd7':  # description
                        description = value
                    elif key == 'd8':  # keywords
                        keywords = value
                
                # Create Edge object
                edge = Edge(
                    source=nodes_map[source_id],
                    target=nodes_map[target_id],
                    relationship_type=keywords or "related_to",
                    weight=weight,
                    properties={
                        'description': description,
                        'keywords': keywords
                    }
                )
                
                edges.append(edge)
                
        except Exception as e:
            print(f"Error parsing GraphML edges: {e}")
            import traceback
            traceback.print_exc()
        
        print(f"Successfully extracted {len(edges)} edges from GraphML")
        return edges
    
    async def get_neighbors(self, node_id: str, max_depth: int = 1) -> List[Node]:
        """
        Get neighboring nodes for a given node.
        
        Args:
            node_id: ID of the node to find neighbors for
            max_depth: Maximum depth to search (currently only depth=1 supported)
            
        Returns:
            List of neighboring nodes
        """
        await self._ensure_initialized()
        
        neighbors = []
        
        # Get all edges and find those connected to the node
        edges = await self.get_edges()
        
        for edge in edges:
            if edge.source.id == node_id:
                neighbors.append(edge.target)
            elif edge.target.id == node_id:
                neighbors.append(edge.source)
        
        # Remove duplicates
        unique_neighbors = []
        seen_ids = set()
        for neighbor in neighbors:
            if neighbor.id not in seen_ids:
                seen_ids.add(neighbor.id)
                unique_neighbors.append(neighbor)
        
        return unique_neighbors
    
    async def search_nodes(self, query: str, limit: int = 10) -> List[Node]:
        """
        Search for nodes based on a query using LightRAG's vector search capabilities.
        
        Args:
            query: Search query
            limit: Maximum number of results to return
            
        Returns:
            List of nodes matching the query
        """
        await self._ensure_initialized()
        
        try:
            # Use LightRAG's vector search if available
            if self._lightrag and hasattr(self._lightrag, 'entities_vdb') and getattr(self._lightrag, 'entities_vdb', None):
                # Query the entities vector database directly
                try:
                    results = await getattr(self._lightrag, 'entities_vdb').query(query, top_k=limit)
                    
                    nodes = []
                    for result in results:
                        entity_name = result.get('entity_name', '')
                        if entity_name:
                            # Get full node data
                            node = await self.get_node_by_id(entity_name)
                            if node:
                                # Set relevance score from vector similarity
                                node.importance_score = result.get('score', 0.0)
                                nodes.append(node)
                    
                    return nodes[:limit]
                    
                except Exception as e:
                    print(f"Vector search failed, falling back to text search: {e}")
            
            # Fallback to enhanced text-based search
            all_nodes = await self.get_nodes()
            
            # Enhanced relevance scoring
            scored_nodes = []
            query_lower = query.lower()
            query_words = set(query_lower.split())
            
            for node in all_nodes:
                score = 0.0
                
                # Score based on exact name match
                if query_lower == node.name.lower():
                    score += 10.0
                elif query_lower in node.name.lower():
                    score += 5.0
                
                # Score based on word matches in name
                name_words = set(node.name.lower().split())
                word_matches = len(query_words.intersection(name_words))
                score += word_matches * 2.0
                
                # Score based on description match
                if node.description:
                    desc_lower = node.description.lower()
                    if query_lower in desc_lower:
                        score += 1.0
                    
                    desc_words = set(desc_lower.split())
                    desc_word_matches = len(query_words.intersection(desc_words))
                    score += desc_word_matches * 0.5
                
                # Score based on entity type relevance
                if hasattr(node, 'properties') and node.properties:
                    entity_type = node.properties.get('entity_type', '').lower()
                    if entity_type and query_lower in entity_type:
                        score += 1.5
                
                if score > 0:
                    node.importance_score = score
                    scored_nodes.append(node)
            
            # Sort by score and return top results
            scored_nodes.sort(key=lambda n: n.importance_score, reverse=True)
            return scored_nodes[:limit]
        
        except Exception as e:
            print(f"Warning: Error during search: {e}")
            # Final fallback to simple text matching
            all_nodes = await self.get_nodes()
            query_lower = query.lower()
            
            matching_nodes = [
                node for node in all_nodes
                if query_lower in node.name.lower() or 
                (node.description and query_lower in node.description.lower())
            ]
            
            return matching_nodes[:limit]
    
    async def get_node_by_id(self, node_id: str) -> Optional[Node]:
        """
        Get a specific node by its ID.
        
        Args:
            node_id: ID of the node to retrieve
            
        Returns:
            Node object if found, None otherwise
        """
        await self._ensure_initialized()
        
        if node_id in self._node_cache:
            return self._node_cache[node_id]
        
        # If not in cache, get all nodes and find the one with matching ID
        nodes = await self.get_nodes()
        
        for node in nodes:
            if node.id == node_id:
                return node
        
        return None
    
    async def insert_documents(self, documents: List[str], file_paths: Optional[List[str]] = None):
        """
        Insert documents into LightRAG for processing.
        
        Args:
            documents: List of document contents
            file_paths: Optional list of file paths for the documents
        """
        await self._ensure_initialized()
        
        if not self._lightrag:
            raise RuntimeError("LightRAG not available - cannot insert documents")
        
        # Insert documents into LightRAG
        try:
            if len(documents) == 1:
                if hasattr(self._lightrag, 'ainsert'):
                    await self._lightrag.ainsert(documents[0], file_paths=file_paths)
                elif hasattr(self._lightrag, 'insert'):
                    self._lightrag.insert(documents[0], file_paths=file_paths)
            else:
                if hasattr(self._lightrag, 'ainsert'):
                    await self._lightrag.ainsert(documents, file_paths=file_paths)
                elif hasattr(self._lightrag, 'insert'):
                    self._lightrag.insert(documents, file_paths=file_paths)
        except Exception as e:
            print(f"Error inserting documents: {e}")
            raise
        
        # Invalidate cache since new data has been added
        self._cache_valid = False
        self._node_cache.clear()
        self._edge_cache.clear()
    
    async def query_lightrag(self, query: str, mode: str = "hybrid") -> str:
        """
        Query LightRAG directly.
        
        Args:
            query: Query string
            mode: Query mode ("local", "global", "hybrid", "naive", "mix", "bypass")
            
        Returns:
            Response from LightRAG
        """
        await self._ensure_initialized()
        
        if not self._lightrag:
            raise RuntimeError("LightRAG not available - cannot query")
        
        # Validate mode
        valid_modes = ["local", "global", "hybrid", "naive", "mix", "bypass"]
        if mode not in valid_modes:
            mode = "hybrid"
        
        try:
            if hasattr(self._lightrag, 'aquery') and LIGHTRAG_AVAILABLE and QueryParamClass:
                response = await self._lightrag.aquery(
                    query,
                    param=QueryParamClass(mode=mode)  # type: ignore
                )
            elif hasattr(self._lightrag, 'query') and LIGHTRAG_AVAILABLE and QueryParamClass:
                response = self._lightrag.query(
                    query,
                    param=QueryParamClass(mode=mode)  # type: ignore
                )
            else:
                response = f"Mock response for query: {query}"
            
            # Handle both string and async iterator responses
            if hasattr(response, '__aiter__'):
                # Async iterator - collect all chunks
                chunks = []
                try:
                    async for chunk in response:  # type: ignore
                        chunks.append(str(chunk))
                    return ''.join(chunks)
                except Exception:
                    return str(response)
            else:
                return str(response)
                
        except Exception as e:
            print(f"Error querying LightRAG: {e}")
            return f"Error: {e}"
    
    def clear_cache(self):
        """Clear the internal cache."""
        self._cache_valid = False
        self._node_cache.clear()
        self._edge_cache.clear()
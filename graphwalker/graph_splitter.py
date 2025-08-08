"""
Graph Splitter for separating knowledge graphs by source documents.

This module provides functionality to split a unified knowledge graph into
individual sub-graphs based on source documents or data sources.
"""

import os
import hashlib
from typing import Dict, List, Any, Optional, Tuple
from collections import defaultdict
from dataclasses import dataclass, field
import json

from .core import Node, Edge, GraphBackend


@dataclass
class SourceGraph:
    """Represents a sub-graph for a specific source."""
    source_id: str
    source_name: str
    file_path: Optional[str] = None
    nodes: List[Node] = field(default_factory=list)
    edges: List[Edge] = field(default_factory=list)
    node_count: int = 0
    edge_count: int = 0
    
    def __post_init__(self):
        self.node_count = len(self.nodes)
        self.edge_count = len(self.edges)


class GraphSplitter:
    """Splits knowledge graphs by source documents."""
    
    def __init__(self, backend: GraphBackend):
        self.backend = backend
        self.max_workers = int(os.getenv('GRAPHWALKER_MAX_WORKERS', '100'))
        self.cpu_workers = int(os.getenv('GRAPHWALKER_CPU_WORKERS', '32'))
    
    async def split_by_source(
        self, 
        output_dir: Optional[str] = None,
        include_cross_source_edges: bool = False
    ) -> Dict[str, SourceGraph]:
        """
        Split the knowledge graph into individual graphs by source.
        
        Args:
            output_dir: Directory to save individual graph files
            include_cross_source_edges: Whether to include edges between different sources
            
        Returns:
            Dictionary mapping source_id to SourceGraph objects
        """
        print("🔄 Loading complete knowledge graph...")
        
        # Load all nodes and edges using available methods
        all_nodes = await self.backend.get_nodes()  # Get all nodes
        all_edges = await self.backend.get_edges()  # Get all edges
        
        print(f"   📊 Loaded {len(all_nodes)} nodes and {len(all_edges)} edges")
        
        # Group nodes by source
        print("📦 Grouping nodes by source...")
        source_groups = await self._group_nodes_by_source(all_nodes)
        
        print(f"   🎯 Found {len(source_groups)} unique sources")
        
        # Split edges by source
        print("🔗 Analyzing edge relationships...")
        source_edges = await self._split_edges_by_source(
            all_edges, source_groups, include_cross_source_edges
        )
        
        # Create SourceGraph objects
        print("🌳 Building individual source graphs...")
        source_graphs = {}
        
        for source_id, nodes in source_groups.items():
            edges = source_edges.get(source_id, [])
            
            # Get source metadata
            source_name, file_path = self._get_source_metadata(nodes)
            
            source_graph = SourceGraph(
                source_id=source_id,
                source_name=source_name,
                file_path=file_path,
                nodes=nodes,
                edges=edges
            )
            
            source_graphs[source_id] = source_graph
            
            print(f"   📄 {source_name}: {len(nodes)} nodes, {len(edges)} edges")
        
        # Save individual graphs if output directory specified
        if output_dir:
            await self._save_source_graphs(source_graphs, output_dir)
        
        return source_graphs
    
    async def _group_nodes_by_source(self, nodes: List[Node]) -> Dict[str, List[Node]]:
        """Group nodes by their document file path instead of chunk IDs."""
        source_groups = defaultdict(list)
        
        # Build chunk-to-document mapping
        chunk_to_doc = await self._build_chunk_to_document_mapping()
        
        for node in nodes:
            # Extract source_id from node properties
            full_source_id = node.properties.get('source_id') if hasattr(node, 'properties') and node.properties else None
            
            if full_source_id:
                # If it's a cross-document relationship (contains <SEP>), 
                # assign to "cross_document" group
                if '<SEP>' in full_source_id:
                    source_groups["cross_document"].append(node)
                else:
                    # Map chunk ID to document path
                    doc_path = chunk_to_doc.get(full_source_id, full_source_id)
                    # Clean up the document path for use as identifier
                    if doc_path and doc_path.startswith('lightrag_workspace/docs/'):
                        doc_name = doc_path[len('lightrag_workspace/docs/'):]
                        # Remove file extension and clean up name
                        doc_name = doc_name.replace('.md', '').replace('.txt', '')
                        doc_name = doc_name.replace(' ', '_').replace('-', '_')
                        source_groups[doc_name].append(node)
                    else:
                        source_groups[doc_path or full_source_id].append(node)
            else:
                # Nodes without source go to "unknown" group
                source_groups["unknown"].append(node)
        
        return dict(source_groups)
    
    async def _build_chunk_to_document_mapping(self) -> Dict[str, str]:
        """Build mapping from chunk IDs to document file paths."""
        chunk_to_doc = {}
        
        try:
            # Try to read the chunk metadata from LightRAG
            import json
            import os
            
            # Try to read chunk metadata from the knowledge graph directory
            # Use the known knowledge graph path since the demo uses it
            text_chunks_path = 'knowledge_graph/kv_store_text_chunks.json'
            if os.path.exists(text_chunks_path):
                with open(text_chunks_path, 'r', encoding='utf-8') as f:
                    chunks_data = json.load(f)
                
                # Build mapping from chunk data
                for chunk_id, chunk_info in chunks_data.items():
                    if isinstance(chunk_info, dict) and 'file_path' in chunk_info:
                        chunk_to_doc[chunk_id] = chunk_info['file_path']
                    elif isinstance(chunk_info, dict) and 'source' in chunk_info:
                        chunk_to_doc[chunk_id] = chunk_info['source']
        except Exception as e:
            print(f"   ⚠️  Could not build chunk-to-document mapping: {e}")
        
        return chunk_to_doc
    
    async def _split_edges_by_source(
        self, 
        edges: List[Edge], 
        source_groups: Dict[str, List[Node]],
        include_cross_source: bool
    ) -> Dict[str, List[Edge]]:
        """Split edges by source, handling cross-source relationships."""
        
        # Create node to source mapping for fast lookup
        node_to_source = {}
        for source_id, nodes in source_groups.items():
            for node in nodes:
                node_to_source[node.id] = source_id
        
        source_edges = defaultdict(list)
        cross_source_edges = []
        
        for edge in edges:
            source_source = node_to_source.get(edge.source.id, 'unknown')
            target_source = node_to_source.get(edge.target.id, 'unknown')
            
            if source_source == target_source:
                # Edge within same source
                source_edges[source_source].append(edge)
            else:
                # Cross-source edge
                cross_source_edges.append(edge)
                
                if include_cross_source:
                    # Add to both sources
                    source_edges[source_source].append(edge)
                    source_edges[target_source].append(edge)
        
        print(f"   🔀 Found {len(cross_source_edges)} cross-source relationships")
        
        return dict(source_edges)
    
    def _get_source_metadata(self, nodes: List[Node]) -> Tuple[str, Optional[str]]:
        """Extract source name and file path from nodes."""
        file_paths = set()
        source_names = set()
        
        for node in nodes:
            if 'file_path' in node.properties and node.properties['file_path']:
                file_paths.add(node.properties['file_path'])
            
            # Try to extract a meaningful source name
            source_id = node.properties.get('source_id', 'unknown')
            if source_id and source_id != 'unknown':
                source_names.add(source_id)
        
        # Use the most common file path
        file_path = list(file_paths)[0] if file_paths else None
        
        # Generate a meaningful source name
        if source_names:
            source_name = list(source_names)[0]
        elif file_path:
            source_name = os.path.basename(file_path)
        else:
            source_name = "Unknown Source"
        
        return source_name, file_path
    
    async def _save_source_graphs(
        self, 
        source_graphs: Dict[str, SourceGraph], 
        output_dir: str
    ):
        """Save individual source graphs to files."""
        os.makedirs(output_dir, exist_ok=True)
        
        print(f"💾 Saving {len(source_graphs)} source graphs to {output_dir}...")
        
        for source_id, graph in source_graphs.items():
            # Generate hash for very long source IDs to avoid filesystem limits
            source_hash = hashlib.md5(source_id.encode()).hexdigest()[:12]
            
            # Create safe filename - use hash for long source IDs
            if len(source_id) <= 50:
                safe_source_id = "".join(c for c in source_id if c.isalnum() or c in ('-', '_')).rstrip()
                filename_base = safe_source_id[:50]  # Limit length
            else:
                # For very long source IDs, use first chunk + hash
                first_chunk = source_id.split('<SEP>')[0] if '<SEP>' in source_id else source_id[:30]
                safe_first_chunk = "".join(c for c in first_chunk if c.isalnum() or c in ('-', '_')).rstrip()
                filename_base = f"{safe_first_chunk[:20]}_hash_{source_hash}"
            
            # Save as JSON
            json_path = os.path.join(output_dir, f"{filename_base}.json")
            await self._save_graph_json(graph, json_path)
            
            # Save as GraphML
            graphml_path = os.path.join(output_dir, f"{filename_base}.graphml")
            await self._save_graph_graphml(graph, graphml_path)
            
            print(f"   💾 Saved {graph.source_name}: {json_path}, {graphml_path}")
    
    async def _save_graph_json(self, graph: SourceGraph, file_path: str):
        """Save graph as JSON."""
        graph_data = {
            'source_id': graph.source_id,
            'source_name': graph.source_name,
            'file_path': graph.file_path,
            'node_count': graph.node_count,
            'edge_count': graph.edge_count,
            'nodes': [
                {
                    'id': node.id,
                    'name': node.name,
                    'type': node.node_type.value,
                    'description': node.description,
                    'properties': node.properties,
                    'importance_score': node.importance_score,
                    'centrality_scores': node.centrality_scores
                }
                for node in graph.nodes
            ],
            'edges': [
                {
                    'source_id': edge.source.id,
                    'source_name': edge.source.name,
                    'target_id': edge.target.id,
                    'target_name': edge.target.name,
                    'relationship_type': edge.relationship_type,
                    'weight': edge.weight,
                    'properties': edge.properties
                }
                for edge in graph.edges
            ]
        }
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(graph_data, f, indent=2, ensure_ascii=False)
    
    async def _save_graph_graphml(self, graph: SourceGraph, file_path: str):
        """Save graph as GraphML."""
        graphml_content = self._generate_graphml(graph)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(graphml_content)
    
    def _generate_graphml(self, graph: SourceGraph) -> str:
        """Generate GraphML content for a source graph."""
        
        # GraphML header
        graphml = '''<?xml version="1.0" encoding="UTF-8"?>
<graphml xmlns="http://graphml.graphdrawing.org/xmlns"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://graphml.graphdrawing.org/xmlns
         http://graphml.graphdrawing.org/xmlns/1.0/graphml.xsd">
  
  <!-- Node attributes -->
  <key id="d0" for="node" attr.name="name" attr.type="string"/>
  <key id="d1" for="node" attr.name="type" attr.type="string"/>
  <key id="d2" for="node" attr.name="description" attr.type="string"/>
  <key id="d3" for="node" attr.name="source_id" attr.type="string"/>
  <key id="d4" for="node" attr.name="file_path" attr.type="string"/>
  <key id="d5" for="node" attr.name="importance_score" attr.type="double"/>
  
  <!-- Edge attributes -->
  <key id="e0" for="edge" attr.name="relationship_type" attr.type="string"/>
  <key id="e1" for="edge" attr.name="weight" attr.type="double"/>

  <graph id="G" edgedefault="undirected">
'''
        
        # Add nodes
        for node in graph.nodes:
            graphml += f'    <node id="{node.id}">\n'
            graphml += f'      <data key="d0">{self._escape_xml(node.name)}</data>\n'
            graphml += f'      <data key="d1">{node.node_type.value}</data>\n'
            
            if node.description:
                graphml += f'      <data key="d2">{self._escape_xml(node.description)}</data>\n'
            
            source_id = node.properties.get('source_id', graph.source_id)
            graphml += f'      <data key="d3">{self._escape_xml(str(source_id))}</data>\n'
            
            if node.properties.get('file_path'):
                graphml += f'      <data key="d4">{self._escape_xml(node.properties["file_path"])}</data>\n'
            
            graphml += f'      <data key="d5">{node.importance_score}</data>\n'
            graphml += '    </node>\n'
        
        # Add edges
        edge_id = 0
        for edge in graph.edges:
            graphml += f'    <edge id="e{edge_id}" source="{edge.source.id}" target="{edge.target.id}">\n'
            graphml += f'      <data key="e0">{self._escape_xml(edge.relationship_type)}</data>\n'
            graphml += f'      <data key="e1">{edge.weight}</data>\n'
            graphml += '    </edge>\n'
            edge_id += 1
        
        # GraphML footer
        graphml += '''  </graph>
</graphml>'''
        
        return graphml
    
    def _escape_xml(self, text: str) -> str:
        """Escape XML special characters."""
        if not isinstance(text, str):
            text = str(text)
        
        return (text.replace('&', '&amp;')
                   .replace('<', '&lt;')
                   .replace('>', '&gt;')
                   .replace('"', '&quot;')
                   .replace("'", '&apos;'))
    
    async def get_source_statistics(self) -> Dict[str, Any]:
        """Get statistics about sources in the graph."""
        source_graphs = await self.split_by_source()
        
        stats = {
            'total_sources': len(source_graphs),
            'total_nodes': sum(graph.node_count for graph in source_graphs.values()),
            'total_edges': sum(graph.edge_count for graph in source_graphs.values()),
            'sources': {}
        }
        
        for source_id, graph in source_graphs.items():
            stats['sources'][source_id] = {
                'name': graph.source_name,
                'file_path': graph.file_path,
                'nodes': graph.node_count,
                'edges': graph.edge_count,
                'node_types': self._count_node_types(graph.nodes),
                'avg_importance': self._calculate_avg_importance(graph.nodes)
            }
        
        return stats
    
    def _count_node_types(self, nodes: List[Node]) -> Dict[str, int]:
        """Count nodes by type."""
        type_counts = defaultdict(int)
        for node in nodes:
            type_counts[node.node_type.value] += 1
        return dict(type_counts)
    
    def _calculate_avg_importance(self, nodes: List[Node]) -> float:
        """Calculate average importance score."""
        if not nodes:
            return 0.0
        
        total_importance = sum(node.importance_score for node in nodes)
        return total_importance / len(nodes)
    
    async def merge_sources(
        self, 
        source_ids: List[str], 
        new_source_name: str
    ) -> SourceGraph:
        """Merge multiple sources into a single graph."""
        source_graphs = await self.split_by_source()
        
        merged_nodes = []
        merged_edges = []
        
        for source_id in source_ids:
            if source_id in source_graphs:
                merged_nodes.extend(source_graphs[source_id].nodes)
                merged_edges.extend(source_graphs[source_id].edges)
        
        # Remove duplicate edges
        unique_edges = list({(e.source.id, e.target.id, e.relationship_type): e 
                           for e in merged_edges}.values())
        
        return SourceGraph(
            source_id=f"merged_{'_'.join(source_ids)}",
            source_name=new_source_name,
            nodes=merged_nodes,
            edges=unique_edges
        )

#!/usr/bin/env python3
"""
Domain-Agnostic Knowledge Graph Traversal Demo

This demo showcases GraphWalker's ability to automatically analyze and traverse
any LightRAG knowledge graph, identifying core concepts and exploring the graph
in a mind-map style fashion regardless of the domain.
"""

import asyncio
import sys
import os
import concurrent.futures
from pathlib import Path
from typing import List, Dict, Any, Optional
import json
import time

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# Environment variable configuration with 100x increased defaults
try:
    from dotenv import load_dotenv
    load_dotenv()  # Load .env file if available
except ImportError:
    pass  # dotenv not installed, use OS environment only

DEFAULT_MAX_CONCEPTS = int(os.getenv('GRAPHWALKER_MAX_CONCEPTS', '10000'))
DEFAULT_MAX_CLUSTERS = int(os.getenv('GRAPHWALKER_MAX_CLUSTERS', '2000'))
DEFAULT_MAX_NODES = int(os.getenv('GRAPHWALKER_MAX_NODES', '10000'))
DEFAULT_MAX_DEPTH = int(os.getenv('GRAPHWALKER_MAX_DEPTH', '500'))
DEFAULT_CORE_NODE_LIMIT = int(os.getenv('GRAPHWALKER_CORE_NODE_LIMIT', '2000'))
DEFAULT_EXPORT_MAX_CONCEPTS = int(os.getenv('GRAPHWALKER_EXPORT_MAX_CONCEPTS', '10000'))
DEFAULT_EXPORT_MAX_NODES = int(os.getenv('GRAPHWALKER_EXPORT_MAX_NODES', '15000'))
DEFAULT_INTERACTIVE_MAX_NODES = int(os.getenv('GRAPHWALKER_INTERACTIVE_MAX_NODES', '5000'))

from graphwalker.core import GraphWalker
from graphwalker.lightrag_backend import LightRAGBackend
from graphwalker.concept_analyzer import ConceptExtractor, ConceptClusterer
from graphwalker.metrics import GraphMetrics


class DomainAgnosticDemo:
    """Demo class for domain-agnostic graph traversal."""
    
    def __init__(self, lightrag_workspace: str = "./knowledge_graph"):
        """
        Initialize the demo with a LightRAG workspace.
        
        Args:
            lightrag_workspace: Path to the LightRAG workspace directory
        """
        self.workspace = lightrag_workspace
        self.backend = None
        self.walker = None
        self.importance_lookup = {}  # Store importance scores for nodes
        self.max_workers = int(os.getenv('GRAPHWALKER_MAX_WORKERS', '10'))  # Thread pool size
        
    async def initialize(self):
        """Initialize the LightRAG backend and GraphWalker."""
        print(f"🔧 Initializing GraphWalker with workspace: {self.workspace}")
        
        # Initialize LightRAG backend
        self.backend = LightRAGBackend(working_dir=self.workspace)
        await self.backend.initialize()
        
        # Initialize GraphWalker
        self.walker = GraphWalker(self.backend)
        
        print("✅ GraphWalker initialized successfully!")
        
    async def analyze_graph_structure(self) -> Dict[str, Any]:
        """
        Analyze the structure and content of the knowledge graph.
        
        Returns:
            Dictionary containing graph analysis results
        """
        print("\n🔍 Analyzing knowledge graph structure...")
        
        if not self.backend:
            raise RuntimeError("Backend not initialized. Call initialize() first.")
        
        # Get graph metrics
        metrics = GraphMetrics(self.backend)
        stats = await metrics.get_summary_statistics()
        
        # Extract core concepts using concept analyzer
        extractor = ConceptExtractor(self.backend)
        core_concepts = await extractor.extract_core_concepts(method="hybrid", max_concepts=DEFAULT_MAX_CONCEPTS)
        
        # Store importance scores for later lookup
        for concept in core_concepts:
            self.importance_lookup[concept.id] = concept.importance_score
        
        print(f"Debug: Stored {len(self.importance_lookup)} importance scores in analyze_graph_structure")
        
        # Get concept clusters
        clusterer = ConceptClusterer(self.backend)
        clusters = await clusterer.cluster_concepts(core_concepts, max_clusters=DEFAULT_MAX_CLUSTERS)
        
        # Compile analysis results
        analysis_results = {
            "graph_statistics": stats,
            "core_concepts": [
                {
                    "name": concept.name,
                    "type": concept.node_type.value,
                    "importance": concept.importance_score,
                    "description": concept.description[:100] + "..." if concept.description and len(concept.description) > 100 else concept.description
                }
                for concept in core_concepts
            ],
            "concept_clusters": [
                {
                    "name": cluster.name,
                    "strength": cluster.strength,
                    "core_concepts": [c.name for c in cluster.core_concepts],
                    "related_concepts": [c.name for c in cluster.related_concepts],
                    "keywords": cluster.keywords[:5]
                }
                for cluster in clusters
            ]
        }
        
        self._display_graph_analysis(analysis_results)
        return analysis_results
        
    def _display_graph_analysis(self, analysis: Dict[str, Any]):
        """Display graph analysis results in a formatted way."""
        stats = analysis['graph_statistics']
        print("\n📊 Graph Analysis Results:")
        print(f"   📈 Graph Statistics:")
        print(f"      • Total Nodes: {stats['node_count']}")
        print(f"      • Total Edges: {stats['edge_count']}")
        print(f"      • Graph Density: {stats['density']:.3f}")
        
        print(f"\n   🔑 Core Concepts ({len(analysis['core_concepts'])}):")
        for concept in analysis['core_concepts'][:20]:
            print(f"      • {concept['name']} ({concept['type']}) - importance: {concept['importance']:.2f}")
        
        if analysis['concept_clusters']:
            print(f"\n   🌐 Concept Clusters ({len(analysis['concept_clusters'])}):")
            for cluster in analysis['concept_clusters'][:10]:
                print(f"      • {cluster['name']} (strength: {cluster['strength']:.2f})")
                print(f"        Core: {', '.join(cluster['core_concepts'][:5])}")
                print(f"        Keywords: {', '.join(cluster['keywords'][:8])}")
        
        print("\n   📈 Node Type Distribution:")
        for node_type, count in stats['node_type_distribution'].items():
            print(f"      • {node_type}: {count}")
    
    async def find_core_concepts(self, method: str = "hybrid", max_concepts: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Find core concepts using various methods.
        
        Args:
            method: Method to use for concept extraction
            max_concepts: Maximum number of concepts to return
            
        Returns:
            List of core concepts with metadata
        """
        print(f"\n🎯 Finding core concepts using '{method}' method...")
        
        if not self.backend:
            raise RuntimeError("Backend not initialized. Call initialize() first.")
        
        if max_concepts is None:
            max_concepts = DEFAULT_MAX_CONCEPTS
        
        extractor = ConceptExtractor(self.backend)
        core_concepts = await extractor.extract_core_concepts(
            method=method, 
            max_concepts=max_concepts
        )
        
        # Store importance scores for later lookup
        for concept in core_concepts:
            self.importance_lookup[concept.id] = concept.importance_score
        
        concept_data = []
        for concept in core_concepts:
            concept_info = {
                "name": concept.name,
                "type": concept.node_type.value,
                "importance_score": concept.importance_score,
                "description": concept.description,
                "properties": getattr(concept, 'properties', {})
            }
            concept_data.append(concept_info)
        
        print(f"   ✅ Found {len(core_concepts)} core concepts")
        for i, concept in enumerate(core_concepts[:10], 1):
            print(f"      {i}. {concept.name} (score: {concept.importance_score:.2f})")
        
        return concept_data
    
    async def traverse_mindmap_style(
        self, 
        strategy: str = "conceptual_mindmap",
        max_depth: Optional[int] = None,
        max_nodes: Optional[int] = None,
        starting_concept: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Perform mind-map style traversal of the knowledge graph.
        
        Args:
            strategy: Traversal strategy to use
            max_depth: Maximum depth to traverse
            max_nodes: Maximum number of nodes to visit
            starting_concept: Optional starting concept name
            
        Returns:
            Traversal results with metadata
        """
        print(f"\n🗺️  Performing mind-map traversal (strategy: {strategy})...")
        
        # Set defaults if None
        if max_depth is None:
            max_depth = DEFAULT_MAX_DEPTH
        if max_nodes is None:
            max_nodes = DEFAULT_MAX_NODES
        
        if starting_concept:
            # Search for the starting concept
            search_results = await self.backend.search_nodes(starting_concept, limit=1)
            if search_results:
                print(f"   🎯 Starting from concept: {search_results[0].name}")
                result = await self.walker.explore_around_node(
                    search_results[0].id,
                    strategy=strategy,
                    max_depth=max_depth,
                    max_nodes=max_nodes
                )
            else:
                print(f"   ⚠️  Concept '{starting_concept}' not found, using automatic core detection")
                result = await self.walker.traverse_from_core(
                    strategy=strategy,
                    max_depth=max_depth,
                    max_nodes=max_nodes
                )
        else:
            print("   🤖 Automatically identifying starting points...")
            result = await self.walker.traverse_from_core(
                strategy=strategy,
                max_depth=max_depth,
                max_nodes=max_nodes
            )
        
        # Convert result to dictionary
        traversal_data = {
            "starting_nodes": [node.name for node in result.starting_nodes],
            "total_nodes_visited": result.node_count,
            "total_edges_traversed": result.edge_count,
            "traversal_path": result.traversal_path,
            "metadata": result.metadata,
            "visited_nodes": [
                {
                    "name": node.name,
                    "type": node.node_type.value,
                    "importance": self.importance_lookup.get(node.id, getattr(node, 'importance_score', 0.0)),
                    "description": node.description[:100] + "..." if node.description and len(node.description) > 100 else node.description
                }
                for node in result.visited_nodes
            ]
        }
        
        print(f"Debug: Lookup has {len(self.importance_lookup)} entries, checking first few visited nodes:")
        for i, node in enumerate(result.visited_nodes[:3]):
            importance = self.importance_lookup.get(node.id, 0.0)
            print(f"  Node {i}: {node.name} (id: {node.id}) -> importance: {importance}")
        
        self._display_traversal_results(traversal_data)
        return traversal_data
    
    def _display_traversal_results(self, results: Dict[str, Any]):
        """Display traversal results in a formatted way."""
        print(f"\n   📊 Traversal Results:")
        print(f"      • Starting points: {', '.join(results['starting_nodes'])}")
        print(f"      • Nodes visited: {results['total_nodes_visited']}")
        print(f"      • Edges traversed: {results['total_edges_traversed']}")
        
        if 'themes' in results['metadata']:
            print(f"      • Themes explored: {len(results['metadata']['themes'])}")
            for theme in results['metadata']['themes'][:10]:
                print(f"        - {theme}")
        
        print(f"\n   🌟 Top visited concepts:")
        for i, node in enumerate(results['visited_nodes'][:20], 1):
            print(f"      {i}. {node['name']} ({node['type']}) - importance: {node['importance']:.2f}")
    
    async def export_graph_summary(self, output_file: str = "graph_summary.json"):
        """
        Export a comprehensive summary of the graph analysis.
        
        Args:
            output_file: Output file path
        """
        print(f"\n💾 Exporting graph summary to {output_file}...")
        
        # Collect all analysis data
        graph_analysis = await self.analyze_graph_structure()
        core_concepts = await self.find_core_concepts(method="hybrid", max_concepts=DEFAULT_EXPORT_MAX_CONCEPTS)
        
        # Get graph statistics
        metrics = GraphMetrics(self.backend)
        graph_stats = await metrics.get_summary_statistics()
        
        # Perform different traversals
        mindmap_results = await self.traverse_mindmap_style(
            strategy="conceptual_mindmap",
            max_nodes=DEFAULT_EXPORT_MAX_NODES
        )
        
        breadth_first_results = await self.traverse_mindmap_style(
            strategy="breadth_first",
            max_nodes=DEFAULT_EXPORT_MAX_NODES // 2
        )
        
        # Compile comprehensive summary
        summary = {
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "workspace": self.workspace,
            "graph_analysis": graph_analysis,
            "core_concepts": core_concepts,
            "graph_statistics": graph_stats,
            "traversal_results": {
                "conceptual_mindmap": mindmap_results,
                "breadth_first": breadth_first_results
            }
        }
        
        # Export to JSON
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        
        print(f"   ✅ Graph summary exported successfully!")
        return summary
    
    async def interactive_exploration(self):
        """
        Interactive exploration mode where users can query and explore.
        """
        print("\n🎮 Interactive Exploration Mode")
        print("Commands:")
        print("  'search <query>' - Search for concepts")
        print("  'explore <concept>' - Explore around a concept")
        print("  'traverse <strategy>' - Perform full traversal")
        print("  'stats' - Show graph statistics")
        print("  'quit' - Exit")
        
        while True:
            try:
                command = input("\n> ").strip().lower()
                
                if command == "quit":
                    break
                elif command.startswith("search "):
                    query = command[7:]
                    results = await self.backend.search_nodes(query, limit=5)
                    print(f"Found {len(results)} results:")
                    for i, node in enumerate(results, 1):
                        print(f"  {i}. {node.name} ({node.node_type.value})")
                        if node.description:
                            print(f"     {node.description[:100]}...")
                
                elif command.startswith("explore "):
                    concept = command[8:]
                    await self.traverse_mindmap_style(
                        starting_concept=concept,
                        max_nodes=DEFAULT_INTERACTIVE_MAX_NODES
                    )
                
                elif command.startswith("traverse "):
                    strategy = command[9:] or "conceptual_mindmap"
                    await self.traverse_mindmap_style(strategy=strategy)
                
                elif command == "stats":
                    metrics = GraphMetrics(self.backend)
                    stats = await metrics.get_summary_statistics()
                    print(f"Graph Statistics:")
                    for key, value in stats.items():
                        print(f"  {key}: {value}")
                
                else:
                    print("Unknown command. Type 'quit' to exit.")
                    
            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"Error: {e}")


async def main():
    """Main demo function."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Domain-Agnostic Knowledge Graph Traversal Demo")
    parser.add_argument("--workspace", "-w", default="./knowledge_graph", 
                       help="Path to LightRAG workspace directory")
    parser.add_argument("--strategy", "-s", default="conceptual_mindmap",
                       choices=["conceptual_mindmap", "mindmap", "breadth_first", "depth_first", "core_node"],
                       help="Traversal strategy to use")
    parser.add_argument("--max-nodes", "-n", type=int, default=DEFAULT_MAX_NODES,
                       help="Maximum number of nodes to visit")
    parser.add_argument("--max-depth", "-d", type=int, default=DEFAULT_MAX_DEPTH,
                       help="Maximum traversal depth")
    parser.add_argument("--starting-concept", "-c", type=str,
                       help="Starting concept for exploration")
    parser.add_argument("--export", "-e", type=str,
                       help="Export comprehensive analysis to JSON file")
    parser.add_argument("--interactive", "-i", action="store_true",
                       help="Start interactive exploration mode")
    
    args = parser.parse_args()
    
    # Initialize demo
    demo = DomainAgnosticDemo(args.workspace)
    
    try:
        await demo.initialize()
        
        # Perform automatic graph analysis
        await demo.analyze_graph_structure()
        
        # Find core concepts
        await demo.find_core_concepts()
        
        # Perform mind-map traversal
        await demo.traverse_mindmap_style(
            strategy=args.strategy,
            max_depth=args.max_depth,
            max_nodes=args.max_nodes,
            starting_concept=args.starting_concept
        )
        
        # Export if requested
        if args.export:
            await demo.export_graph_summary(args.export)
        
        # Interactive mode if requested
        if args.interactive:
            await demo.interactive_exploration()
            
    except Exception as e:
        print(f"❌ Error during demo: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n🎉 Demo completed!")


if __name__ == "__main__":
    asyncio.run(main())

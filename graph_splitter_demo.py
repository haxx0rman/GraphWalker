#!/usr/bin/env python3
"""
Graph Splitter Demo

Demonstrates splitting a knowledge graph by source documents and creating
individual sub-graphs for analysis.
"""

import asyncio
import os
import sys
from pathlib import Path

# Add the parent directory to the path so we can import graphwalker
sys.path.insert(0, str(Path(__file__).parent))

from graphwalker.lightrag_backend import LightRAGBackend
from graphwalker.graph_splitter import GraphSplitter


class GraphSplitterDemo:
    """Demo class for graph splitting functionality."""
    
    def __init__(self, workspace: str = "./knowledge_graph"):
        self.workspace = workspace
        self.backend = None
        self.splitter = None
    
    async def initialize(self):
        """Initialize the demo with backend and splitter."""
        print("🔄 Initializing Graph Splitter Demo...")
        
        # Initialize backend
        self.backend = LightRAGBackend(working_dir=self.workspace)
        await self.backend.initialize()
        
        # Initialize splitter
        self.splitter = GraphSplitter(self.backend)
        
        print("✅ Graph Splitter Demo initialized successfully!")
    
    async def show_source_statistics(self):
        """Display statistics about sources in the graph."""
        print("\n📊 Analyzing source distribution...")
        
        stats = await self.splitter.get_source_statistics()
        
        print(f"\n📈 Source Statistics:")
        print(f"   🌍 Total Sources: {stats['total_sources']}")
        print(f"   📊 Total Nodes: {stats['total_nodes']}")
        print(f"   🔗 Total Edges: {stats['total_edges']}")
        
        print(f"\n📄 Individual Sources:")
        for source_id, source_stats in stats['sources'].items():
            print(f"   📄 {source_stats['name']} ({source_id}):")
            print(f"      📊 Nodes: {source_stats['nodes']}")
            print(f"      🔗 Edges: {source_stats['edges']}")
            print(f"      🏷️  Node Types: {source_stats['node_types']}")
            print(f"      ⭐ Avg Importance: {source_stats['avg_importance']:.3f}")
            if source_stats['file_path']:
                print(f"      📁 File: {source_stats['file_path']}")
            print()
    
    async def split_and_save_graphs(self, output_dir: str = "./split_graphs"):
        """Split the graph by source and save individual graphs."""
        print(f"\n🔄 Splitting graph by source and saving to {output_dir}...")
        
        # Split the graph
        source_graphs = await self.splitter.split_by_source(
            output_dir=output_dir,
            include_cross_source_edges=True
        )
        
        print(f"\n🎯 Successfully split graph into {len(source_graphs)} source graphs")
        
        # Display summary of each graph
        print(f"\n📊 Split Graph Summary:")
        for source_id, graph in source_graphs.items():
            print(f"   📄 {graph.source_name}:")
            print(f"      🔗 ID: {source_id}")
            print(f"      📊 Nodes: {graph.node_count}")
            print(f"      🔗 Edges: {graph.edge_count}")
            if graph.file_path:
                print(f"      📁 Source: {graph.file_path}")
            print()
        
        return source_graphs
    
    async def analyze_cross_source_connections(self):
        """Analyze connections between different sources."""
        print("\n🔀 Analyzing cross-source connections...")
        
        # Split without cross-source edges to see pure source graphs
        pure_graphs = await self.splitter.split_by_source(include_cross_source_edges=False)
        
        # Split with cross-source edges to see connections
        connected_graphs = await self.splitter.split_by_source(include_cross_source_edges=True)
        
        print(f"\n📊 Cross-Source Connection Analysis:")
        
        for source_id in pure_graphs.keys():
            pure_edges = pure_graphs[source_id].edge_count
            connected_edges = connected_graphs[source_id].edge_count
            cross_edges = connected_edges - pure_edges
            
            if cross_edges > 0:
                print(f"   📄 {pure_graphs[source_id].source_name}:")
                print(f"      🔗 Internal edges: {pure_edges}")
                print(f"      🔀 Cross-source edges: {cross_edges}")
                print(f"      📊 Total edges: {connected_edges}")
                connection_ratio = cross_edges / connected_edges if connected_edges > 0 else 0
                print(f"      📈 Cross-connection ratio: {connection_ratio:.2%}")
                print()
    
    async def demonstrate_source_merging(self):
        """Demonstrate merging multiple sources into one graph."""
        print("\n🔄 Demonstrating source merging...")
        
        # Get available sources
        source_graphs = await self.splitter.split_by_source()
        source_ids = list(source_graphs.keys())
        
        if len(source_ids) >= 2:
            # Merge first two sources as example
            merge_sources = source_ids[:2]
            print(f"   🔗 Merging sources: {[source_graphs[sid].source_name for sid in merge_sources]}")
            
            merged_graph = await self.splitter.merge_sources(
                source_ids=merge_sources,
                new_source_name="Merged Demo Graph"
            )
            
            print(f"   ✅ Created merged graph:")
            print(f"      📊 Nodes: {merged_graph.node_count}")
            print(f"      🔗 Edges: {merged_graph.edge_count}")
            print(f"      🏷️  Name: {merged_graph.source_name}")
        else:
            print("   ⚠️  Need at least 2 sources to demonstrate merging")
    
    async def show_largest_sources(self, top_n: int = 5):
        """Show the largest sources by node count."""
        print(f"\n🏆 Top {top_n} Largest Sources:")
        
        stats = await self.splitter.get_source_statistics()
        
        # Sort sources by node count
        sorted_sources = sorted(
            stats['sources'].items(),
            key=lambda x: x[1]['nodes'],
            reverse=True
        )
        
        for i, (source_id, source_stats) in enumerate(sorted_sources[:top_n], 1):
            print(f"   {i}. {source_stats['name']} ({source_id})")
            print(f"      📊 Nodes: {source_stats['nodes']}")
            print(f"      🔗 Edges: {source_stats['edges']}")
            node_edge_ratio = source_stats['edges'] / source_stats['nodes'] if source_stats['nodes'] > 0 else 0
            print(f"      📈 Edge/Node Ratio: {node_edge_ratio:.2f}")
            print()
    
    async def export_source_list(self, output_file: str = "source_list.json"):
        """Export a list of all sources with metadata."""
        print(f"\n💾 Exporting source list to {output_file}...")
        
        stats = await self.splitter.get_source_statistics()
        
        export_data = {
            'export_timestamp': str(asyncio.get_event_loop().time()),
            'total_sources': stats['total_sources'],
            'total_nodes': stats['total_nodes'],
            'total_edges': stats['total_edges'],
            'sources': []
        }
        
        for source_id, source_stats in stats['sources'].items():
            export_data['sources'].append({
                'source_id': source_id,
                'name': source_stats['name'],
                'file_path': source_stats['file_path'],
                'node_count': source_stats['nodes'],
                'edge_count': source_stats['edges'],
                'node_types': source_stats['node_types'],
                'avg_importance': source_stats['avg_importance']
            })
        
        with open(output_file, 'w', encoding='utf-8') as f:
            import json
            json.dump(export_data, f, indent=2, ensure_ascii=False)
        
        print(f"   ✅ Exported {len(export_data['sources'])} sources to {output_file}")


async def main():
    """Main demo function."""
    print("🌟 Graph Splitter Demo - Split Knowledge Graphs by Source")
    print("=" * 60)
    
    demo = GraphSplitterDemo()
    
    try:
        await demo.initialize()
        
        # Show source statistics
        await demo.show_source_statistics()
        
        # Show largest sources
        await demo.show_largest_sources(top_n=3)
        
        # Analyze cross-source connections
        await demo.analyze_cross_source_connections()
        
        # Split and save graphs
        await demo.split_and_save_graphs()
        
        # Demonstrate source merging
        await demo.demonstrate_source_merging()
        
        # Export source list
        await demo.export_source_list()
        
        print("\n🌟 Graph Splitter Demo completed successfully!")
        
    except Exception as e:
        print(f"❌ Error during graph splitter demo: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())

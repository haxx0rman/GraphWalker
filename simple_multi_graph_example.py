"""
Simple example showing how to use the multi-graph traversal system.

This is a practical example for users who want to quickly:
1. Navigate between complete and source-specific graphs
2. Search across multiple document sources  
3. Explore cross-document relationships

Run with: uv run python simple_multi_graph_example.py
"""

import asyncio
from graphwalker.lightrag_backend import LightRAGBackend
from graphwalker.multi_graph_traversal import MultiGraphTraversal, GraphScope


async def main():
    """Simple example of multi-graph traversal usage."""
    
    print("🔍 GraphWalker Multi-Graph Navigation Example")
    print("=" * 50)
    
    # Initialize the system
    backend = LightRAGBackend(working_dir="./knowledge_graph")
    multi_traversal = MultiGraphTraversal(backend, split_graphs_dir="./split_graphs")
    
    # Check what sources we have available
    sources = await multi_traversal.get_available_sources()
    print(f"📚 Available sources: {sources}")
    
    # Example 1: Search for "option" across all sources
    print("\n🔍 Searching for 'option' across all sources:")
    search_results = await multi_traversal.find_nodes_across_sources("option")
    
    for source_name, nodes in search_results.items():
        print(f"   📖 {source_name}: {len(nodes)} matches")
        for node in nodes[:3]:  # Show first 3
            print(f"      - {node.name}")
    
    # Example 2: Traverse a specific source (first document)
    document_sources = [s for s in sources if s != "cross_document"]
    if document_sources:
        print(f"\n📖 Exploring {document_sources[0]} in detail:")
        result = await multi_traversal.traverse(
            scope=GraphScope.SINGLE_SOURCE,
            source_names=[document_sources[0]],
            strategy="mindmap",
            max_depth=2,
            max_nodes=15
        )
        
        source_result = result.source_results[document_sources[0]]
        print(f"   ✅ Visited {len(source_result.visited_nodes)} nodes")
        print("   🔸 Key nodes found:")
        for node in source_result.visited_nodes[:5]:
            print(f"      - {node.name}")
    
    # Example 3: Explore cross-document connections
    if "cross_document" in sources:
        print("\n🔗 Exploring cross-document relationships:")
        result = await multi_traversal.traverse(
            scope=GraphScope.CROSS_DOCUMENT,
            strategy="breadth_first",
            max_depth=2,
            max_nodes=10
        )
        
        if result.cross_document_result:
            print(f"   ✅ Found {len(result.cross_document_result.visited_nodes)} interconnected nodes")
            print("   🔸 Sample connections:")
            for node in result.cross_document_result.visited_nodes[:5]:
                print(f"      - {node.name}")
    
    # Example 4: Quick stats overview
    print("\n📊 Source Statistics:")
    stats = await multi_traversal.get_source_statistics()
    for source_name, source_stats in stats.items():
        print(f"   🔸 {source_name}: {source_stats['total_nodes']:,} nodes, {source_stats['total_edges']:,} edges")
    
    print("\n✅ Multi-graph navigation complete!")
    print("💡 You can now easily switch between exploring the complete unified graph")
    print("   or diving deep into individual document sources!")


if __name__ == "__main__":
    asyncio.run(main())

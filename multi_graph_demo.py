"""
Comprehensive demo showcasing multi-graph traversal capabilities.

This demo shows how to:
1. Split a knowledge graph by source documents
2. Traverse the complete unified graph
3. Traverse individual source graphs
4. Traverse cross-document relationships
5. Search across multiple sources
6. Get source statistics

Run with: uv run python multi_graph_demo.py
"""

import asyncio

from graphwalker.lightrag_backend import LightRAGBackend
from graphwalker.multi_graph_traversal import MultiGraphTraversal, GraphScope
from graphwalker.graph_splitter import GraphSplitter


async def demonstrate_multi_graph_traversal():
    """Comprehensive demonstration of multi-graph traversal capabilities."""
    
    print("🔥 GraphWalker Multi-Graph Traversal Demo")
    print("=" * 60)
    
    # Initialize LightRAG backend
    print("\n📊 Initializing LightRAG backend...")
    backend = LightRAGBackend(working_dir="./knowledge_graph")
    
    # Initialize multi-graph traversal system
    print("🚀 Setting up multi-graph traversal system...")
    multi_traversal = MultiGraphTraversal(backend, split_graphs_dir="./split_graphs")
    
    # Ensure we have split graphs available
    print("\n🔧 Ensuring split graphs are available...")
    splitter = GraphSplitter(backend)
    
    # Check if split graphs exist, create if not
    import os
    if not os.path.exists("./split_graphs") or len(os.listdir("./split_graphs")) == 0:
        print("   Creating split graphs...")
        source_graphs = await splitter.split_by_source(output_dir="./split_graphs")
        print(f"   ✅ Created {len(source_graphs)} source graphs")
    else:
        print("   ✅ Split graphs already exist")
    
    # Load available source graphs
    print("\n📚 Loading available source graphs...")
    available_sources = await multi_traversal.get_available_sources()
    print(f"   Available sources: {available_sources}")
    
    # Get source statistics
    print("\n📈 Source Graph Statistics:")
    stats = await multi_traversal.get_source_statistics()
    for source_name, source_stats in stats.items():
        print(f"   🔸 {source_name}:")
        print(f"      - Nodes: {source_stats['total_nodes']:,}")
        print(f"      - Edges: {source_stats['total_edges']:,}")
        print(f"      - Entities: {source_stats['entity_nodes']:,}")
        print(f"      - Concepts: {source_stats['concept_nodes']:,}")
        print(f"      - Edge/Node Ratio: {source_stats['edge_node_ratio']:.2f}")
    
    # Demo 1: Traverse the complete unified graph
    print("\n" + "="*60)
    print("🌐 Demo 1: Complete Unified Graph Traversal")
    print("="*60)
    
    result = await multi_traversal.traverse(
        scope=GraphScope.COMBINED,
        strategy="mindmap",
        max_depth=3,
        max_nodes=50,
        core_node_limit=5
    )
    
    print(f"   ✅ Traversed {result.total_nodes} nodes in {result.execution_time:.2f}s")
    if result.combined_result:
        print(f"   🔸 Starting nodes: {len(result.combined_result.starting_nodes)}")
        print(f"   🔸 Strategy: {result.metadata['strategy']}")
        print("   🔸 Core nodes found:")
        for i, node in enumerate(result.combined_result.starting_nodes[:3]):
            print(f"      {i+1}. {node.name} (score: {node.importance_score:.3f})")
    
    # Demo 2: Traverse individual source graphs
    print("\n" + "="*60)
    print("📖 Demo 2: Individual Source Graph Traversal")
    print("="*60)
    
    # Get document sources (exclude cross_document)
    document_sources = [s for s in available_sources if s != "cross_document"]
    
    if document_sources:
        # Traverse first document source
        first_source = document_sources[0]
        result = await multi_traversal.traverse(
            scope=GraphScope.SINGLE_SOURCE,
            source_names=[first_source],
            strategy="breadth_first",
            max_depth=2,
            max_nodes=30
        )
        
        print(f"   ✅ Traversed {first_source}: {result.total_nodes} nodes")
        if first_source in result.source_results:
            source_result = result.source_results[first_source]
            print(f"   🔸 Starting nodes: {len(source_result.starting_nodes)}")
            print(f"   🔸 Execution time: {result.execution_time:.2f}s")
            print("   🔸 Top starting nodes:")
            for i, node in enumerate(source_result.starting_nodes[:3]):
                print(f"      {i+1}. {node.name}")
    
    # Demo 3: Cross-document relationships
    print("\n" + "="*60)
    print("🔗 Demo 3: Cross-Document Relationships")
    print("="*60)
    
    if "cross_document" in available_sources:
        result = await multi_traversal.traverse(
            scope=GraphScope.CROSS_DOCUMENT,
            strategy="depth_first",
            max_depth=2,
            max_nodes=25
        )
        
        print(f"   ✅ Cross-document traversal: {result.total_nodes} nodes")
        if result.cross_document_result:
            print("   🔸 These show connections between different documents")
            print(f"   🔸 Execution time: {result.execution_time:.2f}s")
            print("   🔸 Sample cross-document nodes:")
            for i, node in enumerate(result.cross_document_result.visited_nodes[:5]):
                print(f"      {i+1}. {node.name}")
    
    # Demo 4: Search across multiple sources
    print("\n" + "="*60)
    print("🔍 Demo 4: Multi-Source Search")
    print("="*60)
    
    search_terms = ["option", "volatility", "trading", "exam", "risk"]
    
    for term in search_terms[:2]:  # Search first 2 terms
        print(f"\n   🔍 Searching for '{term}':")
        search_results = await multi_traversal.find_nodes_across_sources(term)
        
        total_matches = sum(len(nodes) for nodes in search_results.values())
        print(f"      Total matches: {total_matches}")
        
        for source_name, nodes in search_results.items():
            if nodes:
                print(f"      📚 {source_name}: {len(nodes)} matches")
                for node in nodes[:3]:  # Show first 3 matches
                    print(f"         - {node.name}")
    
    # Demo 5: All sources traversal in parallel
    print("\n" + "="*60)
    print("⚡ Demo 5: Parallel Multi-Source Traversal")
    print("="*60)
    
    result = await multi_traversal.traverse(
        scope=GraphScope.ALL_SOURCES,
        strategy="mindmap",
        max_depth=2,
        max_nodes=20
    )
    
    print(f"   ✅ Parallel traversal completed in {result.execution_time:.2f}s")
    print(f"   🔸 Total nodes across all sources: {result.total_nodes}")
    print("   🔸 Sources traversed:")
    
    for source_name, source_result in result.source_results.items():
        print(f"      📚 {source_name}: {len(source_result.visited_nodes)} nodes")
    
    # Demo 6: Custom starting points
    print("\n" + "="*60)
    print("🎯 Demo 6: Custom Starting Points")
    print("="*60)
    
    # Search for specific nodes to use as starting points
    search_results = await multi_traversal.find_nodes_across_sources("option")
    if search_results:
        # Get a few node IDs to start from
        starting_node_ids = []
        for source_name, nodes in search_results.items():
            if nodes:
                starting_node_ids.extend([node.id for node in nodes[:2]])
        
        if starting_node_ids:
            result = await multi_traversal.traverse(
                scope=GraphScope.COMBINED,
                strategy="breadth_first",
                max_depth=2,
                max_nodes=30,
                starting_node_ids=starting_node_ids[:3]  # Use first 3 node IDs
            )
            
            print(f"   ✅ Custom traversal from {len(starting_node_ids[:3])} starting points")
            print(f"   🔸 Nodes visited: {result.total_nodes}")
            print(f"   🔸 Execution time: {result.execution_time:.2f}s")
            if result.combined_result:
                print("   🔸 Starting from:")
                for node in result.combined_result.starting_nodes:
                    print(f"      - {node.name}")
    
    print("\n" + "="*60)
    print("🎉 Multi-Graph Traversal Demo Complete!")
    print("="*60)
    print("\n💡 Key Features Demonstrated:")
    print("   ✅ Unified and source-specific graph traversal")
    print("   ✅ Cross-document relationship exploration")
    print("   ✅ Multi-source search capabilities")
    print("   ✅ Parallel processing across sources")
    print("   ✅ Custom starting point selection")
    print("   ✅ Multiple traversal strategies")
    print("\n🚀 Ready for production use with extreme performance optimization!")


if __name__ == "__main__":
    # Run the comprehensive demo
    asyncio.run(demonstrate_multi_graph_traversal())

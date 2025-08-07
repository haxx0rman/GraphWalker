#!/usr/bin/env python3
"""
GraphWalker - Domain-Agnostic Knowledge Graph Traversal Tool

Main entry point for the GraphWalker application that can automatically
analyze and traverse any LightRAG knowledge graph using sophisticated
mind-map style algorithms.
"""

import asyncio
import argparse
import sys
from pathlib import Path
from typing import Optional

# Import core modules
from graphwalker.core import GraphWalker
from graphwalker.lightrag_backend import LightRAGBackend
from graphwalker.concept_analyzer import ConceptExtractor, DomainAnalyzer
from graphwalker.metrics import GraphMetrics


async def analyze_graph(workspace: str, verbose: bool = False):
    """
    Perform comprehensive analysis of a knowledge graph.
    
    Args:
        workspace: Path to LightRAG workspace
        verbose: Whether to show detailed output
    """
    print("🔍 Analyzing Knowledge Graph...")
    
    # Initialize backend
    backend = LightRAGBackend(working_dir=workspace)
    await backend.initialize()
    
    # Get basic statistics
    metrics = GraphMetrics(backend)
    stats = await metrics.get_summary_statistics()
    
    print("📊 Graph Statistics:")
    print(f"   • Nodes: {stats.get('node_count', 0)}")
    print(f"   • Edges: {stats.get('edge_count', 0)}")
    print(f"   • Density: {stats.get('density', 0):.3f}")
    
    if verbose:
        print(f"   • Node Types: {stats.get('node_type_distribution', {})}")
        print(f"   • Degree Stats: {stats.get('degree_statistics', {})}")
    
    # Analyze domain
    analyzer = DomainAnalyzer(backend)
    domain_profile = await analyzer.analyze_domain()
    
    print("\n🎯 Domain Analysis:")
    print(f"   • Identified Domain: {domain_profile.domain_name}")
    print(f"   • Confidence: {domain_profile.confidence:.2f}")
    print(f"   • Key Concepts: {len(domain_profile.key_concepts)}")
    print(f"   • Concept Clusters: {len(domain_profile.concept_clusters)}")
    
    if verbose:
        print("\n🔑 Top Key Concepts:")
        for concept in domain_profile.key_concepts[:5]:
            print(f"      • {concept.name} (importance: {concept.importance_score:.2f})")
    
    return domain_profile


async def traverse_graph(
    workspace: str, 
    strategy: str = "conceptual_mindmap",
    max_nodes: int = 25,
    max_depth: int = 3,
    starting_concept: Optional[str] = None,
    verbose: bool = False
):
    """
    Traverse the knowledge graph using the specified strategy.
    
    Args:
        workspace: Path to LightRAG workspace
        strategy: Traversal strategy to use
        max_nodes: Maximum number of nodes to visit
        max_depth: Maximum traversal depth
        starting_concept: Optional starting concept
        verbose: Whether to show detailed output
    """
    print(f"🗺️  Traversing Knowledge Graph (strategy: {strategy})...")
    
    # Initialize
    backend = LightRAGBackend(working_dir=workspace)
    await backend.initialize()
    walker = GraphWalker(backend)
    
    # Perform traversal
    if starting_concept:
        search_results = await backend.search_nodes(starting_concept, limit=1)
        if search_results:
            print(f"   🎯 Starting from: {search_results[0].name}")
            result = await walker.explore_around_node(
                search_results[0].id,
                strategy=strategy,
                max_depth=max_depth,
                max_nodes=max_nodes
            )
        else:
            print(f"   ⚠️  Concept '{starting_concept}' not found, using automatic detection")
            result = await walker.traverse_from_core(
                strategy=strategy,
                max_depth=max_depth,
                max_nodes=max_nodes
            )
    else:
        print("   🤖 Auto-detecting starting points...")
        result = await walker.traverse_from_core(
            strategy=strategy,
            max_depth=max_depth,
            max_nodes=max_nodes
        )
    
    # Display results
    print("\n📊 Traversal Results:")
    print(f"   • Starting Points: {', '.join([n.name for n in result.starting_nodes])}")
    print(f"   • Nodes Visited: {result.node_count}")
    print(f"   • Edges Traversed: {result.edge_count}")
    
    if 'themes' in result.metadata:
        print(f"   • Themes Explored: {len(result.metadata['themes'])}")
    
    if verbose:
        print("\n🌟 Visited Concepts:")
        for i, node in enumerate(result.visited_nodes[:10], 1):
            importance = getattr(node, 'importance_score', 0.0)
            print(f"      {i}. {node.name} ({node.node_type.value}) - {importance:.2f}")
        
        if result.traversal_path:
            print("\n🛤️  Traversal Path (first 10 steps):")
            for i, step in enumerate(result.traversal_path[:10], 1):
                print(f"      {i}. {step}")
    
    return result


async def find_core_concepts(
    workspace: str,
    method: str = "hybrid",
    max_concepts: int = 10,
    verbose: bool = False
):
    """
    Find and display core concepts in the knowledge graph.
    
    Args:
        workspace: Path to LightRAG workspace
        method: Method for concept extraction
        max_concepts: Maximum number of concepts to return
        verbose: Whether to show detailed output
    """
    print(f"🎯 Finding Core Concepts (method: {method})...")
    
    # Initialize
    backend = LightRAGBackend(working_dir=workspace)
    await backend.initialize()
    
    # Extract concepts
    extractor = ConceptExtractor(backend)
    concepts = await extractor.extract_core_concepts(
        method=method,
        max_concepts=max_concepts
    )
    
    print(f"\n🔑 Core Concepts Found: {len(concepts)}")
    for i, concept in enumerate(concepts, 1):
        print(f"   {i}. {concept.name} (score: {concept.importance_score:.2f})")
        if verbose and concept.description:
            desc = concept.description[:100] + "..." if len(concept.description) > 100 else concept.description
            print(f"      {desc}")
    
    return concepts


async def interactive_mode(workspace: str):
    """
    Start interactive exploration mode.
    
    Args:
        workspace: Path to LightRAG workspace
    """
    print("🎮 Interactive Mode - GraphWalker Knowledge Graph Explorer")
    print("Commands:")
    print("  analyze - Analyze the domain")
    print("  concepts [method] - Find core concepts")
    print("  traverse [strategy] - Traverse the graph")
    print("  search <query> - Search for concepts")
    print("  explore <concept> - Explore around a concept")
    print("  stats - Show graph statistics")
    print("  help - Show this help")
    print("  quit - Exit")
    
    # Initialize
    backend = LightRAGBackend(working_dir=workspace)
    await backend.initialize()
    
    while True:
        try:
            command = input("\nGraphWalker> ").strip()
            
            if not command:
                continue
            elif command == "quit":
                break
            elif command == "help":
                print("Available commands: analyze, concepts, traverse, search, explore, stats, help, quit")
            elif command == "analyze":
                await analyze_graph(workspace, verbose=True)
            elif command.startswith("concepts"):
                parts = command.split()
                method = parts[1] if len(parts) > 1 else "hybrid"
                await find_core_concepts(workspace, method=method, verbose=True)
            elif command.startswith("traverse"):
                parts = command.split()
                strategy = parts[1] if len(parts) > 1 else "conceptual_mindmap"
                await traverse_graph(workspace, strategy=strategy, verbose=True)
            elif command.startswith("search "):
                query = command[7:]
                results = await backend.search_nodes(query, limit=5)
                print(f"Found {len(results)} results:")
                for i, node in enumerate(results, 1):
                    print(f"  {i}. {node.name} ({node.node_type.value})")
            elif command.startswith("explore "):
                concept = command[8:]
                await traverse_graph(workspace, starting_concept=concept, verbose=True)
            elif command == "stats":
                metrics = GraphMetrics(backend)
                stats = await metrics.get_summary_statistics()
                for key, value in stats.items():
                    print(f"  {key}: {value}")
            else:
                print(f"Unknown command: {command}. Type 'help' for available commands.")
                
        except KeyboardInterrupt:
            print("\nUse 'quit' to exit.")
        except Exception as e:
            print(f"Error: {e}")
    
    print("👋 Goodbye!")


async def main():
    """Main application entry point."""
    parser = argparse.ArgumentParser(
        description="GraphWalker - Domain-Agnostic Knowledge Graph Traversal Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        "workspace",
        help="Path to LightRAG workspace directory"
    )
    
    parser.add_argument(
        "--mode", "-m",
        choices=["analyze", "traverse", "concepts", "interactive"],
        default="interactive",
        help="Operation mode (default: interactive)"
    )
    
    parser.add_argument(
        "--strategy", "-s",
        choices=["conceptual_mindmap", "mindmap", "breadth_first", "depth_first", "core_node"],
        default="conceptual_mindmap",
        help="Traversal strategy (default: conceptual_mindmap)"
    )
    
    parser.add_argument(
        "--method",
        choices=["centrality", "frequency", "semantic", "hybrid"],
        default="hybrid",
        help="Core concept extraction method (default: hybrid)"
    )
    
    parser.add_argument(
        "--max-nodes", "-n",
        type=int,
        default=25,
        help="Maximum nodes to visit during traversal (default: 25)"
    )
    
    parser.add_argument(
        "--max-depth", "-d",
        type=int,
        default=3,
        help="Maximum traversal depth (default: 3)"
    )
    
    parser.add_argument(
        "--starting-concept", "-c",
        help="Starting concept for exploration"
    )
    
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Show detailed output"
    )
    
    args = parser.parse_args()
    
    # Validate workspace
    workspace_path = Path(args.workspace)
    if not workspace_path.exists():
        print(f"❌ Workspace directory not found: {args.workspace}")
        return 1
    
    print(f"🚀 Starting GraphWalker with workspace: {args.workspace}")
    
    try:
        if args.mode == "analyze":
            await analyze_graph(args.workspace, args.verbose)
        elif args.mode == "concepts":
            await find_core_concepts(args.workspace, args.method, verbose=args.verbose)
        elif args.mode == "traverse":
            await traverse_graph(
                args.workspace,
                args.strategy,
                args.max_nodes,
                args.max_depth,
                args.starting_concept,
                args.verbose
            )
        elif args.mode == "interactive":
            await interactive_mode(args.workspace)
        
        return 0
        
    except Exception as e:
        print(f"❌ Error: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1


def console_main():
    """Console entry point."""
    return asyncio.run(main())


if __name__ == "__main__":
    sys.exit(console_main())

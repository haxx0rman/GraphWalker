"""
Command-line interface for GraphWalker.

Provides easy access to GraphWalker functionality from the command line.
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from .lightrag_backend import LightRAGBackend
from .multi_graph_traversal import MultiGraphTraversal, GraphScope
from .graph_splitter import GraphSplitter
from .tree_mapper import TreeMapper


def create_parser() -> argparse.ArgumentParser:
    """Create the command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="graphwalker",
        description="Advanced multi-graph knowledge traversal system",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Split a graph by sources
  graphwalker split /path/to/lightrag/workspace --output ./split_graphs

  # Traverse the complete graph
  graphwalker traverse /path/to/lightrag/workspace --scope combined --strategy mindmap

  # Search across all sources
  graphwalker search /path/to/lightrag/workspace --term "option trading" --split-dir ./split_graphs

  # Create tree mapping
  graphwalker tree /path/to/lightrag/workspace --strategy centrality_based --output tree.json
        """
    )
    
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 1.0.0"
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Split command
    split_parser = subparsers.add_parser("split", help="Split graph by source documents")
    split_parser.add_argument("workspace", help="Path to LightRAG workspace directory")
    split_parser.add_argument("--output", "-o", default="./split_graphs", help="Output directory for split graphs")
    split_parser.add_argument("--include-cross-edges", action="store_true", help="Include cross-document edges")
    
    # Traverse command
    traverse_parser = subparsers.add_parser("traverse", help="Traverse graphs")
    traverse_parser.add_argument("workspace", help="Path to LightRAG workspace directory")
    traverse_parser.add_argument("--scope", choices=["combined", "single_source", "cross_document", "all_sources"], 
                                default="combined", help="Traversal scope")
    traverse_parser.add_argument("--strategy", choices=["mindmap", "depth_first", "breadth_first"], 
                                default="mindmap", help="Traversal strategy")
    traverse_parser.add_argument("--sources", nargs="+", help="Specific source names (for single_source scope)")
    traverse_parser.add_argument("--max-depth", type=int, default=3, help="Maximum traversal depth")
    traverse_parser.add_argument("--max-nodes", type=int, default=50, help="Maximum nodes to visit")
    traverse_parser.add_argument("--split-dir", default="./split_graphs", help="Split graphs directory")
    traverse_parser.add_argument("--output", "-o", help="Output file for results (JSON)")
    
    # Search command
    search_parser = subparsers.add_parser("search", help="Search across multiple sources")
    search_parser.add_argument("workspace", help="Path to LightRAG workspace directory")
    search_parser.add_argument("--term", "-t", required=True, help="Search term")
    search_parser.add_argument("--sources", nargs="+", help="Specific source names to search")
    search_parser.add_argument("--split-dir", default="./split_graphs", help="Split graphs directory")
    search_parser.add_argument("--limit", type=int, default=10, help="Maximum results per source")
    search_parser.add_argument("--output", "-o", help="Output file for results (JSON)")
    
    # Tree command
    tree_parser = subparsers.add_parser("tree", help="Create tree mapping from graph")
    tree_parser.add_argument("workspace", help="Path to LightRAG workspace directory")
    tree_parser.add_argument("--strategy", choices=["centrality_based", "random_walk"], 
                            default="centrality_based", help="Tree construction strategy")
    tree_parser.add_argument("--max-depth", type=int, default=5, help="Maximum tree depth")
    tree_parser.add_argument("--max-nodes", type=int, default=1000, help="Maximum nodes in tree")
    tree_parser.add_argument("--output", "-o", required=True, help="Output file for tree (JSON)")
    
    # Stats command
    stats_parser = subparsers.add_parser("stats", help="Get graph statistics")
    stats_parser.add_argument("workspace", help="Path to LightRAG workspace directory")
    stats_parser.add_argument("--split-dir", default="./split_graphs", help="Split graphs directory")
    stats_parser.add_argument("--output", "-o", help="Output file for statistics (JSON)")
    
    return parser


async def cmd_split(args: argparse.Namespace) -> None:
    """Handle the split command."""
    print(f"🔧 Splitting graph from workspace: {args.workspace}")
    
    backend = LightRAGBackend(working_dir=args.workspace)
    splitter = GraphSplitter(backend)
    
    source_graphs = await splitter.split_by_source(
        output_dir=args.output,
        include_cross_source_edges=args.include_cross_edges
    )
    
    print(f"✅ Created {len(source_graphs)} source graphs in {args.output}")
    for source_id, graph in source_graphs.items():
        print(f"   📚 {source_id}: {len(graph.nodes)} nodes, {len(graph.edges)} edges")


async def cmd_traverse(args: argparse.Namespace) -> None:
    """Handle the traverse command."""
    print(f"🚀 Traversing graph with scope: {args.scope}")
    
    backend = LightRAGBackend(working_dir=args.workspace)
    multi_traversal = MultiGraphTraversal(backend, split_graphs_dir=args.split_dir)
    
    # Convert scope string to enum
    scope_map = {
        "combined": GraphScope.COMBINED,
        "single_source": GraphScope.SINGLE_SOURCE,
        "cross_document": GraphScope.CROSS_DOCUMENT,
        "all_sources": GraphScope.ALL_SOURCES
    }
    
    result = await multi_traversal.traverse(
        scope=scope_map[args.scope],
        source_names=args.sources,
        strategy=args.strategy,
        max_depth=args.max_depth,
        max_nodes=args.max_nodes
    )
    
    print(f"✅ Traversal complete: {result.total_nodes} nodes in {result.execution_time:.2f}s")
    
    if args.output:
        output_data = {
            "scope": result.scope.value,
            "source_names": result.source_names,
            "total_nodes": result.total_nodes,
            "total_edges": result.total_edges,
            "execution_time": result.execution_time,
            "metadata": result.metadata
        }
        
        with open(args.output, 'w') as f:
            json.dump(output_data, f, indent=2)
        print(f"📄 Results saved to {args.output}")


async def cmd_search(args: argparse.Namespace) -> None:
    """Handle the search command."""
    print(f"🔍 Searching for '{args.term}' across sources")
    
    backend = LightRAGBackend(working_dir=args.workspace)
    multi_traversal = MultiGraphTraversal(backend, split_graphs_dir=args.split_dir)
    
    results = await multi_traversal.find_nodes_across_sources(
        search_term=args.term,
        source_names=args.sources
    )
    
    total_matches = sum(len(nodes) for nodes in results.values())
    print(f"✅ Found {total_matches} matches across {len(results)} sources")
    
    for source_name, nodes in results.items():
        print(f"   📚 {source_name}: {len(nodes)} matches")
        for node in nodes[:args.limit]:
            print(f"      - {node.name}")
    
    if args.output:
        output_data = {
            "search_term": args.term,
            "total_matches": total_matches,
            "sources": len(results),
            "results": {
                source: [{"id": n.id, "name": n.name, "type": n.node_type.value} for n in nodes[:args.limit]]
                for source, nodes in results.items()
            }
        }
        
        with open(args.output, 'w') as f:
            json.dump(output_data, f, indent=2)
        print(f"📄 Results saved to {args.output}")


async def cmd_tree(args: argparse.Namespace) -> None:
    """Handle the tree command."""
    print(f"🌳 Creating tree mapping with strategy: {args.strategy}")
    
    backend = LightRAGBackend(working_dir=args.workspace)
    tree_mapper = TreeMapper(backend)
    
    # Get topology analysis instead of full tree mapping
    nodes = await backend.get_nodes()
    edges = await backend.get_edges()
    
    topology = await tree_mapper.analyze_topology(nodes, edges)
    
    print(f"✅ Tree analysis complete: {topology.get('total_nodes', 0)} nodes analyzed")
    
    # Create simplified tree data
    tree_data = {
        "strategy": args.strategy,
        "max_depth": args.max_depth,
        "topology_analysis": topology,
        "summary": {
            "total_nodes": topology.get('total_nodes', 0),
            "total_edges": topology.get('total_edges', 0),
            "hub_nodes": len(topology.get('hub_nodes', [])),
            "leaf_nodes": len(topology.get('leaf_nodes', [])),
            "connected_components": topology.get('connected_components', 0)
        }
    }
    
    with open(args.output, 'w') as f:
        json.dump(tree_data, f, indent=2)
    print(f"📄 Tree analysis saved to {args.output}")


async def cmd_stats(args: argparse.Namespace) -> None:
    """Handle the stats command."""
    print(f"📊 Getting statistics from workspace: {args.workspace}")
    
    backend = LightRAGBackend(working_dir=args.workspace)
    multi_traversal = MultiGraphTraversal(backend, split_graphs_dir=args.split_dir)
    
    stats = await multi_traversal.get_source_statistics()
    
    total_nodes = sum(s['total_nodes'] for s in stats.values())
    total_edges = sum(s['total_edges'] for s in stats.values())
    
    print("✅ Statistics summary:")
    print(f"   📈 Total Sources: {len(stats)}")
    print(f"   📈 Total Nodes: {total_nodes:,}")
    print(f"   📈 Total Edges: {total_edges:,}")
    
    for source_name, source_stats in stats.items():
        print(f"   🔸 {source_name}:")
        print(f"      - Nodes: {source_stats['total_nodes']:,}")
        print(f"      - Edges: {source_stats['total_edges']:,}")
        print(f"      - Entities: {source_stats['entity_nodes']:,}")
        print(f"      - Concepts: {source_stats['concept_nodes']:,}")
    
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(stats, f, indent=2)
        print(f"📄 Statistics saved to {args.output}")


def main() -> None:
    """Main CLI entry point."""
    parser = create_parser()
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    # Validate workspace path
    workspace_path = Path(args.workspace)
    if not workspace_path.exists():
        print(f"❌ Error: Workspace directory not found: {args.workspace}")
        sys.exit(1)
    
    # Run the appropriate command
    command_map = {
        "split": cmd_split,
        "traverse": cmd_traverse,
        "search": cmd_search,
        "tree": cmd_tree,
        "stats": cmd_stats
    }
    
    try:
        asyncio.run(command_map[args.command](args))
    except KeyboardInterrupt:
        print("\n⚠️  Operation cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

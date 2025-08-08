#!/usr/bin/env python3
"""
Graph-to-Tree Mapping Demo

This demo showcases GraphWalker's ability to convert knowledge graphs into
hierarchical tree structures based on graph pathways and relationships.
The system analyzes graph connectivity patterns and creates tree representations
that preserve important structural information while providing intuitive navigation.
"""

import asyncio
import sys
import os
import json
import time
from pathlib import Path
from typing import List, Dict, Any, Optional

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# Environment variable configuration
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from graphwalker.core import GraphWalker
from graphwalker.lightrag_backend import LightRAGBackend
from graphwalker.concept_analyzer import ConceptExtractor
from graphwalker.tree_mapper import TreeMapper, TreeNode, PathwayTree

# Tree mapping specific configuration
DEFAULT_MAX_TREE_DEPTH = int(os.getenv('GRAPHWALKER_TREE_MAX_DEPTH', '10'))
DEFAULT_MAX_BRANCHES = int(os.getenv('GRAPHWALKER_TREE_MAX_BRANCHES', '8'))
DEFAULT_MAX_TREES = int(os.getenv('GRAPHWALKER_MAX_TREES', '20'))
DEFAULT_MIN_SUBTREE_SIZE = int(os.getenv('GRAPHWALKER_MIN_SUBTREE_SIZE', '3'))
DEFAULT_MAX_PATHWAY_LENGTH = int(os.getenv('GRAPHWALKER_MAX_PATHWAY_LENGTH', '15'))


class TreeMappingDemo:
    """Demo class for graph-to-tree mapping functionality."""
    
    def __init__(self, lightrag_workspace: str = "./knowledge_graph"):
        """
        Initialize the demo with a LightRAG workspace.
        
        Args:
            lightrag_workspace: Path to the LightRAG workspace directory
        """
        self.workspace = lightrag_workspace
        self.backend = None
        self.walker = None
        self.tree_mapper = None
        
    async def initialize(self):
        """Initialize the LightRAG backend and tree mapping components."""
        print(f"🌳 Initializing Graph-to-Tree Mapper with workspace: {self.workspace}")
        
        # Initialize LightRAG backend
        self.backend = LightRAGBackend(working_dir=self.workspace)
        await self.backend.initialize()
        
        # Initialize GraphWalker
        self.walker = GraphWalker(self.backend)
        
        # Initialize TreeMapper
        self.tree_mapper = TreeMapper(self.backend)
        
        print("✅ Tree Mapper initialized successfully!")
        
    async def analyze_graph_topology(self) -> Dict[str, Any]:
        """
        Analyze the graph topology to identify tree-suitable structures.
        
        Returns:
            Dictionary containing topology analysis results
        """
        print("\n🔍 Analyzing graph topology for tree mapping...")
        
        if not self.backend:
            raise RuntimeError("Backend not initialized. Call initialize() first.")
        
        # Get all nodes and edges
        all_nodes = await self.backend.get_nodes()
        all_edges = await self.backend.get_edges()
        
        print(f"   📊 Graph contains {len(all_nodes)} nodes and {len(all_edges)} edges")
        
        # Analyze connectivity patterns
        topology = await self.tree_mapper.analyze_topology(all_nodes, all_edges)
        
        self._display_topology_analysis(topology)
        return topology
        
    def _display_topology_analysis(self, topology: Dict[str, Any]):
        """Display topology analysis results."""
        print("\n📊 Graph Topology Analysis:")
        print(f"   🌐 Hub Nodes: {len(topology['hub_nodes'])}")
        print(f"   🔗 Bridge Nodes: {len(topology['bridge_nodes'])}")
        print(f"   🍃 Leaf Nodes: {len(topology['leaf_nodes'])}")
        print(f"   🔄 Cycles Detected: {topology['cycle_count']}")
        print(f"   🏝️ Connected Components: {topology['component_count']}")
        
        if topology['hub_nodes']:
            print(f"\n   🌟 Top Hub Nodes:")
            for i, (node_id, degree) in enumerate(topology['hub_nodes'][:10], 1):
                node_name = topology['node_names'].get(node_id, node_id)
                print(f"      {i}. {node_name} (degree: {degree})")
    
    async def create_pathway_trees(
        self, 
        tree_method: str = "hub_based",
        max_trees: Optional[int] = None,
        max_depth: Optional[int] = None
    ) -> List[PathwayTree]:
        """
        Create pathway trees from the graph structure.
        
        Args:
            tree_method: Method for tree creation ("hub_based", "conceptual", "hierarchical")
            max_trees: Maximum number of trees to create
            max_depth: Maximum depth for each tree
            
        Returns:
            List of pathway trees
        """
        print(f"\n🌳 Creating pathway trees using '{tree_method}' method...")
        
        if max_trees is None:
            max_trees = DEFAULT_MAX_TREES
        if max_depth is None:
            max_depth = DEFAULT_MAX_TREE_DEPTH
            
        trees = await self.tree_mapper.create_pathway_trees(
            method=tree_method,
            max_trees=max_trees,
            max_depth=max_depth,
            max_branches=DEFAULT_MAX_BRANCHES
        )
        
        print(f"   ✅ Created {len(trees)} pathway trees")
        
        self._display_pathway_trees(trees)
        return trees
    
    def _display_pathway_trees(self, trees: List[PathwayTree]):
        """Display pathway trees in a formatted way."""
        print(f"\n🌳 Pathway Trees ({len(trees)}):")
        
        for i, tree in enumerate(trees[:10], 1):
            print(f"\n   Tree {i}: {tree.name}")
            print(f"      Root: {tree.root.name}")
            print(f"      Depth: {tree.depth}")
            print(f"      Total Nodes: {tree.total_nodes}")
            print(f"      Branch Factor: {tree.avg_branching_factor:.2f}")
            
            # Show tree structure preview
            if tree.root.children:
                print(f"      Structure Preview:")
                self._display_tree_preview(tree.root, prefix="        ", max_depth=3)
    
    def _display_tree_preview(self, node: TreeNode, prefix: str = "", max_depth: int = 3, current_depth: int = 0):
        """Display a preview of tree structure."""
        if current_depth >= max_depth:
            return
            
        print(f"{prefix}├─ {node.name}")
        
        if node.children and current_depth < max_depth - 1:
            for i, child in enumerate(node.children[:3]):  # Show first 3 children
                is_last = i == len(node.children[:3]) - 1
                child_prefix = prefix + ("    " if is_last else "│   ")
                self._display_tree_preview(child, child_prefix, max_depth, current_depth + 1)
                
            if len(node.children) > 3:
                print(f"{prefix}    ... and {len(node.children) - 3} more")
    
    async def extract_knowledge_pathways(
        self,
        starting_concepts: Optional[List[str]] = None,
        pathway_length: Optional[int] = None
    ) -> Dict[str, List[List[str]]]:
        """
        Extract knowledge pathways from the graph.
        
        Args:
            starting_concepts: List of concept names to start pathways from
            pathway_length: Maximum length of pathways to extract
            
        Returns:
            Dictionary mapping starting concepts to their pathways
        """
        print(f"\n🛤️  Extracting knowledge pathways...")
        
        if pathway_length is None:
            pathway_length = DEFAULT_MAX_PATHWAY_LENGTH
            
        if not starting_concepts:
            # Auto-detect important starting concepts
            extractor = ConceptExtractor(self.backend)
            core_concepts = await extractor.extract_core_concepts(method="hybrid", max_concepts=10)
            starting_concepts = [concept.name for concept in core_concepts[:5]]
            print(f"   🎯 Auto-selected starting concepts: {', '.join(starting_concepts)}")
        
        pathways = await self.tree_mapper.extract_pathways(
            starting_concepts=starting_concepts,
            max_length=pathway_length
        )
        
        self._display_pathways(pathways)
        return pathways
    
    def _display_pathways(self, pathways: Dict[str, List[List[str]]]):
        """Display extracted pathways."""
        print(f"\n🛤️  Knowledge Pathways:")
        
        for concept, concept_pathways in pathways.items():
            print(f"\n   From: {concept}")
            for i, pathway in enumerate(concept_pathways[:5], 1):  # Show first 5 pathways
                pathway_str = " → ".join(pathway)
                print(f"      {i}. {pathway_str}")
            
            if len(concept_pathways) > 5:
                print(f"      ... and {len(concept_pathways) - 5} more pathways")
    
    async def create_hierarchical_view(
        self,
        hierarchy_method: str = "conceptual",
        include_metadata: bool = True
    ) -> Dict[str, Any]:
        """
        Create a hierarchical view of the knowledge graph.
        
        Args:
            hierarchy_method: Method for hierarchy creation
            include_metadata: Whether to include detailed metadata
            
        Returns:
            Hierarchical representation of the graph
        """
        print(f"\n📊 Creating hierarchical view using '{hierarchy_method}' method...")
        
        hierarchy = await self.tree_mapper.create_hierarchy(
            method=hierarchy_method,
            include_metadata=include_metadata
        )
        
        self._display_hierarchy(hierarchy)
        return hierarchy
    
    def _display_hierarchy(self, hierarchy: Dict[str, Any]):
        """Display hierarchical view."""
        print(f"\n📊 Hierarchical View:")
        print(f"   📈 Levels: {hierarchy['levels']}")
        print(f"   🌐 Root Concepts: {len(hierarchy['roots'])}")
        print(f"   📋 Total Categories: {hierarchy['total_categories']}")
        
        if hierarchy['roots']:
            print(f"\n   🌟 Root Level Concepts:")
            for i, root in enumerate(hierarchy['roots'][:10], 1):
                print(f"      {i}. {root['name']} ({root['type']}) - {len(root.get('children', []))} children")
    
    async def export_tree_structures(self, output_file: str = "tree_mapping_analysis.json"):
        """
        Export comprehensive tree mapping analysis.
        
        Args:
            output_file: Output file path
        """
        print(f"\n💾 Exporting tree mapping analysis to {output_file}...")
        
        # Collect all analysis data
        topology = await self.analyze_graph_topology()
        pathway_trees = await self.create_pathway_trees()
        pathways = await self.extract_knowledge_pathways()
        hierarchy = await self.create_hierarchical_view()
        
        # Convert trees to serializable format
        serializable_trees = []
        for tree in pathway_trees:
            tree_data = {
                "name": tree.name,
                "root": tree.root.name,
                "depth": tree.depth,
                "total_nodes": tree.total_nodes,
                "avg_branching_factor": tree.avg_branching_factor,
                "structure": self._serialize_tree_node(tree.root)
            }
            serializable_trees.append(tree_data)
        
        # Compile comprehensive analysis
        analysis = {
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "workspace": self.workspace,
            "topology_analysis": topology,
            "pathway_trees": serializable_trees,
            "knowledge_pathways": pathways,
            "hierarchical_view": hierarchy,
            "configuration": {
                "max_tree_depth": DEFAULT_MAX_TREE_DEPTH,
                "max_branches": DEFAULT_MAX_BRANCHES,
                "max_trees": DEFAULT_MAX_TREES,
                "min_subtree_size": DEFAULT_MIN_SUBTREE_SIZE,
                "max_pathway_length": DEFAULT_MAX_PATHWAY_LENGTH
            }
        }
        
        # Export to JSON
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(analysis, f, indent=2, ensure_ascii=False)
        
        print(f"   ✅ Tree mapping analysis exported successfully!")
        return analysis
    
    def _serialize_tree_node(self, node: TreeNode, max_depth: int = 3, current_depth: int = 0) -> Dict[str, Any]:
        """Serialize tree node for JSON export."""
        if current_depth >= max_depth:
            return {
                "name": node.name,
                "type": node.node_type,
                "children_count": len(node.children),
                "truncated": True
            }
        
        return {
            "name": node.name,
            "type": node.node_type,
            "importance": getattr(node, 'importance', 0.0),
            "properties": getattr(node, 'properties', {}),
            "children": [
                self._serialize_tree_node(child, max_depth, current_depth + 1)
                for child in node.children
            ]
        }
    
    async def interactive_tree_exploration(self):
        """
        Interactive mode for exploring tree structures.
        """
        print("\n🌳 Interactive Tree Exploration Mode")
        print("Commands:")
        print("  'topology' - Analyze graph topology")
        print("  'trees <method>' - Create pathway trees (hub_based, conceptual, hierarchical)")
        print("  'pathways <concept>' - Extract pathways from concept")
        print("  'hierarchy <method>' - Create hierarchical view")
        print("  'export <filename>' - Export tree analysis")
        print("  'help' - Show commands")
        print("  'quit' - Exit")
        
        while True:
            try:
                command = input("\n🌳> ").strip().lower()
                
                if command == "quit":
                    break
                elif command == "help":
                    print("Available commands: topology, trees, pathways, hierarchy, export, quit")
                elif command == "topology":
                    await self.analyze_graph_topology()
                elif command.startswith("trees"):
                    method = command.split()[1] if len(command.split()) > 1 else "hub_based"
                    await self.create_pathway_trees(tree_method=method)
                elif command.startswith("pathways"):
                    concept = command.split()[1] if len(command.split()) > 1 else None
                    concepts = [concept] if concept else None
                    await self.extract_knowledge_pathways(starting_concepts=concepts)
                elif command.startswith("hierarchy"):
                    method = command.split()[1] if len(command.split()) > 1 else "conceptual"
                    await self.create_hierarchical_view(hierarchy_method=method)
                elif command.startswith("export"):
                    filename = command.split()[1] if len(command.split()) > 1 else "tree_analysis.json"
                    await self.export_tree_structures(filename)
                else:
                    print("Unknown command. Type 'help' for available commands.")
                    
            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"Error: {e}")


async def main():
    """Main demo function."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Graph-to-Tree Mapping Demo")
    parser.add_argument("--workspace", "-w", default="./knowledge_graph", 
                       help="Path to LightRAG workspace directory")
    parser.add_argument("--tree-method", "-t", default="hub_based",
                       choices=["hub_based", "conceptual", "hierarchical"],
                       help="Tree creation method")
    parser.add_argument("--max-trees", "-n", type=int, default=DEFAULT_MAX_TREES,
                       help="Maximum number of trees to create")
    parser.add_argument("--max-depth", "-d", type=int, default=DEFAULT_MAX_TREE_DEPTH,
                       help="Maximum tree depth")
    parser.add_argument("--export", "-e", type=str,
                       help="Export tree analysis to JSON file")
    parser.add_argument("--interactive", "-i", action="store_true",
                       help="Start interactive tree exploration mode")
    
    args = parser.parse_args()
    
    # Initialize demo
    demo = TreeMappingDemo(args.workspace)
    
    try:
        await demo.initialize()
        
        # Perform topology analysis
        await demo.analyze_graph_topology()
        
        # Create pathway trees
        await demo.create_pathway_trees(
            tree_method=args.tree_method,
            max_trees=args.max_trees,
            max_depth=args.max_depth
        )
        
        # Extract pathways
        await demo.extract_knowledge_pathways()
        
        # Create hierarchical view
        await demo.create_hierarchical_view()
        
        # Export if requested
        if args.export:
            await demo.export_tree_structures(args.export)
        
        # Interactive mode if requested
        if args.interactive:
            await demo.interactive_tree_exploration()
            
    except Exception as e:
        print(f"❌ Error during tree mapping demo: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n🌳 Tree Mapping Demo completed!")


if __name__ == "__main__":
    asyncio.run(main())

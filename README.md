# GraphWalker - Domain-Agnostic Knowledge Graph Traversal Tool

🚀 **A totally automatic domain-agnostic graph traversing tool for LightRAG knowledge graphs**

GraphWalker is an advanced Python framework that can automatically analyze and traverse any LightRAG knowledge graph using sophisticated mind-map style algorithms. It automatically identifies core concepts, analyzes domain characteristics, and provides intelligent traversal strategies without requiring domain-specific configuration.

## ✨ Key Features

### 🤖 **Fully Automatic & Domain-Agnostic**
- **Zero Configuration**: Just point it at any LightRAG workspace and it works
- **Automatic Domain Detection**: Intelligently identifies the knowledge domain
- **Core Concept Extraction**: Finds the most important concepts using hybrid scoring
- **Adaptive Traversal**: Adjusts exploration strategy based on graph characteristics

### 🧠 **Advanced Analysis Capabilities**
- **Concept Clustering**: Groups related concepts for better understanding
- **Semantic Similarity**: Uses vector embeddings for concept relationships
- **Multi-Method Scoring**: Combines centrality, frequency, and semantic analysis
- **Theme Detection**: Identifies conceptual themes during traversal

### 🗺️ **Mind-Map Style Traversal**
- **Conceptual Mind-Map Strategy**: Priority-based exploration with theme awareness
- **Diversity Promotion**: Ensures broad coverage of the knowledge space
- **Adaptive Depth**: Dynamically adjusts exploration depth based on concept importance
- **Multiple Starting Points**: Can begin from multiple core concepts simultaneously

### 🔧 **Flexible Integration**
- **LightRAG Backend**: Full integration with LightRAG's storage systems
- **Multiple Formats**: Supports Neo4J, PostgreSQL, NetworkX backends
- **Export Capabilities**: Save results in various formats (JSON, GraphML, etc.)
- **Interactive Mode**: Real-time exploration and analysis

## 🚀 Quick Start

### Installation

```bash
# Clone the repository
git clone <repository-url>
cd GraphWalker

# Install dependencies
pip install -e .
```

### Basic Usage

```bash
# Interactive mode - explore your knowledge graph
python main.py /path/to/lightrag/workspace --mode interactive

# Analyze domain characteristics
python main.py /path/to/lightrag/workspace --mode analyze --verbose

# Find core concepts
python main.py /path/to/lightrag/workspace --mode concepts --method hybrid

# Traverse using mind-map strategy
python main.py /path/to/lightrag/workspace --mode traverse --strategy conceptual_mindmap --max-nodes 25
```

### Quick Example

```python
from graphwalker.core import GraphWalker
from graphwalker.lightrag_backend import LightRAGBackend
from graphwalker.concept_analyzer import DomainAnalyzer

# Initialize with your LightRAG workspace
backend = LightRAGBackend(working_dir="/path/to/lightrag/workspace")
await backend.initialize()

# Automatic domain analysis
analyzer = DomainAnalyzer(backend)
domain_profile = await analyzer.analyze_domain()
print(f"Detected domain: {domain_profile.domain_name}")

# Mind-map traversal from core concepts
walker = GraphWalker(backend)
result = await walker.traverse_from_core(
    strategy="conceptual_mindmap",
    max_nodes=25,
    max_depth=3
)

print(f"Explored {result.node_count} concepts across {len(result.metadata.get('themes', []))} themes")
```

## 🧭 Traversal Strategies

### 1. **Conceptual Mind-Map** (Recommended)
- **Purpose**: Mimics human mind-map exploration patterns
- **Features**: Theme-aware, priority-based, diversity promotion
- **Best For**: Comprehensive domain exploration

### 2. **Standard Mind-Map**
- **Purpose**: Traditional mind-map traversal
- **Features**: Centrality-based exploration with breadth preference
- **Best For**: Quick overviews and concept mapping

### 3. **Core Node Strategy**
- **Purpose**: Focus on the most important concepts
- **Features**: High-importance node prioritization
- **Best For**: Finding key domain concepts quickly

### 4. **Breadth-First / Depth-First**
- **Purpose**: Systematic graph exploration
- **Features**: Traditional graph traversal patterns
- **Best For**: Complete graph coverage

## 📊 Analysis Methods

### Core Concept Extraction

| Method | Description | Best For |
|--------|-------------|----------|
| `hybrid` | Combines centrality, frequency, and semantic analysis | Most comprehensive results |
| `centrality` | Based on graph centrality measures | Structurally important concepts |
| `frequency` | Based on occurrence and connection frequency | Commonly referenced concepts |
| `semantic` | Based on vector embedding similarities | Semantically rich concepts |

### Domain Analysis Features

- **Automatic Domain Detection**: Identifies the primary knowledge domain
- **Confidence Scoring**: Provides confidence levels for domain identification
- **Concept Clustering**: Groups related concepts into thematic clusters
- **Vocabulary Analysis**: Analyzes domain-specific terminology patterns

## 🛠️ Advanced Usage

### Custom Analysis Pipeline

```python
from graphwalker.concept_analyzer import ConceptExtractor, ConceptClusterer

# Extract core concepts using multiple methods
extractor = ConceptExtractor(backend)
concepts = await extractor.extract_core_concepts(method="hybrid", max_concepts=20)

# Cluster related concepts
clusterer = ConceptClusterer(backend)
clusters = await clusterer.cluster_concepts(concepts, similarity_threshold=0.3)

# Use clusters for targeted exploration
for cluster in clusters:
    result = await walker.explore_concept_cluster(cluster)
    print(f"Cluster theme: {cluster.theme}, concepts: {len(cluster.concepts)}")
```

### Interactive Exploration

```python
# Start interactive mode programmatically
from graphwalker.interactive import InteractiveExplorer

explorer = InteractiveExplorer(backend)
await explorer.start_session()

# Commands available in interactive mode:
# - analyze: Full domain analysis
# - concepts [method]: Extract core concepts
# - traverse [strategy]: Graph traversal
# - search <query>: Find specific concepts
# - explore <concept>: Explore around a concept
# - stats: Graph statistics
```

### Export and Visualization

```python
# Export traversal results
await result.export_to_file("traversal_result.json", format="json")
await result.export_to_graphml("mind_map.graphml")

# Generate visualization data
vis_data = await result.to_visualization_format()
# Use with your preferred visualization library (D3.js, Cytoscape, etc.)
```

## 🔧 Configuration

### Command Line Options

```bash
python main.py <workspace> [options]

Required:
  workspace              Path to LightRAG workspace directory

Optional:
  --mode, -m            Operation mode: analyze, traverse, concepts, interactive
  --strategy, -s        Traversal strategy: conceptual_mindmap, mindmap, breadth_first, depth_first, core_node
  --method              Concept extraction method: centrality, frequency, semantic, hybrid
  --max-nodes, -n       Maximum nodes to visit (default: 25)
  --max-depth, -d       Maximum traversal depth (default: 3)
  --starting-concept, -c Starting concept for exploration
  --verbose, -v         Show detailed output
```

### Environment Variables

```bash
# Optional: Configure LightRAG settings
export LIGHTRAG_WORKING_DIR="/path/to/workspace"
export LIGHTRAG_LOG_LEVEL="INFO"
```

## 📁 Project Structure

```
GraphWalker/
├── graphwalker/
│   ├── __init__.py              # Package initialization
│   ├── core.py                  # Main GraphWalker class
│   ├── lightrag_backend.py      # LightRAG integration
│   ├── concept_analyzer.py      # Domain analysis & concept extraction
│   ├── traversal.py             # Traversal strategies
│   └── metrics.py               # Graph metrics and statistics
├── main.py                      # Command-line interface
├── examples/
│   ├── domain_agnostic_demo.py  # Comprehensive demonstration
│   ├── example_lightrag_ex.py   # Basic usage example
│   └── full_traversal_demo.py   # Complete traversal example
├── pyproject.toml               # Project configuration
└── README.md                    # This file
```

## 🧪 Examples

### Example 1: Academic Paper Analysis
```bash
# Analyze a knowledge graph built from academic papers
python main.py /data/academic_papers_kg --mode analyze --verbose

# Find core research concepts
python main.py /data/academic_papers_kg --mode concepts --method hybrid

# Explore research themes
python main.py /data/academic_papers_kg --mode traverse --strategy conceptual_mindmap
```

### Example 2: Business Domain Exploration
```bash
# Explore business process knowledge
python main.py /data/business_processes_kg --mode interactive

# Within interactive mode:
# > analyze                    # Identify business domain
# > concepts frequency         # Find common business terms
# > explore "process improvement"  # Deep dive into specific area
```

### Example 3: Technical Documentation
```bash
# Traverse technical documentation graph
python main.py /data/tech_docs_kg --mode traverse \
  --strategy conceptual_mindmap \
  --starting-concept "API documentation" \
  --max-nodes 30 \
  --verbose
```

## 🤝 Contributing

We welcome contributions! Here are some areas where you can help:

- **New Traversal Strategies**: Implement domain-specific or novel traversal algorithms
- **Backend Support**: Add support for additional graph databases
- **Visualization**: Create interactive visualization components
- **Performance**: Optimize algorithms for large knowledge graphs
- **Documentation**: Improve examples and tutorials

## 📜 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- **LightRAG**: For providing the excellent knowledge graph framework
- **NetworkX**: For graph analysis capabilities
- **Contributors**: Everyone who helps improve GraphWalker

## 📞 Support

- **GitHub Issues**: Report bugs and request features
- **Documentation**: Check the `/examples` directory for more usage patterns
- **Community**: Join discussions about knowledge graph traversal

---

**GraphWalker** - Making knowledge graphs accessible through intelligent, automatic exploration 🧠🗺️

*"Tank in any LightRAG knowledge graph and discover its core concepts automatically"*

## Features

- **Core Node Identification**: Automatically identify the most important nodes in your knowledge graph using various centrality measures
- **Mind-Map Style Traversal**: Explore knowledge graphs in an intuitive, mind-map style that follows conceptual relationships
- **Multiple Traversal Strategies**: Choose from depth-first, breadth-first, core-node focused, or mind-map exploration
- **LightRAG Integration**: Seamlessly works with LightRAG knowledge graphs for advanced RAG applications
- **Graph Analytics**: Built-in metrics and analysis tools for understanding graph structure
- **Async Support**: Fully asynchronous API for efficient processing

## Installation

### Using uv (Recommended)

```bash
# Install GraphWalker in development mode
uv pip install -e .

# Or install from PyPI (when available)
uv pip install graphwalker
```

### Using pip

```bash
# Install in development mode
pip install -e .

# Install dependencies
pip install lightrag-hku numpy networkx
```

## Quick Start

### Basic Usage

```python
import asyncio
from graphwalker import GraphWalker, LightRAGBackend

async def main():
    # Initialize LightRAG backend
    backend = LightRAGBackend(working_dir="./my_knowledge_graph")
    await backend.initialize()
    
    # Create GraphWalker instance
    walker = GraphWalker(backend)
    
    # Insert some documents
    documents = [
        "Artificial Intelligence is a field of computer science...",
        "Machine Learning is a subset of AI that focuses on..."
    ]
    await backend.insert_documents(documents)
    
    # Find core nodes in the graph
    core_nodes = await walker.find_core_nodes(
        criteria="centrality", 
        limit=5
    )
    
    # Perform mind-map style traversal
    result = await walker.traverse_from_core(
        strategy="mindmap",
        max_depth=3,
        max_nodes=20
    )
    
    print(f"Visited {len(result.visited_nodes)} nodes")
    print(f"Traversal path: {result.traversal_path}")

asyncio.run(main())
```

### Working with Existing LightRAG Instances

```python
# Use an existing LightRAG workspace
backend = LightRAGBackend(working_dir="./existing_lightrag_workspace")
walker = GraphWalker(backend)

# Search and explore around specific topics
result = await walker.search_and_explore(
    query="machine learning algorithms",
    strategy="mindmap",
    max_depth=2,
    max_nodes=15
)
```

## Core Concepts

### Node Types

GraphWalker recognizes different types of nodes:
- **Entity**: Concrete entities extracted from documents
- **Concept**: Abstract concepts and ideas
- **Relation**: Relationship descriptors

### Traversal Strategies

1. **Mind-Map Strategy**: Explores outward from core concepts, organizing by themes
2. **Depth-First**: Deep exploration following single paths
3. **Breadth-First**: Wide exploration at each level
4. **Core-Node**: Prioritizes high-importance nodes

### Core Node Identification

Core nodes are identified using various criteria:
- **Centrality**: Based on betweenness, closeness, and degree centrality
- **Degree**: Number of connections
- **Combined**: Weighted combination of multiple measures

## API Reference

### GraphWalker

The main class for graph traversal operations.

#### Methods

- `find_core_nodes(criteria, limit, filters)`: Identify core nodes
- `traverse_from_core(strategy, max_depth, max_nodes)`: Start traversal from core nodes
- `explore_around_node(node_id, strategy, max_depth)`: Explore around a specific node
- `search_and_explore(query, strategy, max_depth)`: Search and explore matching nodes

### LightRAGBackend

Backend implementation for LightRAG integration.

#### Methods

- `initialize()`: Initialize the LightRAG connection
- `get_nodes(filters)`: Retrieve nodes from the graph
- `get_edges(node_ids)`: Retrieve edges
- `search_nodes(query, limit)`: Search for nodes
- `insert_documents(documents, file_paths)`: Add new documents

### TraversalResult

Result object containing traversal information.

#### Properties

- `starting_nodes`: Nodes where traversal began
- `visited_nodes`: All nodes visited during traversal
- `edges_traversed`: Edges followed during traversal
- `traversal_path`: Ordered path of traversal
- `metadata`: Additional information about the traversal

## Examples

The repository includes several example scripts:

- `example_basic_usage.py`: Basic GraphWalker operations
- `example_advanced_usage.py`: Advanced features and analysis
- `example_lightrag_ex.py`: LightRAG-specific example
- `example_lightrag_manager.py`: Using the LightRAG manager

### Running Examples

```bash
# Set your OpenAI API key
export OPENAI_API_KEY="your-api-key"

# Run basic example
uv run example_basic_usage.py

# Run advanced example
uv run example_advanced_usage.py
```

## Configuration

### Environment Variables

- `OPENAI_API_KEY`: Required for LightRAG functionality
- `LLM_MODEL`: LLM model to use (default: gpt-4o-mini)
- `EMBEDDING_MODEL`: Embedding model (default: text-embedding-3-large)

### LightRAG Configuration

GraphWalker uses LightRAG's configuration system. You can customize:

- Working directory for storage
- LLM and embedding functions
- Vector storage backend
- Graph storage backend

## Advanced Usage

### Custom Traversal Strategies

```python
from graphwalker.traversal import MindMapStrategy

# Create custom mind-map strategy
custom_strategy = MindMapStrategy(
    branching_factor=4,  # More branches per node
    theme_depth=3        # Deeper theme exploration
)

result = await custom_strategy.traverse(
    backend=backend,
    starting_nodes=core_nodes,
    max_depth=3,
    max_nodes=30
)
```

### Graph Analysis

```python
from graphwalker.metrics import GraphMetrics

metrics = GraphMetrics(backend)

# Get graph statistics
stats = await metrics.get_summary_statistics()
print(f"Graph density: {stats['density']}")
print(f"Node types: {stats['node_type_distribution']}")

# Find clusters
clusters = await metrics.find_clusters(min_cluster_size=3)
print(f"Found {len(clusters)} clusters")
```

### Node Filtering

```python
# Filter by node type
entity_nodes = await backend.get_nodes(
    filters={"node_type": "entity"}
)

# Filter by name content
ai_nodes = await backend.get_nodes(
    filters={"name_contains": "artificial intelligence"}
)
```

## Integration with Existing Projects

GraphWalker is designed to work with existing LightRAG setups:

1. **Point to existing workspace**: Use your existing LightRAG working directory
2. **Leverage existing documents**: Work with already processed knowledge graphs
3. **Extend functionality**: Add graph traversal to existing RAG applications

## Development

### Setup Development Environment

```bash
# Clone the repository
git clone https://github.com/yourusername/graphwalker.git
cd graphwalker

# Install in development mode with dev dependencies
uv pip install -e ".[dev]"

# Install pre-commit hooks
pre-commit install
```

### Running Tests

```bash
# Run tests
pytest

# Run with coverage
pytest --cov=graphwalker
```

### Code Formatting

```bash
# Format code
black graphwalker/
isort graphwalker/

# Type checking
mypy graphwalker/
```

## Requirements

- Python 3.11+
- LightRAG (lightrag-hku)
- NumPy
- NetworkX
- OpenAI API key (for LightRAG functionality)

## License

MIT License - see LICENSE file for details.

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Roadmap

- [ ] Support for additional graph backends (Neo4j, NetworkX)
- [ ] Interactive visualization tools
- [ ] Advanced clustering algorithms
- [ ] Graph comparison utilities
- [ ] Export to various formats (GraphML, JSON, etc.)
- [ ] Integration with other RAG frameworks

## Support

For questions and support:
- Open an issue on GitHub
- Check the examples for common use cases
- Review the LightRAG documentation for backend-specific questions
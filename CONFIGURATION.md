# Environment Configuration

GraphWalker supports extensive configuration through environment variables for optimal performance across different graph sizes.

## Configuration Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `GRAPHWALKER_MAX_CONCEPTS` | 10000 | Maximum core concepts to extract |
| `GRAPHWALKER_MAX_CLUSTERS` | 2000 | Maximum concept clusters to create |
| `GRAPHWALKER_MAX_NODES` | 10000 | Maximum nodes to visit during traversal |
| `GRAPHWALKER_MAX_DEPTH` | 500 | Maximum traversal depth |
| `GRAPHWALKER_CORE_NODE_LIMIT` | 2000 | Maximum core nodes for traversal start |
| `GRAPHWALKER_EXPORT_MAX_CONCEPTS` | 10000 | Maximum concepts for export operations |
| `GRAPHWALKER_EXPORT_MAX_NODES` | 15000 | Maximum nodes for export traversals |
| `GRAPHWALKER_INTERACTIVE_MAX_NODES` | 5000 | Maximum nodes for interactive exploration |
| `GRAPHWALKER_MAX_WORKERS` | 100 | Number of parallel I/O worker threads |
| `GRAPHWALKER_CPU_WORKERS` | 32 | Number of parallel CPU worker threads |
| `GRAPHWALKER_TREE_MAX_DEPTH` | 10 | Maximum depth for tree mapping |
| `GRAPHWALKER_TREE_MAX_BRANCHES` | 8 | Maximum branches per tree node |
| `GRAPHWALKER_MAX_TREES` | 20 | Maximum number of pathway trees to create |
| `GRAPHWALKER_MIN_SUBTREE_SIZE` | 3 | Minimum subtree size for tree mapping |
| `GRAPHWALKER_MAX_PATHWAY_LENGTH` | 15 | Maximum length of knowledge pathways |

## Usage Examples

### Method 1: Environment Variables
```bash
export GRAPHWALKER_MAX_CONCEPTS=50000
export GRAPHWALKER_MAX_NODES=25000
uv run python domain_agnostic_demo.py
```

### Method 2: .env File
1. Copy `.env.example` to `.env`
2. Edit values as needed
3. Run the demo

### Method 3: Command Line
```bash
# Override specific values
uv run python domain_agnostic_demo.py --max-nodes 20000 --max-depth 1000

# Export comprehensive analysis
uv run python domain_agnostic_demo.py --export comprehensive_analysis.json

# Interactive mode with custom limits
GRAPHWALKER_INTERACTIVE_MAX_NODES=10000 uv run python domain_agnostic_demo.py --interactive
```

## Performance Tuning

### Small Graphs (< 1000 nodes)
```bash
export GRAPHWALKER_MAX_CONCEPTS=500
export GRAPHWALKER_MAX_NODES=500
export GRAPHWALKER_MAX_DEPTH=50
```

### Medium Graphs (1000-10000 nodes)
```bash
export GRAPHWALKER_MAX_CONCEPTS=2000
export GRAPHWALKER_MAX_NODES=3000
export GRAPHWALKER_MAX_DEPTH=100
```

### Large Graphs (10000+ nodes) - Default Settings
```bash
export GRAPHWALKER_MAX_CONCEPTS=10000
export GRAPHWALKER_MAX_NODES=10000
export GRAPHWALKER_MAX_DEPTH=500
```

### Massive Graphs (100000+ nodes)
```bash
export GRAPHWALKER_MAX_CONCEPTS=50000
export GRAPHWALKER_MAX_NODES=50000
export GRAPHWALKER_MAX_DEPTH=1000
```

The system now provides 100x increased limits with flexible environment-based configuration for optimal performance across any graph size.

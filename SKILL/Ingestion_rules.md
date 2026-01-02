# Ingestion rules for chunk map generation

## THE 4-LAYER HIERARCHY
Classify each chunk into one of 4 layers using these diagnostic questions:

| Layer | Name | Key Question |
|-------|------|--------------
| 1 | **Backbone** | "Why is it important? How does it relate to the big picture?" |
| 2 | **Concept** | "What is it? How does it happen?" | 
| 3 | **Important Detail** | "Does knowing this help me understand the parent concept?"| 
| 4 | **Arbitrary Detail** | "If not important but required for assessment" |

## MECHANISTIC VALIDATION RULES

After generating chunks, validate the graph structure:

| Rule | Check | Action if Violated |
|------|-------|-------------------|
| **Connected Backbone** | All Backbone (Layer 1) nodes should be connected to each other | Add 'parent_of' or 'enables' links between B nodes |
| **2-4 Outbound** | Each node should have 2-4 child branches | Split or merge to balance |
| **No Single-Node Chains** | Nodes with exactly 1 input and 1 output are weak | Merge with parent or child |
| **>4 Branches** | More than 4 children from one node | Create intermediate grouping chunk |
| **High Input, Low Output** | >2 inputs but <2 outputs | Merge or restructure |

**Priority**: Prioritize chunk maps where the backbone layer forms a fully connected graph (no isolated backbone nodes).
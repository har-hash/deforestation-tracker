"""
Data Structures Package
----------------------
Implements efficient data structures for spatial and temporal indexing
of deforestation incidents.

Includes:
- R-Tree: Spatial indexing for geographic queries
- Interval Tree: Temporal range queries
- Graph: Spread analysis and pattern detection
- Priority Queue: Alert management by severity
- Trie: Hierarchical region search
"""

from .rtree import DeforestationRTree
from .interval_tree import TemporalIndex
from .graph import SpreadGraph
from .priority_queue import AlertPriorityQueue
from .trie import RegionTrie

__all__ = [
    'DeforestationRTree',
    'TemporalIndex',
    'SpreadGraph',
    'AlertPriorityQueue',
    'RegionTrie'
]

__version__ = '1.0.0'
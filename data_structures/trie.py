"""
trie.py
-------
Trie (Prefix Tree) implementation for hierarchical region search.
Enables fast auto-complete and prefix-based searching of geographic regions.
Supports multi-level hierarchy: Country -> State -> District -> Locality
"""

class TrieNode:
    """
    Node in the Trie structure.
    Each node represents a character and stores children + metadata.
    """
    
    def __init__(self, char=''):
        """
        Initialize a Trie node.
        
        Args:
            char (str): Character this node represents
        """
        self.char = char
        self.children = {}  # {char: TrieNode}
        self.is_end_of_word = False
        self.metadata = None  # Store region info when word ends
        self.count = 0  # Number of times this prefix appears


class RegionTrie:
    """
    Trie structure for hierarchical geographic region indexing.
    Supports efficient prefix search and auto-complete functionality.
    """
    
    def __init__(self):
        """Initialize empty Trie with root node."""
        self.root = TrieNode()
        self.total_regions = 0
        print("[INFO] Region Trie initialized")
    
    def insert(self, region_name, metadata=None):
        """
        Insert region name into Trie.
        
        Args:
            region_name (str): Name of region (case-insensitive)
            metadata (dict): Additional region data (coordinates, incidents, etc.)
            
        Returns:
            bool: Success status
        """
        try:
            if not region_name:
                return False
            
            # Normalize to lowercase for case-insensitive search
            region_name = region_name.lower().strip()
            
            node = self.root
            
            # Traverse/create path for each character
            for char in region_name:
                if char not in node.children:
                    node.children[char] = TrieNode(char)
                
                node = node.children[char]
                node.count += 1
            
            # Mark end of region name
            node.is_end_of_word = True
            node.metadata = metadata or {}
            
            self.total_regions += 1
            
            return True
            
        except Exception as e:
            print(f"[ERROR] Failed to insert region: {e}")
            return False
    
    def insert_bulk(self, regions):
        """
        Insert multiple regions efficiently.
        
        Args:
            regions (list): List of region names or (name, metadata) tuples
            
        Returns:
            int: Number of regions inserted
        """
        count = 0
        
        for item in regions:
            if isinstance(item, tuple):
                name, metadata = item
                if self.insert(name, metadata):
                    count += 1
            else:
                if self.insert(item):
                    count += 1
        
        print(f"[INFO] Inserted {count}/{len(regions)} regions")
        return count
    
    def search(self, region_name):
        """
        Search for exact region name.
        
        Args:
            region_name (str): Region name to search
            
        Returns:
            dict: Region metadata or None if not found
        """
        try:
            region_name = region_name.lower().strip()
            node = self.root
            
            # Traverse the trie
            for char in region_name:
                if char not in node.children:
                    return None
                node = node.children[char]
            
            # Check if this is an actual region (not just prefix)
            if node.is_end_of_word:
                return node.metadata
            
            return None
            
        except Exception as e:
            print(f"[ERROR] Search failed: {e}")
            return None
    
    def starts_with(self, prefix):
        """
        Find all regions starting with given prefix.
        
        Args:
            prefix (str): Search prefix
            
        Returns:
            list: List of (region_name, metadata) tuples
        """
        try:
            prefix = prefix.lower().strip()
            node = self.root
            
            # Navigate to prefix node
            for char in prefix:
                if char not in node.children:
                    return []  # Prefix doesn't exist
                node = node.children[char]
            
            # Collect all words with this prefix
            results = []
            self._collect_words(node, prefix, results)
            
            return results
            
        except Exception as e:
            print(f"[ERROR] Prefix search failed: {e}")
            return []
    
    def _collect_words(self, node, current_word, results):
        """
        Recursively collect all complete words from a node.
        
        Args:
            node (TrieNode): Current node
            current_word (str): Word built so far
            results (list): List to append results to
        """
        # If this is end of a word, add it
        if node.is_end_of_word:
            results.append((current_word, node.metadata))
        
        # Recurse on all children
        for char, child_node in node.children.items():
            self._collect_words(child_node, current_word + char, results)
    
    def autocomplete(self, prefix, max_results=10):
        """
        Get autocomplete suggestions for prefix.
        Returns most common/relevant matches first.
        
        Args:
            prefix (str): Search prefix
            max_results (int): Maximum number of suggestions
            
        Returns:
            list: List of suggested region names
        """
        try:
            matches = self.starts_with(prefix)
            
            # Sort by count (frequency) descending
            # In real use, could also sort by incident count or other metrics
            matches.sort(key=lambda x: x[1].get('incident_count', 0) if x[1] else 0, reverse=True)
            
            # Return just the names
            suggestions = [name for name, _ in matches[:max_results]]
            
            return suggestions
            
        except Exception as e:
            print(f"[ERROR] Autocomplete failed: {e}")
            return []
    
    def delete(self, region_name):
        """
        Delete region from Trie.
        
        Args:
            region_name (str): Region to delete
            
        Returns:
            bool: Success status
        """
        try:
            region_name = region_name.lower().strip()
            
            def _delete_helper(node, word, index):
                if index == len(word):
                    # Reached end of word
                    if not node.is_end_of_word:
                        return False  # Word doesn't exist
                    
                    node.is_end_of_word = False
                    node.metadata = None
                    
                    # If node has no children, can be deleted
                    return len(node.children) == 0
                
                char = word[index]
                if char not in node.children:
                    return False  # Word doesn't exist
                
                child = node.children[char]
                should_delete_child = _delete_helper(child, word, index + 1)
                
                if should_delete_child:
                    del node.children[char]
                    # Delete this node if it's not end of another word and has no children
                    return not node.is_end_of_word and len(node.children) == 0
                
                return False
            
            deleted = _delete_helper(self.root, region_name, 0)
            
            if deleted or not self.search(region_name):
                self.total_regions -= 1
                return True
            
            return False
            
        except Exception as e:
            print(f"[ERROR] Delete failed: {e}")
            return False
    
    def insert_hierarchical(self, hierarchy_path, metadata=None):
        """
        Insert region with hierarchical path.
        Example: "Brazil/Amazonas/Manaus"
        
        Args:
            hierarchy_path (str): Path with '/' separator
            metadata (dict): Region metadata
            
        Returns:
            bool: Success status
        """
        try:
            # Split into components
            parts = [p.strip() for p in hierarchy_path.split('/') if p.strip()]
            
            if not parts:
                return False
            
            # Insert each level
            full_path = ""
            for i, part in enumerate(parts):
                if i > 0:
                    full_path += "/"
                full_path += part
                
                # For the final level, add metadata
                if i == len(parts) - 1:
                    self.insert(full_path, metadata)
                else:
                    self.insert(full_path, {'level': i, 'has_children': True})
            
            return True
            
        except Exception as e:
            print(f"[ERROR] Hierarchical insert failed: {e}")
            return False
    
    def search_by_level(self, level_name, level=0):
        """
        Search regions at specific hierarchy level.
        
        Args:
            level_name (str): Name at specific level (e.g., "Brazil")
            level (int): Hierarchy level (0=country, 1=state, etc.)
            
        Returns:
            list: Matching regions with full paths
        """
        try:
            # Get all regions
            all_regions = self.starts_with("")
            
            # Filter by level
            results = []
            for name, metadata in all_regions:
                parts = name.split('/')
                if len(parts) > level and parts[level].lower() == level_name.lower():
                    results.append((name, metadata))
            
            return results
            
        except Exception as e:
            print(f"[ERROR] Level search failed: {e}")
            return []
    
    def get_children(self, parent_path):
        """
        Get all direct children of a region.
        
        Args:
            parent_path (str): Parent region path
            
        Returns:
            list: Child region names
        """
        try:
            parent_path = parent_path.lower().strip()
            
            # Search with parent as prefix + "/"
            prefix = parent_path + "/"
            matches = self.starts_with(prefix)
            
            # Get only direct children (one level down)
            children = []
            for name, metadata in matches:
                # Remove parent prefix
                child_part = name[len(prefix):]
                # Check if it's a direct child (no more '/')
                if '/' not in child_part:
                    children.append(child_part)
            
            return children
            
        except Exception as e:
            print(f"[ERROR] Get children failed: {e}")
            return []
    
    def count_prefix(self, prefix):
        """
        Count how many regions have given prefix.
        
        Args:
            prefix (str): Search prefix
            
        Returns:
            int: Count
        """
        try:
            prefix = prefix.lower().strip()
            node = self.root
            
            for char in prefix:
                if char not in node.children:
                    return 0
                node = node.children[char]
            
            return node.count
            
        except Exception as e:
            print(f"[ERROR] Count prefix failed: {e}")
            return 0
    
    def get_all_regions(self):
        """
        Get all regions in Trie.
        
        Returns:
            list: List of (name, metadata) tuples
        """
        return self.starts_with("")
    
    def update_metadata(self, region_name, new_metadata):
        """
        Update metadata for existing region.
        
        Args:
            region_name (str): Region name
            new_metadata (dict): New metadata to merge
            
        Returns:
            bool: Success status
        """
        try:
            region_name = region_name.lower().strip()
            node = self.root
            
            # Navigate to node
            for char in region_name:
                if char not in node.children:
                    return False
                node = node.children[char]
            
            if not node.is_end_of_word:
                return False
            
            # Update metadata
            if node.metadata is None:
                node.metadata = {}
            
            node.metadata.update(new_metadata)
            
            return True
            
        except Exception as e:
            print(f"[ERROR] Metadata update failed: {e}")
            return False
    
    def clear(self):
        """Clear all data from Trie."""
        self.root = TrieNode()
        self.total_regions = 0
        print("[INFO] Region Trie cleared")
    
    def size(self):
        """Get total number of regions."""
        return self.total_regions
    
    def get_statistics(self):
        """
        Get Trie statistics.
        
        Returns:
            dict: Statistics
        """
        try:
            all_regions = self.get_all_regions()
            
            # Count by hierarchy level
            level_counts = {}
            for name, _ in all_regions:
                level = name.count('/')
                level_counts[level] = level_counts.get(level, 0) + 1
            
            return {
                'total_regions': self.total_regions,
                'hierarchy_levels': len(level_counts),
                'regions_by_level': level_counts,
                'max_depth': max(level_counts.keys()) if level_counts else 0
            }
            
        except Exception as e:
            print(f"[ERROR] Statistics calculation failed: {e}")
            return {}
    
    def export_json(self):
        """
        Export Trie structure as JSON-serializable dict.
        
        Returns:
            dict: Trie structure
        """
        try:
            def _node_to_dict(node):
                data = {
                    'char': node.char,
                    'is_end': node.is_end_of_word,
                    'count': node.count,
                    'children': {}
                }
                
                if node.metadata:
                    data['metadata'] = node.metadata
                
                for char, child in node.children.items():
                    data['children'][char] = _node_to_dict(child)
                
                return data
            
            return _node_to_dict(self.root)
            
        except Exception as e:
            print(f"[ERROR] Export failed: {e}")
            return {}
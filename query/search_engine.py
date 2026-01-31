"""
Search Engine
Cross-workspace search using QMD semantic search and SQLite structured queries.
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

from memory.qmd_store import QMDStore

logger = logging.getLogger(__name__)


class SearchEngine:
    """
    Unified search across all indexed content.
    Combines semantic and keyword search for best results.
    """
    
    def __init__(self):
        self.store = QMDStore()
    
    def search(self, query: str, context: Dict[str, Any] = None, limit: int = 20) -> List[Dict]:
        """
        Perform unified search across all content.
        
        Args:
            query: Search query
            context: Optional context for filtering
            limit: Maximum results
        
        Returns:
            List of search results
        """
        results = []
        
        try:
            # 1. Semantic search
            semantic_results = self.store.semantic_search(query, limit=limit)
            
            # 2. Keyword search as fallback/enhancement
            keyword_results = self.store.search_keyword(query, limit=limit)
            
            # 3. Merge and deduplicate results
            seen_ids = set()
            
            # Add semantic results first (higher relevance)
            for r in semantic_results:
                doc_id = r.get('id')
                if doc_id and doc_id not in seen_ids:
                    seen_ids.add(doc_id)
                    results.append({
                        **r,
                        'search_type': 'semantic',
                        'relevance_score': r.get('score', 0)
                    })
            
            # Add keyword results
            for r in keyword_results:
                doc_id = r.get('id')
                if doc_id and doc_id not in seen_ids:
                    seen_ids.add(doc_id)
                    results.append({
                        **r,
                        'search_type': 'keyword',
                        'relevance_score': 0.5  # Base score for keyword matches
                    })
            
            # 4. Apply context filters if provided
            if context:
                results = self._filter_by_context(results, context)
            
            # 5. Sort by relevance
            results.sort(key=lambda x: x.get('relevance_score', 0), reverse=True)
            
            logger.info(f"Search for '{query[:30]}...' returned {len(results)} results")
            
        except Exception as e:
            logger.error(f"Search error: {e}")
        
        return results[:limit]
    
    def search_by_channel(self, query: str, channel_id: str, limit: int = 20) -> List[Dict]:
        """
        Search within a specific channel.
        
        Args:
            query: Search query
            channel_id: Channel to search
            limit: Maximum results
        
        Returns:
            Filtered search results
        """
        results = self.search(query, limit=limit * 2)  # Get more to filter
        
        # Filter by channel
        filtered = [r for r in results if r.get('channel_id') == channel_id]
        
        return filtered[:limit]
    
    def search_by_user(self, query: str, user_id: str, limit: int = 20) -> List[Dict]:
        """
        Search messages from a specific user.
        
        Args:
            query: Search query
            user_id: User to search
            limit: Maximum results
        
        Returns:
            Filtered search results
        """
        results = self.search(query, limit=limit * 2)
        
        # Filter by user
        filtered = [r for r in results if r.get('user_id') == user_id]
        
        return filtered[:limit]
    
    def search_by_time(self, query: str, start_time: str, end_time: str, limit: int = 20) -> List[Dict]:
        """
        Search within a time range.
        
        Args:
            query: Search query
            start_time: ISO start time
            end_time: ISO end time
            limit: Maximum results
        
        Returns:
            Filtered search results
        """
        results = self.search(query, limit=limit * 2)
        
        # Filter by time
        filtered = []
        for r in results:
            ts = r.get('timestamp')
            if ts and start_time <= ts <= end_time:
                filtered.append(r)
        
        return filtered[:limit]
    
    def search_files(self, query: str, limit: int = 10) -> List[Dict]:
        """
        Search specifically for files.
        
        Args:
            query: Search query
            limit: Maximum results
        
        Returns:
            List of file results
        """
        results = self.search(query, limit=limit * 2)
        
        # Filter for files
        files = [r for r in results if r.get('type') == 'file']
        
        return files[:limit]
    
    def recent_messages(self, channel_id: str = None, hours: int = 24, limit: int = 50) -> List[Dict]:
        """
        Get recent messages.
        
        Args:
            channel_id: Optional channel filter
            hours: Hours to look back
            limit: Maximum results
        
        Returns:
            List of recent messages
        """
        try:
            start_time = (datetime.now() - timedelta(hours=hours)).isoformat()
            end_time = datetime.now().isoformat()
            
            if channel_id:
                return self.store.query_by_channel(channel_id, limit=limit)
            else:
                return self.store.query_by_time_range(start_time, end_time, limit)
                
        except Exception as e:
            logger.error(f"Error getting recent messages: {e}")
            return []
    
    def _filter_by_context(self, results: List[Dict], context: Dict[str, Any]) -> List[Dict]:
        """
        Filter search results based on context.
        
        Args:
            results: Search results
            context: Context dictionary
        
        Returns:
            Filtered results
        """
        filtered = results
        
        # Filter by channel if specified
        channel_id = context.get('channel_id')
        if channel_id:
            # Boost results from same channel
            for r in filtered:
                if r.get('channel_id') == channel_id:
                    r['relevance_score'] = r.get('relevance_score', 0) + 0.2
        
        # Filter by time if specified
        intent = context.get('intent')
        if intent == 'recent':
            # Filter to last 24 hours
            yesterday = (datetime.now() - timedelta(days=1)).isoformat()
            filtered = [r for r in filtered if r.get('timestamp', '') > yesterday]
        
        return filtered
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get search statistics.
        
        Returns:
            Statistics dictionary
        """
        try:
            import sqlite3
            
            conn = sqlite3.connect(self.store.db_path)
            cursor = conn.cursor()
            
            # Message count
            cursor.execute('SELECT COUNT(*) FROM messages')
            message_count = cursor.fetchone()[0]
            
            # File count
            cursor.execute('SELECT COUNT(*) FROM files')
            file_count = cursor.fetchone()[0]
            
            # Channel count
            cursor.execute('SELECT COUNT(DISTINCT channel_id) FROM messages')
            channel_count = cursor.fetchone()[0]
            
            # User count
            cursor.execute('SELECT COUNT(DISTINCT user_id) FROM messages')
            user_count = cursor.fetchone()[0]
            
            # Recent messages (24h)
            yesterday = (datetime.now() - timedelta(days=1)).isoformat()
            cursor.execute('SELECT COUNT(*) FROM messages WHERE timestamp > ?', (yesterday,))
            recent_count = cursor.fetchone()[0]
            
            conn.close()
            
            return {
                'total_messages': message_count,
                'total_files': file_count,
                'channels_monitored': channel_count,
                'active_users': user_count,
                'messages_24h': recent_count
            }
            
        except Exception as e:
            logger.error(f"Error getting stats: {e}")
            return {'error': str(e)}

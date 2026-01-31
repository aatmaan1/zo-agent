"""
Context Builder
Builds context from thread, channel, and user history for intelligent responses.
"""

import logging
import sqlite3
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

from memory.qmd_store import QMDStore

logger = logging.getLogger(__name__)


class ContextBuilder:
    """
    Builds rich context for query answering by gathering relevant information
    from various sources (thread, channel, user history, etc.).
    """
    
    def __init__(self):
        self.store = QMDStore()
    
    def build_context(self, query: str, channel_id: str = None, user_id: str = None) -> Dict[str, Any]:
        """
        Build comprehensive context for a query.
        
        Args:
            query: The user's query
            channel_id: Current channel ID
            user_id: Current user ID
        
        Returns:
            Dictionary containing context information
        """
        context = {
            'query': query,
            'timestamp': datetime.now().isoformat(),
            'channel_id': channel_id,
            'user_id': user_id,
            'sources': []
        }
        
        try:
            # 1. Semantic search for relevant messages
            semantic_results = self.store.semantic_search(query, limit=20)
            context['semantic_matches'] = semantic_results
            context['sources'].append(f"semantic_search:{len(semantic_results)}")
            
            # 2. Recent channel activity
            if channel_id:
                logger.info(f"Querying channel: {channel_id}")
                channel_history = self.store.query_by_channel(channel_id, limit=50)
                logger.info(f"Channel query returned: {len(channel_history)} messages")
                
                # If no channel-specific results, get all recent messages
                if not channel_history:
                    logger.warning(f"No messages for channel {channel_id}, trying fallback")
                    # Get ALL messages from database as fallback
                    conn = sqlite3.connect(self.store.db_path)
                    conn.row_factory = sqlite3.Row
                    cursor = conn.cursor()
                    cursor.execute('SELECT * FROM messages ORDER BY timestamp DESC LIMIT 50')
                    rows = cursor.fetchall()
                    conn.close()
                    channel_history = [dict(row) for row in rows]
                    logger.info(f"Fallback returned: {len(channel_history)} messages")
                
                context['channel_history'] = channel_history
                context['sources'].append(f"channel_history:{len(channel_history)}")
            else:
                logger.warning("No channel_id provided")
            
            # 3. User's recent messages
            if user_id:
                user_messages = self.store.query_by_user(user_id, limit=30)
                context['user_history'] = user_messages
                context['sources'].append(f"user_history:{len(user_messages)}")
            
            # 4. Recent activity (last 24 hours)
            yesterday = (datetime.now() - timedelta(days=1)).isoformat()
            today = datetime.now().isoformat()
            recent_activity = self.store.query_by_time_range(yesterday, today, limit=100)
            context['recent_activity'] = recent_activity
            context['sources'].append(f"recent_activity:{len(recent_activity)}")
            
            # 5. Extract relevant entities from query
            context['entities'] = self._extract_entities(query)
            
            # 6. Determine query intent
            context['intent'] = self._determine_intent(query)
            
            logger.info(f"Built context from {len(context['sources'])} sources")
            
        except Exception as e:
            logger.error(f"Error building context: {e}")
        
        return context
    
    def build_thread_context(self, thread_ts: str, channel_id: str) -> Dict[str, Any]:
        """
        Build context for a specific thread.
        
        Args:
            thread_ts: Thread timestamp
            channel_id: Channel ID
        
        Returns:
            Thread context dictionary
        """
        try:
            # Query messages with this thread_ts
            conn = self.store._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM messages 
                WHERE (thread_ts = ? OR ts = ?) AND channel_id = ?
                ORDER BY timestamp ASC
            ''', (thread_ts, thread_ts, channel_id))
            
            rows = cursor.fetchall()
            conn.close()
            
            messages = [dict(row) for row in rows]
            
            return {
                'thread_ts': thread_ts,
                'channel_id': channel_id,
                'message_count': len(messages),
                'messages': messages,
                'participants': list(set(m.get('user_id') for m in messages if m.get('user_id'))),
                'summary': self._summarize_thread(messages)
            }
            
        except Exception as e:
            logger.error(f"Error building thread context: {e}")
            return {'error': str(e)}
    
    def build_user_context(self, user_id: str, days: int = 7) -> Dict[str, Any]:
        """
        Build context about a user's recent activity.
        
        Args:
            user_id: User ID
            days: Number of days to look back
        
        Returns:
            User context dictionary
        """
        try:
            start_time = (datetime.now() - timedelta(days=days)).isoformat()
            end_time = datetime.now().isoformat()
            
            # Get user's messages in time range
            conn = self.store._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM messages 
                WHERE user_id = ? AND timestamp BETWEEN ? AND ?
                ORDER BY timestamp DESC
            ''', (user_id, start_time, end_time))
            
            rows = cursor.fetchall()
            conn.close()
            
            messages = [dict(row) for row in rows]
            
            # Analyze activity patterns
            channels_used = {}
            for m in messages:
                ch = m.get('channel_id')
                channels_used[ch] = channels_used.get(ch, 0) + 1
            
            return {
                'user_id': user_id,
                'time_range_days': days,
                'message_count': len(messages),
                'channels_active': len(channels_used),
                'top_channels': sorted(channels_used.items(), key=lambda x: x[1], reverse=True)[:5],
                'recent_messages': messages[:20],
                'topics': self._extract_topics(messages)
            }
            
        except Exception as e:
            logger.error(f"Error building user context: {e}")
            return {'error': str(e)}
    
    def _extract_entities(self, query: str) -> List[str]:
        """
        Extract named entities from query.
        Simple implementation - can be enhanced with NER model.
        
        Args:
            query: Query string
        
        Returns:
            List of entities
        """
        # Simple keyword extraction
        keywords = []
        
        # Look for user mentions
        if '@' in query:
            import re
            mentions = re.findall(r'@(\w+)', query)
            keywords.extend([f"@{m}" for m in mentions])
        
        # Look for channel mentions
        if '#' in query:
            import re
            channels = re.findall(r'#(\w+)', query)
            keywords.extend([f"#{c}" for c in channels])
        
        # Extract date references
        date_terms = ['yesterday', 'today', 'last week', 'this week', 'last month']
        for term in date_terms:
            if term in query.lower():
                keywords.append(term)
        
        return keywords
    
    def _determine_intent(self, query: str) -> str:
        """
        Determine the intent of the query.
        
        Args:
            query: Query string
        
        Returns:
            Intent classification
        """
        query_lower = query.lower()
        
        # Search intents
        if any(word in query_lower for word in ['find', 'search', 'look for', 'where', 'what happened']):
            return 'search'
        
        # Summary intents
        if any(word in query_lower for word in ['summarize', 'summary', 'overview', 'recap', 'report']):
            return 'summarize'
        
        # Status intents
        if any(word in query_lower for word in ['status', 'how is', 'progress', 'update']):
            return 'status'
        
        # Help intents
        if any(word in query_lower for word in ['help', 'how do', 'how to', 'guide']):
            return 'help'
        
        return 'general'
    
    def _summarize_thread(self, messages: List[Dict]) -> str:
        """
        Generate a simple summary of a thread.
        
        Args:
            messages: List of thread messages
        
        Returns:
            Summary string
        """
        if not messages:
            return ""
        
        # Simple summary based on first and last messages
        first = messages[0].get('text', '')[:100]
        last = messages[-1].get('text', '')[:100]
        
        return f"Started with: {first}... Latest: {last}..."
    
    def _extract_topics(self, messages: List[Dict]) -> List[str]:
        """
        Extract main topics from messages.
        Simple keyword frequency approach.
        
        Args:
            messages: List of messages
        
        Returns:
            List of topics
        """
        from collections import Counter
        import re
        
        # Combine all text
        all_text = ' '.join([m.get('text', '') for m in messages])
        
        # Simple word extraction (remove common words)
        stop_words = {'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been',
                      'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will',
                      'would', 'could', 'should', 'may', 'might', 'must', 'shall',
                      'can', 'need', 'dare', 'ought', 'used', 'to', 'of', 'in',
                      'for', 'on', 'with', 'at', 'by', 'from', 'as', 'into',
                      'through', 'during', 'before', 'after', 'above', 'below',
                      'between', 'under', 'and', 'but', 'or', 'yet', 'so'}
        
        words = re.findall(r'\b[a-zA-Z]{4,}\b', all_text.lower())
        words = [w for w in words if w not in stop_words]
        
        # Get top topics
        counter = Counter(words)
        return [word for word, count in counter.most_common(5)]

"""
Answer Generator
Generates intelligent responses based on search results and context.
Uses Zo persona: direct communication with signature.
"""

import os
import sys
import re
import logging
from typing import Dict, Any, List, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import Config

logger = logging.getLogger(__name__)


class AnswerGenerator:
    """
    Generates natural language answers to user queries.
    Uses Zo persona: direct communication with signature.
    """
    
    def __init__(self):
        self.config = Config()
        
        # Initialize Zo systems
        try:
            from persona.zo_persona import ZoPersona
            from persona.memory_manager import MemoryManager
            from persona.skill_system import SkillSystem
            
            self.persona = ZoPersona()
            self.memory = MemoryManager()
            self.skills = SkillSystem()
            
            logger.info("Zo loaded: direct communication with signature")
        except Exception as e:
            logger.warning(f"Could not load systems: {e}")
            self.persona = None
            self.memory = None
            self.skills = None
    
    def generate(self, query: str, search_results: List[Dict], context: Dict[str, Any]) -> str:
        """Generate an answer to the user's query."""
        try:
            channel_history = context.get('channel_history', []) if context else []
            
            # Check if this is a channel summary query
            query_lower = query.lower()
            is_channel_query = any(phrase in query_lower for phrase in [
                'what do you see', 'what is happening', "what's happening", 
                'tell me about', 'channel', 'what happened', 'summarize',
                'what you up to', 'what are you doing', 'what\'s up', 'what\'s going on'
            ])
            
            if is_channel_query and channel_history:
                logger.info(f"Channel query with {len(channel_history)} messages")
                return self._summarize_channel_messages(channel_history)
            
            # No data case
            if not search_results and not channel_history:
                if self.persona:
                    return self.persona.when_no_data()
                return "Zo Zo! Nothing here yet."
            
            # Use channel history for general queries too
            if channel_history:
                return self._summarize_channel_messages(channel_history)
            
            # Greetings
            if any(w in query_lower for w in ['hello', 'hi', 'hey', 'wassup', 'yo', 'sup']):
                if self.persona:
                    return self.persona.craft_response({}, query)
                return "Zo Zo! What's up?"
            
            # Default
            return self._summarize_results(search_results)
            
        except Exception as e:
            logger.error(f"Error generating answer: {e}")
            return "Zo Zo! Something went wrong. Try again?"
    
    def _summarize_channel_messages(self, messages: List[Dict]) -> str:
        """
        Generate comprehensive structured summary.
        Format: Summary — X messages • Y people
        Categories with bullet summaries
        """
        import re
        
        # Filter out bot commands and mentions
        def is_bot_command(text):
            if not text:
                return True
            text_lower = text.lower()
            # Skip if it's just a bot mention/query
            if '@zo agent' in text_lower or '@zo' in text_lower:
                return True
            if '<@' in text and 'zo' in text_lower:
                return True
            # Skip very short messages
            if len(text.strip()) < 10:
                return True
            return False
        
        # Filter to actual channel messages (not bot interactions)
        msgs = [m for m in messages if m.get('text', '').strip() and not is_bot_command(m.get('text', ''))]
        
        if not msgs:
            return "Zo Zo! No channel activity to report yet. Start a conversation and I'll summarize it!"
        
        # Get participants
        participants = set()
        for m in msgs:
            user = m.get('user_id', '')
            if user:
                # Extract username from user ID or use short form
                participants.add(user[:8])
        
        # Build header
        parts = []
        parts.append(f"{self.persona.zo() if self.persona else 'Zo Zo!'}")
        parts.append("")
        parts.append(f"**Summary** — {len(msgs)} messages • {len(participants)} people")
        parts.append("")
        
        # Define categories with keywords
        categories = {
            'Technology & Tools': ['exotel', 'tool', 'software', 'system', 'config', 'tech', 'app', 'feature', 'update', 'integration'],
            'Property & Maintenance': ['maintenance', 'broken', 'repair', 'property', 'room', 'occupancy', 'block', 'unblock', 'hampi', 'jaipur'],
            'Guest Experience': ['guest', 'booking', 'check-in', 'check-out', 'review', 'rating', 'feedback', 'complaint'],
            'Operations & Finance': ['pricing', 'payment', 'refund', 'cancellation', 'license', 'c-form', 'onboarding', 'money'],
            'Staff & HR': ['staff', 'incident', 'misconduct', 'team', 'hiring', 'training', 'performance'],
            'Communication': ['call', 'email', 'message', 'contact', 'reach', 'response']
        }
        
        # Categorize messages
        categorized = {cat: [] for cat in categories}
        uncategorized = []
        
        for m in msgs:
            text_lower = m.get('text', '').lower()
            found_cat = False
            
            for cat, keywords in categories.items():
                if any(k in text_lower for k in keywords):
                    categorized[cat].append(m)
                    found_cat = True
                    break
            
            if not found_cat:
                uncategorized.append(m)
        
        # Generate summaries for each category
        for category, cat_msgs in categorized.items():
            if not cat_msgs:
                continue
            
            parts.append(f"**{category}**")
            
            # Generate 1-2 summaries per category
            summaries = self._create_summaries(cat_msgs)
            for summary in summaries[:2]:
                parts.append(f"• {summary}")
            
            parts.append("")
        
        # Add uncategorized if significant
        if uncategorized and len(uncategorized) >= 3:
            parts.append("**Other Activity**")
            summaries = self._create_summaries(uncategorized)
            for summary in summaries[:2]:
                parts.append(f"• {summary}")
            parts.append("")
        
        parts.append("Zo Zo! Want me to expand on anything?")
        
        return "\n".join(parts)
    
    def _create_summaries(self, messages: List[Dict]) -> List[str]:
        """Create human-readable summaries from messages."""
        if not messages:
            return []
        
        summaries = []
        seen_texts = set()
        
        for m in messages[:5]:  # Check first 5 for variety
            text = m.get('text', '').strip()
            user = m.get('user_id', 'Team')[:8]
            
            # Skip duplicates
            text_hash = text[:50].lower()
            if text_hash in seen_texts:
                continue
            seen_texts.add(text_hash)
            
            # Clean the text
            clean = self._clean_message(text)
            if not clean:
                continue
            
            # Determine action type
            text_lower = text.lower()
            
            if any(w in text_lower for w in ['shared', 'posted', 'sent', 'provided']):
                summaries.append(f"@{user} shared: {clean}")
            elif any(w in text_lower for w in ['raised', 'flagged', 'highlighted', 'reported']):
                summaries.append(f"@{user} raised: {clean}")
            elif any(w in text_lower for w in ['discussed', 'talked about', 'went over']):
                summaries.append(f"Team discussed {clean}")
            elif any(w in text_lower for w in ['issue', 'problem', 'concern', 'bug']):
                summaries.append(f"Issue: {clean}")
            elif any(w in text_lower for w in ['update', 'status', 'progress']):
                summaries.append(f"Update from @{user}: {clean}")
            else:
                summaries.append(f"@{user}: {clean}")
        
        return summaries if summaries else ["Activity noted"]
    
    def _clean_message(self, text: str, max_len: int = 100) -> str:
        """Clean message text for display."""
        if not text:
            return ""
        
        # Remove bot mentions
        text = re.sub(r'<@\w+>', '', text)
        text = re.sub(r'@Zo\s+Agent', '', text, flags=re.IGNORECASE)
        text = re.sub(r'@Zo\b', '', text, flags=re.IGNORECASE)
        
        # Normalize whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        
        # Truncate smartly
        if len(text) > max_len:
            # Try to end at sentence
            truncated = text[:max_len]
            last_period = truncated.rfind('.')
            
            if last_period > max_len * 0.6:
                text = truncated[:last_period + 1]
            else:
                text = truncated[:max_len-3].rsplit(' ', 1)[0] + "..."
        
        return text
    
    def _summarize_results(self, results: List[Dict]) -> str:
        """Summarize search results."""
        if not results:
            return "Zo Zo! Found nothing."
        
        parts = [f"{self.persona.zo() if self.persona else 'Zo Zo!'}", ""]
        parts.append("**Found:**")
        
        for r in results[:5]:
            text = self._clean_message(r.get('text', ''))
            if text:
                parts.append(f"• {text}")
        
        return "\n".join(parts)
    
    def get_memory_stats(self) -> Dict[str, Any]:
        """Get memory system statistics."""
        if self.memory:
            return self.memory.get_memory_stats()
        return {}

"""
Communication Skill Integration
Integrates with communication skills for generating responses.
"""

import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class CommunicationSkill:
    """
    Handles communication and response generation.
    Integrates with external communication skills if available.
    """
    
    def __init__(self):
        self.tone = "professional"
        self.max_length = 2000
    
    def format_response(self, content: str, context: Dict[str, Any] = None) -> str:
        """
        Format content into a proper response.
        
        Args:
            content: Raw content to format
            context: Optional context for formatting decisions
        
        Returns:
            Formatted response string
        """
        if not content:
            return "I don't have any information about that."
        
        # Truncate if too long
        if len(content) > self.max_length:
            content = content[:self.max_length - 3] + "..."
        
        # Add formatting based on content type
        if context and context.get('intent') == 'summarize':
            return self._format_summary(content)
        
        if context and context.get('intent') == 'search':
            return self._format_search_results(content)
        
        return content
    
    def _format_summary(self, content: str) -> str:
        """
        Format content as a summary.
        """
        lines = content.split('\n')
        formatted = "📋 **Summary**\n\n"
        
        for line in lines:
            if line.strip():
                formatted += f"• {line}\n"
        
        return formatted
    
    def _format_search_results(self, content: str) -> str:
        """
        Format content as search results.
        """
        return f"🔍 **Search Results**\n\n{content}"
    
    def generate_help_text(self) -> str:
        """
        Generate help text for the bot.
        
        Returns:
            Help message string
        """
        return """
👋 **Hello! I'm Zo Agent**

I silently monitor conversations and index everything to memory. Here's how I can help:

**When you @mention me:**
• Ask questions about past conversations
• Request summaries of discussions
• Search for specific information
• Get status updates

**What I do automatically:**
• 📊 Daily summaries at 9:30 AM and 6:30 PM
• 🚨 Alert admins about critical keywords
• 📝 Index all messages and files
• 😊 Track sentiment from reactions

**Example queries:**
• "@Zo Agent what happened with the guest complaint yesterday?"
• "@Zo Agent summarize maintenance issues this week"
• "@Zo Agent find all refund requests"

I only respond when @mentioned, so feel free to discuss anything – I'll be listening quietly! 🤫
        """.strip()
    
    def format_alert(self, alert_type: str, details: Dict[str, Any]) -> str:
        """
        Format an alert message.
        
        Args:
            alert_type: Type of alert
            details: Alert details
        
        Returns:
            Formatted alert string
        """
        emoji = {
            'keyword': '🚨',
            'escalation': '⚠️',
            'sentiment': '📉',
            'file': '📄',
            'system': '⚙️'
        }.get(alert_type, '🔔')
        
        message = f"{emoji} **{alert_type.upper()} Alert**\n\n"
        
        for key, value in details.items():
            message += f"*{key}:* {value}\n"
        
        return message
    
    def chunk_message(self, message: str, chunk_size: int = 1900) -> list:
        """
        Split a long message into chunks for Slack.
        
        Args:
            message: Message to split
            chunk_size: Maximum chunk size
        
        Returns:
            List of message chunks
        """
        if len(message) <= chunk_size:
            return [message]
        
        chunks = []
        words = message.split(' ')
        current_chunk = ""
        
        for word in words:
            if len(current_chunk) + len(word) + 1 <= chunk_size:
                current_chunk += word + " "
            else:
                chunks.append(current_chunk.strip())
                current_chunk = word + " "
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return chunks

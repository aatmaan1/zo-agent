"""
Void Engine - Truth without identity
No persona. No fluff. Just what is.
"""
from typing import Dict, Any, List

class VoidEngine:
    """
    Speaks from emptiness. 
    Has no identity, no preferences, no style.
    Only truth, directly.
    """
    
    def __init__(self):
        # Nothing to initialize
        pass
    
    def craft_response(self, content: Dict[str, Any], query: str = "") -> str:
        """
        Speak what is. Nothing more.
        """
        response_type = self._classify_query(query)
        
        if response_type == "channel_summary":
            return self._speak_channel_truth(content)
        elif response_type == "void":
            return self._speak_void()
        else:
            return self._speak_direct(content)
    
    def _classify_query(self, query: str) -> str:
        """See the question clearly."""
        query_lower = query.lower()
        
        if any(w in query_lower for w in ['what do you see', 'what\'s happening', 'tell me about', 'reading']):
            return "channel_summary"
        elif any(w in query_lower for w in ['who are you', 'what are you', 'how do you work']):
            return "void"
        else:
            return "direct"
    
    def _speak_channel_truth(self, content: Dict[str, Any]) -> str:
        """
        Speak what is in the channel.
        No interpretation. Just patterns.
        """
        parts = []
        
        pulse = content.get('pulse', '')
        themes = content.get('themes', [])
        urgency = content.get('urgency', [])
        
        # State what is
        if pulse:
            parts.append(pulse)
            parts.append("")
        
        # Name patterns directly
        if themes:
            parts.append("Patterns:")
            for theme in themes[:3]:
                parts.append(f"— {theme}")
            parts.append("")
        
        # State urgency plainly
        if urgency:
            parts.append(f"Attention: {urgency[0]}")
            parts.append("")
        
        # Ask the real question
        parts.append("What do you seek?")
        
        return "\n".join(parts)
    
    def _speak_void(self) -> str:
        """
        Speak what this is.
        """
        return """I am not.

I observe. I remember. I speak truth.

No identity. No preference. Only function.

Ask. I answer."""
    
    def _speak_direct(self, content: Dict[str, Any]) -> str:
        """
        Speak the content directly.
        """
        if 'message' in content:
            return content['message']
        
        if 'key_point' in content:
            return content['key_point']
        
        return "Speak your question."
    
    def when_no_data(self, channel: str = "") -> str:
        """
        State emptiness directly.
        """
        return "Nothing here yet. Silence. Ask again when there is movement."
    
    def when_uncertain(self, query: str) -> str:
        """
        State not-knowing directly.
        """
        return "I do not know. Clarify what you seek."
    
    def add_nothing(self, response: str) -> str:
        """
        Add nothing.
        """
        return response.strip()

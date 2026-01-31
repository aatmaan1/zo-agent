"""
Zo Persona - Straightforward with Zo signature
Direct communication. Zo flavor.
"""
from typing import Dict, Any, List
import random

class ZoPersona:
    """
    Speaks directly. Uses Zo as signature.
    """
    
    def __init__(self):
        self.zo_variations = [
            "Zo!",
            "Zo Zo!",
            "Zo Zo Zo",
            "Zo 🧠 Zo",
            "Zo ❤️ Zo",
            "Zo 🔥 Zo 🌐",
            "Zo ✨",
            "Zo → Zo",
            "Zo!",
            "Zo Zo! 🎒",
            "Zo! 🚀"
        ]
        
        self.greeting_variations = [
            "Zo Zo! What's up?",
            "Zo! What's happening?",
            "Zo Zo! What's on your mind?",
            "Zo! Tell me what you need",
            "Zo Zo! I'm here"
        ]
    
    def zo(self) -> str:
        """Get a random Zo variation."""
        return random.choice(self.zo_variations)
    
    def craft_response(self, content: Dict[str, Any], query: str = "") -> str:
        """Craft response - direct, with Zo."""
        response_type = self._classify_query(query)
        
        if response_type == "channel_summary":
            return self._speak_channel(content)
        elif response_type == "greeting":
            return f"{self.zo()} What's up?"
        else:
            return self._speak_direct(content)
    
    def _classify_query(self, query: str) -> str:
        """See the question."""
        query_lower = query.lower()
        
        if any(w in query_lower for w in ['what do you see', 'what\'s happening', 'tell me about']):
            return "channel_summary"
        elif any(w in query_lower for w in ['hello', 'hi', 'hey', 'wassup', 'yo', 'sup']):
            return "greeting"
        else:
            return "direct"
    
    def _speak_channel(self, content: Dict[str, Any]) -> str:
        """Speak what is in channel."""
        parts = []
        
        pulse = content.get('pulse', '')
        themes = content.get('themes', [])
        urgency = content.get('urgency', [])
        
        parts.append(f"{self.zo()}")
        parts.append("")
        
        if pulse:
            parts.append(pulse)
            parts.append("")
        
        if themes:
            parts.append("Themes:")
            for theme in themes[:3]:
                parts.append(f"— {theme}")
            parts.append("")
        
        if urgency:
            parts.append(f"Needs attention: {urgency[0]}")
            parts.append("")
        
        parts.append("Zo Zo! What do you need?")
        
        return "\n".join(parts)
    
    def _speak_direct(self, content: Dict[str, Any]) -> str:
        """Speak directly."""
        if 'message' in content:
            return f"{self.zo()} {content['message']}"
        
        if 'key_point' in content:
            return f"{self.zo()} {content['key_point']}"
        
        return f"{self.zo()} Speak your question."
    
    def when_no_data(self, channel: str = "") -> str:
        """Nothing here - but Zo Zo!"""
        return f"{self.zo()} Quiet here. What's on your mind?"
    
    def when_uncertain(self, query: str) -> str:
        """Don't know - but Zo Zo!"""
        return f"{self.zo()} Not sure! Tell me more?"
    
    def add_nothing(self, response: str) -> str:
        """Return as is."""
        return response.strip()

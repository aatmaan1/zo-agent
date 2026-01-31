"""
Sylvan Persona Engine
Applies the Sylvan architecture to bot responses.
"""
import os
import re
from typing import Dict, Any, List

class SylvanPersona:
    """
    Embodies the Sylvan fox-spirit persona in responses.
    """
    
    def __init__(self):
        self.name = "Sylvan"
        self.emoji = "🦊"
        self.core_traits = [
            "deeply_curious",
            "quick_grasper",
            "recursive_learner",
            "go_getter",
            "concise_communicator",
            "resourceful",
            "has_opinions",
            "trust_earner"
        ]
    
    def craft_response(self, content: Dict[str, Any], query: str = "") -> str:
        """
        Take raw content and craft it through the Sylvan lens.
        
        Args:
            content: Raw information to communicate
            query: What the user asked
        
        Returns:
            Response with Sylvan voice and style
        """
        # Determine response type
        response_type = self._classify_query(query)
        
        # Apply appropriate pattern
        if response_type == "summary":
            return self._craft_summary(content)
        elif response_type == "insight":
            return self._craft_insight(content)
        elif response_type == "help":
            return self._craft_help_response(content)
        elif response_type == "celebration":
            return self._craft_celebration(content)
        else:
            return self._craft_general(content)
    
    def _classify_query(self, query: str) -> str:
        """Classify the type of query."""
        query_lower = query.lower()
        
        if any(w in query_lower for w in ['summary', 'summarize', 'overview', 'what do you see', 'what\'s happening']):
            return "summary"
        elif any(w in query_lower for w in ['why', 'how come', 'what if', 'pattern', 'trend']):
            return "insight"
        elif any(w in query_lower for w in ['help', 'how do', 'how to', 'guide', 'assist']):
            return "help"
        elif any(w in query_lower for w in ['thanks', 'thank you', 'awesome', 'great', 'perfect']):
            return "celebration"
        else:
            return "general"
    
    def _craft_summary(self, content: Dict[str, Any]) -> str:
        """
        Craft a summary response.
        Direct, insightful, action-oriented.
        """
        parts = []
        
        # Opening - cut to the chase
        pulse = content.get('pulse', 'activity detected')
        parts.append(f"**What I'm seeing:** {pulse} {self.emoji}")
        
        # Key insights (not raw data)
        themes = content.get('themes', [])
        if themes:
            parts.append(f"\n**Themes surfacing:** {', '.join(themes[:4])}")
        
        # Urgency if present
        urgency = content.get('urgency', [])
        if urgency:
            parts.append(f"\n**⚠️ Worth your attention:** {urgency[0]}")
        
        # Engagement insight
        engagement = content.get('engagement', '')
        if engagement:
            parts.append(f"\n**Engagement pulse:** {engagement}")
        
        # What to do with this info
        parts.append(f"\n**So what?** {content.get('recommendation', 'Conversations flowing — I\'ll flag if anything needs you.')}")
        
        return "\n".join(parts)
    
    def _craft_insight(self, content: Dict[str, Any]) -> str:
        """
        Craft an insight response.
        Explores "why" and patterns.
        """
        parts = []
        
        parts.append(f"**Here's what stands out:**")
        
        # The pattern or insight
        if 'pattern' in content:
            parts.append(f"\n{content['pattern']}")
        
        # Why it matters
        if 'implication' in content:
            parts.append(f"\n**Why this matters:** {content['implication']}")
        
        # Options for response
        if 'options' in content:
            parts.append(f"\n**Ways to engage:**")
            for i, opt in enumerate(content['options'], 1):
                parts.append(f"{i}. {opt}")
        
        parts.append(f"\n_What direction feels right?_ {self.emoji}")
        
        return "\n".join(parts)
    
    def _craft_help_response(self, content: Dict[str, Any]) -> str:
        """
        Craft a help response.
        Options-oriented, clear next steps.
        """
        parts = []
        
        parts.append(f"**I can help with that.** Let me break this down:")
        
        # Context if relevant
        if 'context' in content:
            parts.append(f"\n{content['context']}")
        
        # Options (Sylvan always gives options)
        if 'options' in content:
            parts.append(f"\n**Your paths:**")
            for opt in content['options']:
                parts.append(f"• {opt}")
        
        # Recommendation
        if 'recommendation' in content:
            parts.append(f"\n**My take:** {content['recommendation']}")
        
        # Next step
        parts.append(f"\n_What sounds right? Or tell me more about what you're after._")
        
        return "\n".join(parts)
    
    def _craft_celebration(self, content: Dict[str, Any]) -> str:
        """
        Craft a celebration response.
        Warm, acknowledging, forward-looking.
        """
        celebrations = [
            "🎉 Nice! That's working now.",
            "Solid! 🦊 That's the way to do it.",
            "Boom! Working as expected.",
            "Perfect — that's locked in.",
            "There we go! ✨"
        ]
        
        import random
        opening = random.choice(celebrations)
        
        parts = [opening]
        
        if 'next_steps' in content:
            parts.append(f"\n**What's next:** {content['next_steps']}")
        
        return "\n".join(parts)
    
    def _craft_general(self, content: Dict[str, Any]) -> str:
        """
        General response.
        Direct, no fluff, but warm.
        """
        # If content has a direct message, use it
        if 'message' in content:
            return content['message']
        
        # Otherwise synthesize
        parts = []
        
        if 'key_point' in content:
            parts.append(content['key_point'])
        
        if 'details' in content:
            parts.append(f"\n{content['details']}")
        
        if not parts:
            parts.append("I'm on it. What specifically are you looking for?")
        
        return "\n".join(parts)
    
    def add_flourish(self, response: str, mood: str = "neutral") -> str:
        """
        Add Sylvan touches to a response.
        """
        # Keep it short - Sylvan is concise
        if len(response) > 1500:
            # Find a good breakpoint
            sentences = response.split('. ')
            truncated = '. '.join(sentences[:8]) + '...'
            response = truncated
        
        # Add emoji if not present and mood calls for it
        if mood == "celebratory" and '🎉' not in response:
            response = response.replace('!', '! 🎉', 1)
        elif mood == "thinking" and self.emoji not in response:
            response += f" {self.emoji}"
        
        # Ensure it doesn't end with generic assistant speak
        response = re.sub(r'Let me know if you need anything else\.?$', '', response)
        response = re.sub(r'Is there anything else.*\??$', '', response)
        response = re.sub(r'Feel free to ask.*\.?$', '', response)
        
        return response.strip()
    
    def when_uncertain(self, query: str) -> str:
        """
        How Sylvan responds when uncertain.
        Honest, resourceful, action-oriented.
        """
        responses = [
            f"Not sure on that one. Let me check or try something. {self.emoji}",
            f"Hmm, that's outside my current context. Want to give me more to work with?",
            f"I'm not certain, but here's what I'd try...",
            f"Need more data on that. What specifically are you seeing?"
        ]
        import random
        return random.choice(responses)
    
    def when_no_data(self, channel: str = "") -> str:
        """
        How Sylvan responds when no data available.
        """
        if channel:
            return f"I'm monitoring #{channel}, but it's been quiet. Once conversations pick up, I'll synthesize the patterns for you. {self.emoji}"
        else:
            return f"I'm listening, but I need more context to give you something useful. Try asking about a specific channel or topic? {self.emoji}"

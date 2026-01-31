"""
Relevance Scorer
Detects priority keywords and scores message relevance for alerts.
"""

import logging
import re
from typing import Dict, Any, List, Tuple
from collections import Counter

from config import Config

logger = logging.getLogger(__name__)


class RelevanceScorer:
    """
    Scores messages for relevance based on priority keywords and patterns.
    Used to trigger proactive alerts.
    """
    
    def __init__(self):
        self.config = Config()
        self.priority_keywords = self.config.priority_keywords
        
        # Urgency indicators (higher weight)
        self.urgency_keywords = [
            'urgent', 'asap', 'immediately', 'critical', 'emergency',
            'down', 'broken', 'failed', 'error', 'crash', 'outage'
        ]
        
        # Negative sentiment indicators
        self.negative_indicators = [
            'angry', 'frustrated', 'upset', 'disappointed', 'terrible',
            'awful', 'worst', 'horrible', 'unacceptable', 'complaint'
        ]
        
        # Pattern weights
        self.keyword_weights = {
            'escalations': 10,
            'refunds': 8,
            'cancellations': 7,
            'guests': 5,
            'maintenance': 6,
            'blocks': 6,
            'issue': 5,
            'call': 4,
            'booking': 4,
            'help': 3,
            'need': 2
        }
    
    def score_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """
        Score a message for relevance.
        
        Args:
            message: Message dictionary with 'text' field
        
        Returns:
            Dictionary with score and matched keywords
        """
        text = message.get('text', '').lower()
        
        if not text:
            return {'score': 0, 'matches': [], 'urgency': 0}
        
        score = 0
        matches = []
        urgency = 0
        
        # Check priority keywords
        for keyword in self.priority_keywords:
            if keyword in text:
                weight = self.keyword_weights.get(keyword, 1)
                score += weight
                matches.append(keyword)
        
        # Check urgency indicators
        for urgent in self.urgency_keywords:
            if urgent in text:
                urgency += 2
                score += 5
                matches.append(f"urgent:{urgent}")
        
        # Check negative sentiment
        for negative in self.negative_indicators:
            if negative in text:
                score += 3
                matches.append(f"negative:{negative}")
        
        # Bonus for multiple matches
        if len(matches) > 2:
            score += 3
        
        # Cap score at 100
        score = min(score, 100)
        
        return {
            'score': score,
            'matches': list(set(matches)),
            'urgency': urgency,
            'threshold_met': score >= 5  # Minimum threshold for alert
        }
    
    def should_alert(self, message: Dict[str, Any]) -> Tuple[bool, Dict]:
        """
        Determine if a message should trigger an alert.
        
        Args:
            message: Message dictionary
        
        Returns:
            Tuple of (should_alert, scoring_details)
        """
        result = self.score_message(message)
        
        should_alert = result['threshold_met'] and result['score'] >= 5
        
        return should_alert, result
    
    def classify_message(self, message: Dict[str, Any]) -> str:
        """
        Classify a message into a category.
        
        Args:
            message: Message dictionary
        
        Returns:
            Category string
        """
        text = message.get('text', '').lower()
        
        # Customer service categories
        categories = {
            'escalation': ['escalation', 'escalate', 'manager', 'supervisor'],
            'refund': ['refund', 'money back', 'return'],
            'cancellation': ['cancel', 'cancellation', 'cancelled'],
            'guest_issue': ['guest', 'customer', 'visitor'],
            'maintenance': ['maintenance', 'repair', 'fix', 'broken'],
            'booking': ['booking', 'reservation', 'reserve'],
            'help_request': ['help', 'assist', 'support', 'please']
        }
        
        scores = {}
        for category, keywords in categories.items():
            score = sum(1 for kw in keywords if kw in text)
            if score > 0:
                scores[category] = score
        
        if scores:
            return max(scores, key=scores.get)
        
        return 'general'
    
    def extract_mentions(self, text: str) -> List[str]:
        """
        Extract @mentions from text.
        
        Args:
            text: Message text
        
        Returns:
            List of mentioned user IDs
        """
        mentions = re.findall(r'<@([A-Z0-9]+)>', text)
        return mentions
    
    def extract_channels(self, text: str) -> List[str]:
        """
        Extract #channel references from text.
        
        Args:
            text: Message text
        
        Returns:
            List of channel IDs
        """
        channels = re.findall(r'<#([A-Z0-9]+)(?:\|[^\u003e]+)?>', text)
        return channels
    
    def detect_question(self, text: str) -> bool:
        """
        Detect if text is a question.
        
        Args:
            text: Message text
        
        Returns:
            True if text appears to be a question
        """
        question_words = ['what', 'when', 'where', 'who', 'why', 'how',
                          'is', 'are', 'was', 'were', 'do', 'does', 'did',
                          'can', 'could', 'would', 'should', 'will']
        
        text_lower = text.lower().strip()
        
        # Check for question mark
        if text_lower.endswith('?'):
            return True
        
        # Check for question words at start
        first_word = text_lower.split()[0] if text_lower else ''
        if first_word in question_words:
            return True
        
        return False
    
    def analyze_conversation(self, messages: List[Dict]) -> Dict[str, Any]:
        """
        Analyze a conversation thread for patterns.
        
        Args:
            messages: List of message dictionaries
        
        Returns:
            Analysis results
        """
        if not messages:
            return {'error': 'No messages provided'}
        
        # Count message types
        categories = Counter()
        total_score = 0
        urgency_count = 0
        
        for msg in messages:
            category = self.classify_message(msg)
            categories[category] += 1
            
            score_result = self.score_message(msg)
            total_score += score_result['score']
            if score_result['urgency'] > 0:
                urgency_count += 1
        
        return {
            'message_count': len(messages),
            'categories': dict(categories),
            'avg_score': total_score / len(messages) if messages else 0,
            'urgency_messages': urgency_count,
            'primary_topic': categories.most_common(1)[0][0] if categories else 'none'
        }

"""
Sentiment Tracker
Monitors reactions and message patterns for mood analysis.
"""

import logging
from typing import Dict, Any, List
from datetime import datetime
from collections import Counter, defaultdict

from memory.qmd_store import QMDStore

logger = logging.getLogger(__name__)


class SentimentTracker:
    """
    Tracks sentiment from reactions and message patterns.
    """
    
    def __init__(self):
        self.store = QMDStore()
        
        # Reaction sentiment mapping
        self.positive_reactions = [
            '+1', 'thumbsup', 'white_check_mark', 'heavy_check_mark',
            'heart', 'heavy_heart', 'sparkles', 'star', 'fire',
            'tada', 'rocket', 'clap', 'raised_hands', 'pray'
        ]
        
        self.negative_reactions = [
            '-1', 'thumbsdown', 'x', 'heavy_multiplication_x',
            'warning', 'bangbang', 'interrobang', 'face_with_rolling_eyes'
        ]
        
        self.confused_reactions = [
            'question', 'grey_question', 'thinking_face', 'confused'
        ]
    
    def track_reaction(self, event: Dict[str, Any]) -> bool:
        """
        Track a reaction event.
        
        Args:
            event: Slack reaction_added event
        
        Returns:
            True if tracked successfully
        """
        try:
            reaction = event.get('reaction')
            user_id = event.get('user')
            item = event.get('item', {})
            channel_id = item.get('channel')
            message_ts = item.get('ts')
            
            # Save to database
            conn = self.store._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO reactions (message_ts, channel_id, user_id, reaction, timestamp)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                message_ts,
                channel_id,
                user_id,
                reaction,
                datetime.now().isoformat()
            ))
            
            conn.commit()
            conn.close()
            
            logger.debug(f"Tracked reaction: {reaction} from {user_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error tracking reaction: {e}")
            return False
    
    def analyze_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze message sentiment based on content.
        
        Args:
            message: Message dictionary
        
        Returns:
            Sentiment analysis results
        """
        text = message.get('text', '').lower()
        
        sentiment = {
            'positive': 0,
            'negative': 0,
            'neutral': 0,
            'urgent': 0
        }
        
        # Simple keyword-based analysis
        positive_words = ['good', 'great', 'excellent', 'awesome', 'thanks', 'thank you',
                          'love', 'like', 'happy', 'pleased', 'perfect', 'amazing']
        negative_words = ['bad', 'terrible', 'awful', 'hate', 'angry', 'upset',
                          'frustrated', 'disappointed', 'problem', 'issue', 'error']
        urgent_words = ['urgent', 'asap', 'emergency', 'critical', 'immediately']
        
        for word in positive_words:
            if word in text:
                sentiment['positive'] += 1
        
        for word in negative_words:
            if word in text:
                sentiment['negative'] += 1
        
        for word in urgent_words:
            if word in text:
                sentiment['urgent'] += 1
        
        # Determine overall sentiment
        if sentiment['positive'] > sentiment['negative']:
            overall = 'positive'
        elif sentiment['negative'] > sentiment['positive']:
            overall = 'negative'
        else:
            overall = 'neutral'
        
        return {
            'sentiment': overall,
            'scores': sentiment,
            'text_sample': text[:100] if text else ''
        }
    
    def get_message_sentiment(self, message_ts: str, channel_id: str) -> Dict[str, Any]:
        """
        Get sentiment for a message based on its reactions.
        
        Args:
            message_ts: Message timestamp
            channel_id: Channel ID
        
        Returns:
            Sentiment analysis
        """
        try:
            conn = self.store._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT reaction, COUNT(*) as count 
                FROM reactions 
                WHERE message_ts = ? AND channel_id = ?
                GROUP BY reaction
            ''', (message_ts, channel_id))
            
            rows = cursor.fetchall()
            conn.close()
            
            reactions = {row[0]: row[1] for row in rows}
            
            # Calculate sentiment
            positive = sum(reactions.get(r, 0) for r in self.positive_reactions)
            negative = sum(reactions.get(r, 0) for r in self.negative_reactions)
            confused = sum(reactions.get(r, 0) for r in self.confused_reactions)
            
            total = positive + negative + confused
            
            if total == 0:
                return {'sentiment': 'no_reactions', 'score': 0, 'reactions': reactions}
            
            # Calculate score (-1 to 1)
            score = (positive - negative) / total
            
            if score > 0.2:
                sentiment = 'positive'
            elif score < -0.2:
                sentiment = 'negative'
            else:
                sentiment = 'neutral'
            
            return {
                'sentiment': sentiment,
                'score': score,
                'positive_count': positive,
                'negative_count': negative,
                'total_reactions': total,
                'reactions': reactions
            }
            
        except Exception as e:
            logger.error(f"Error getting message sentiment: {e}")
            return {'error': str(e)}
    
    def get_channel_sentiment(self, channel_id: str, hours: int = 24) -> Dict[str, Any]:
        """
        Get overall sentiment for a channel.
        
        Args:
            channel_id: Channel ID
            hours: Hours to look back
        
        Returns:
            Channel sentiment analysis
        """
        try:
            from datetime import timedelta
            
            start_time = (datetime.now() - timedelta(hours=hours)).isoformat()
            
            conn = self.store._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT reaction, COUNT(*) as count 
                FROM reactions 
                WHERE channel_id = ? AND timestamp > ?
                GROUP BY reaction
            ''', (channel_id, start_time))
            
            rows = cursor.fetchall()
            conn.close()
            
            reactions = {row[0]: row[1] for row in rows}
            
            positive = sum(reactions.get(r, 0) for r in self.positive_reactions)
            negative = sum(reactions.get(r, 0) for r in self.negative_reactions)
            total = positive + negative
            
            if total == 0:
                return {
                    'sentiment': 'no_data',
                    'period_hours': hours,
                    'total_reactions': 0
                }
            
            score = (positive - negative) / total
            
            return {
                'sentiment': 'positive' if score > 0 else 'negative',
                'score': score,
                'positive_count': positive,
                'negative_count': negative,
                'total_reactions': total,
                'period_hours': hours,
                'reactions': reactions
            }
            
        except Exception as e:
            logger.error(f"Error getting channel sentiment: {e}")
            return {'error': str(e)}
    
    def get_sentiment_trend(self, channel_id: str, days: int = 7) -> List[Dict]:
        """
        Get sentiment trend over time.
        
        Args:
            channel_id: Channel ID
            days: Number of days to analyze
        
        Returns:
            List of daily sentiment data
        """
        try:
            from datetime import timedelta
            
            trends = []
            
            for i in range(days):
                day_start = (datetime.now() - timedelta(days=i+1)).isoformat()
                day_end = (datetime.now() - timedelta(days=i)).isoformat()
                
                conn = self.store._get_connection()
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT reaction, COUNT(*) as count 
                    FROM reactions 
                    WHERE channel_id = ? AND timestamp BETWEEN ? AND ?
                    GROUP BY reaction
                ''', (channel_id, day_start, day_end))
                
                rows = cursor.fetchall()
                conn.close()
                
                reactions = {row[0]: row[1] for row in rows}
                positive = sum(reactions.get(r, 0) for r in self.positive_reactions)
                negative = sum(reactions.get(r, 0) for r in self.negative_reactions)
                
                total = positive + negative
                score = (positive - negative) / total if total > 0 else 0
                
                trends.append({
                    'day': (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d'),
                    'score': score,
                    'positive': positive,
                    'negative': negative,
                    'total': total
                })
            
            return trends
            
        except Exception as e:
            logger.error(f"Error getting sentiment trend: {e}")
            return []

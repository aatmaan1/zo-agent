"""
Report Builder
Generates various types of reports (daily, weekly, channel-specific).
"""

import logging
from typing import Dict, Any, List
from datetime import datetime, timedelta
from collections import Counter

from memory.qmd_store import QMDStore
from query.search_engine import SearchEngine
from intelligence.sentiment_tracker import SentimentTracker
from intelligence.relevance_scorer import RelevanceScorer

logger = logging.getLogger(__name__)


class ReportBuilder:
    """
    Builds comprehensive reports from indexed data.
    """
    
    def __init__(self):
        self.store = QMDStore()
        self.search = SearchEngine()
        self.sentiment = SentimentTracker()
        self.scorer = RelevanceScorer()
    
    def build_report(self, report_type: str, channel_id: str = None) -> Dict[str, Any]:
        """
        Build a report of the specified type.
        
        Args:
            report_type: Type of report ('daily', 'weekly', 'channel')
            channel_id: Optional channel filter
        
        Returns:
            Report dictionary
        """
        if report_type == 'daily':
            return self.build_daily_report(channel_id)
        elif report_type == 'weekly':
            return self.build_weekly_report(channel_id)
        elif report_type == 'channel':
            return self.build_channel_report(channel_id)
        else:
            return {'error': f'Unknown report type: {report_type}'}
    
    def build_daily_report(self, channel_id: str = None) -> Dict[str, Any]:
        """
        Build a daily activity report.
        """
        # Define time range (last 24 hours)
        end_time = datetime.now()
        start_time = end_time - timedelta(days=1)
        
        return self._build_period_report(
            'Daily',
            start_time.isoformat(),
            end_time.isoformat(),
            channel_id
        )
    
    def build_weekly_report(self, channel_id: str = None) -> Dict[str, Any]:
        """
        Build a weekly activity report.
        """
        end_time = datetime.now()
        start_time = end_time - timedelta(days=7)
        
        return self._build_period_report(
            'Weekly',
            start_time.isoformat(),
            end_time.isoformat(),
            channel_id
        )
    
    def build_channel_report(self, channel_id: str) -> Dict[str, Any]:
        """
        Build a comprehensive channel report.
        """
        if not channel_id:
            return {'error': 'Channel ID required for channel report'}
        
        # Get last 7 days of data
        end_time = datetime.now()
        start_time = end_time - timedelta(days=7)
        
        # Get messages
        messages = self.store.query_by_time_range(
            start_time.isoformat(),
            end_time.isoformat(),
            limit=1000
        )
        
        # Filter by channel
        messages = [m for m in messages if m.get('channel_id') == channel_id]
        
        # Analyze
        analysis = self._analyze_messages(messages)
        
        # Get sentiment
        sentiment = self.sentiment.get_channel_sentiment(channel_id, hours=168)  # 7 days
        
        return {
            'type': 'Channel Report',
            'channel_id': channel_id,
            'period': 'Last 7 days',
            'generated_at': datetime.now().isoformat(),
            'summary': analysis,
            'sentiment': sentiment,
            'message_count': len(messages)
        }
    
    def _build_period_report(self, period_name: str, start_time: str, end_time: str, channel_id: str = None) -> Dict[str, Any]:
        """
        Build a report for a specific time period.
        """
        try:
            # Get messages in time range
            messages = self.store.query_by_time_range(start_time, end_time, limit=2000)
            
            # Filter by channel if specified
            if channel_id:
                messages = [m for m in messages if m.get('channel_id') == channel_id]
            
            # Analyze messages
            analysis = self._analyze_messages(messages)
            
            # Get priority alerts
            alerts = self._find_priority_items(messages)
            
            # Format report
            return {
                'type': f'{period_name} Report',
                'period_start': start_time,
                'period_end': end_time,
                'channel_id': channel_id,
                'generated_at': datetime.now().isoformat(),
                'summary': analysis,
                'priority_items': alerts,
                'message_count': len(messages)
            }
            
        except Exception as e:
            logger.error(f"Error building period report: {e}")
            return {'error': str(e)}
    
    def _analyze_messages(self, messages: List[Dict]) -> Dict[str, Any]:
        """
        Analyze a collection of messages.
        """
        if not messages:
            return {'message': 'No messages in period'}
        
        # Basic stats
        total_messages = len(messages)
        unique_users = len(set(m.get('user_id') for m in messages if m.get('user_id')))
        unique_channels = len(set(m.get('channel_id') for m in messages if m.get('channel_id')))
        
        # Message types
        types = Counter(m.get('type', 'message') for m in messages)
        
        # Top contributors
        user_counts = Counter(m.get('user_id') for m in messages if m.get('user_id'))
        top_contributors = user_counts.most_common(5)
        
        # Top channels
        channel_counts = Counter(m.get('channel_id') for m in messages if m.get('channel_id'))
        top_channels = channel_counts.most_common(5)
        
        # Activity by hour
        hourly_activity = Counter()
        for m in messages:
            ts = m.get('timestamp', '')
            if ts:
                try:
                    hour = datetime.fromisoformat(ts).hour
                    hourly_activity[hour] += 1
                except:
                    pass
        
        peak_hours = hourly_activity.most_common(3)
        
        return {
            'total_messages': total_messages,
            'unique_users': unique_users,
            'unique_channels': unique_channels,
            'message_types': dict(types),
            'top_contributors': top_contributors,
            'top_channels': top_channels,
            'peak_activity_hours': peak_hours
        }
    
    def _find_priority_items(self, messages: List[Dict]) -> List[Dict]:
        """
        Find high-priority items in messages.
        """
        priority_items = []
        
        for msg in messages:
            should_alert, details = self.scorer.should_alert(msg)
            
            if should_alert and details['score'] >= 8:
                priority_items.append({
                    'timestamp': msg.get('timestamp'),
                    'channel_id': msg.get('channel_id'),
                    'user_id': msg.get('user_id'),
                    'text': msg.get('text', '')[:200],
                    'score': details['score'],
                    'matched_keywords': details['matches'],
                    'category': self.scorer.classify_message(msg)
                })
        
        # Sort by score and limit
        priority_items.sort(key=lambda x: x['score'], reverse=True)
        return priority_items[:10]
    
    def format_report_for_slack(self, report: Dict[str, Any]) -> str:
        """
        Format a report as a Slack message.
        
        Args:
            report: Report dictionary
        
        Returns:
            Formatted message string
        """
        report_type = report.get('type', 'Report')
        
        formatted = f"📊 **{report_type}**\n\n"
        
        # Period info
        if 'period_start' in report:
            start = report['period_start'][:10] if report['period_start'] else 'N/A'
            end = report['period_end'][:10] if report['period_end'] else 'N/A'
            formatted += f"Period: {start} to {end}\n\n"
        
        # Summary stats
        summary = report.get('summary', {})
        
        if isinstance(summary, dict):
            if 'total_messages' in summary:
                formatted += f"📨 **Messages:** {summary['total_messages']}\n"
            if 'unique_users' in summary:
                formatted += f"👥 **Active Users:** {summary['unique_users']}\n"
            if 'unique_channels' in summary:
                formatted += f"📢 **Channels:** {summary['unique_channels']}\n"
            
            formatted += "\n"
            
            # Peak activity
            peak_hours = summary.get('peak_activity_hours', [])
            if peak_hours:
                formatted += "⏰ **Peak Activity Hours:**\n"
                for hour, count in peak_hours:
                    formatted += f"  • {hour}:00 - {count} messages\n"
                formatted += "\n"
        
        # Priority items
        priority_items = report.get('priority_items', [])
        if priority_items:
            formatted += "🚨 **Priority Items:**\n"
            for item in priority_items[:5]:
                text = item.get('text', '')[:80]
                if len(item.get('text', '')) > 80:
                    text += "..."
                category = item.get('category', 'general')
                formatted += f"  • [{category.upper()}] {text}\n"
            formatted += "\n"
        
        # Sentiment
        sentiment = report.get('sentiment', {})
        if sentiment and 'sentiment' in sentiment:
            emoji = {'positive': '😊', 'negative': '😟', 'neutral': '😐'}.get(
                sentiment['sentiment'], '😐'
            )
            formatted += f"{emoji} **Sentiment:** {sentiment['sentiment'].title()}\n"
        
        formatted += f"\n_Generated at {datetime.now().strftime('%Y-%m-%d %H:%M')}_"
        
        return formatted

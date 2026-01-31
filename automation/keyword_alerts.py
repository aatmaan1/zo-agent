"""
Zo Agent - Keyword Alerts Module
Proactive DM alerts for critical keywords.
"""
from datetime import datetime, timedelta
from slack_sdk.errors import SlackApiError

class KeywordAlerts:
    """Monitors messages and sends proactive alerts for critical keywords."""
    
    def __init__(self, client, config, memory_indexer):
        self.client = client
        self.config = config
        self.memory_indexer = memory_indexer
        
        # Priority keywords from config
        self.priority_keywords = [
            'escalation', 'escalations',
            'refund', 'refunds',
            'cancellation', 'cancellations',
            'crisis', 'urgent', 'emergency',
            'complaint', 'complaints',
            'safety', 'accident', 'incident'
        ]
        
        # Cooldown tracking (prevent spam)
        self.last_alert = {}
        self.cooldown_minutes = 30
        
    def check_message(self, message_data):
        """
        Check if message contains priority keywords and send alert if needed.
        Returns True if alert was sent.
        """
        text = message_data.get('text', '').lower()
        channel = message_data.get('channel')
        user = message_data.get('user')
        ts = message_data.get('ts')
        
        # Check for priority keywords
        found_keywords = []
        for keyword in self.priority_keywords:
            if keyword in text:
                found_keywords.append(keyword)
                
        if not found_keywords:
            return False
            
        # Check cooldown for this channel
        if self._is_on_cooldown(channel):
            return False
            
        # Send alert
        self._send_alert(message_data, found_keywords)
        return True
        
    def _is_on_cooldown(self, channel):
        """Check if we're in cooldown period for this channel."""
        if channel not in self.last_alert:
            return False
            
        time_since_last = datetime.now() - self.last_alert[channel]
        return time_since_last < timedelta(minutes=self.cooldown_minutes)
        
    def _send_alert(self, message_data, keywords):
        """Send DM alert to @aatmaan."""
        try:
            channel = message_data.get('channel')
            user = message_data.get('user')
            text = message_data.get('text', '')
            
            # Get channel name
            channel_info = self.client.conversations_info(channel=channel)
            channel_name = channel_info['channel']['name']
            
            # Get user name
            user_info = self.client.users_info(user=user)
            user_name = user_info['user']['name']
            
            alert_message = f"""🚨 **Priority Alert - Zo Intelligence**

**Keywords detected:** {', '.join(keywords)}
**Channel:** #{channel_name}
**From:** @{user_name}

**Message:**
> {text[:300]}{'...' if len(text) > 300 else ''}

[View in Slack](https://slack.com/app_redirect?channel={channel}&message_ts={message_data.get('ts')})

_This is an automated alert from your Zo Agent monitoring._ 🦊"""

            # Find @aatmaan's DM
            aatmaan_id = self._get_user_id("@aatmaan")
            if aatmaan_id:
                self.client.chat_postMessage(
                    channel=aatmaan_id,
                    text=alert_message,
                    unfurl_links=False
                )
                
                # Update cooldown
                self.last_alert[channel] = datetime.now()
                print(f"🚨 Alert sent for keywords: {keywords} in #{channel_name}")
                
        except SlackApiError as e:
            print(f"❌ Error sending keyword alert: {e}")
        except Exception as e:
            print(f"❌ Unexpected error in keyword alert: {e}")
            
    def _get_user_id(self, username):
        """Resolve username to user ID."""
        try:
            clean_name = username.lstrip('@')
            result = self.client.users_list()
            for user in result['members']:
                if user.get('name') == clean_name or user.get('profile', {}).get('display_name') == clean_name:
                    return user['id']
            return None
        except Exception as e:
            print(f"⚠️ Error finding user {username}: {e}")
            return None

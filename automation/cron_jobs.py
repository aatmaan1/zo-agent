"""
Zo Agent - Cron Jobs Module
Handles scheduled tasks like daily summaries.
"""
import schedule
import time
import threading
from datetime import datetime
from slack_sdk.errors import SlackApiError

class CronJobs:
    """Manages scheduled tasks for Zo Agent."""
    
    def __init__(self, client, config, query_engine):
        self.client = client
        self.config = config
        self.query_engine = query_engine
        self.running = False
        
    def start_scheduler(self):
        """Start the background scheduler thread."""
        if self.running:
            return
            
        self.running = True
        
        # Schedule daily summaries
        schedule.every().day.at("09:30").do(self.send_morning_summary)
        schedule.every().day.at("18:30").do(self.send_evening_summary)
        
        # Run scheduler in background thread
        scheduler_thread = threading.Thread(target=self._run_scheduler, daemon=True)
        scheduler_thread.start()
        
        print("🕐 Scheduler started - Daily summaries at 9:30 AM and 6:30 PM")
        
    def _run_scheduler(self):
        """Background loop for schedule runner."""
        while self.running:
            schedule.run_pending()
            time.sleep(60)  # Check every minute
            
    def stop_scheduler(self):
        """Stop the scheduler."""
        self.running = False
        
    def start(self):
        """Alias for start_scheduler - for compatibility."""
        return self.start_scheduler()
        
    def send_morning_summary(self):
        """Send morning intelligence digest to @aatmaan."""
        try:
            print(f"📊 Generating morning summary ({datetime.now().strftime('%Y-%m-%d %H:%M')})")
            
            # Generate summary using query engine
            summary = self.query_engine.generate_summary_report(
                period="overnight",
                include_keywords=['escalation', 'urgent', 'crisis', 'refund', 'cancellation'],
                max_items=10
            )
            
            message = f"""🌅 **Good Morning Anuj - Zo Intelligence Digest**

{summary}

_Your Zo Agent monitoring continues..._ 🦊"""

            # Find user's DM channel
            user_id = self._get_user_id("@aatmaan")
            if user_id:
                self.client.chat_postMessage(
                    channel=user_id,
                    text=message,
                    unfurl_links=False
                )
                print("✅ Morning summary sent to @aatmaan")
            else:
                print("⚠️ Could not find user @aatmaan")
                
        except SlackApiError as e:
            print(f"❌ Error sending morning summary: {e}")
        except Exception as e:
            print(f"❌ Unexpected error in morning summary: {e}")
            
    def send_evening_summary(self):
        """Send evening wrap-up to @aatmaan."""
        try:
            print(f"📊 Generating evening summary ({datetime.now().strftime('%Y-%m-%d %H:%M')})")
            
            summary = self.query_engine.generate_summary_report(
                period="today",
                include_keywords=['escalation', 'urgent', 'crisis', 'refund', 'cancellation', 'maintenance', 'guest'],
                max_items=15
            )
            
            message = f"""🌆 **Evening Wrap-Up - Zo Intelligence**

{summary}

_See you tomorrow for more intelligence!_ 🦊"""

            user_id = self._get_user_id("@aatmaan")
            if user_id:
                self.client.chat_postMessage(
                    channel=user_id,
                    text=message,
                    unfurl_links=False
                )
                print("✅ Evening summary sent to @aatmaan")
            else:
                print("⚠️ Could not find user @aatmaan")
                
        except SlackApiError as e:
            print(f"❌ Error sending evening summary: {e}")
        except Exception as e:
            print(f"❌ Unexpected error in evening summary: {e}")
            
    def _get_user_id(self, username):
        """Resolve username to user ID."""
        try:
            # Remove @ if present
            clean_name = username.lstrip('@')
            
            # Search for user
            result = self.client.users_list()
            for user in result['members']:
                if user.get('name') == clean_name or user.get('profile', {}).get('display_name') == clean_name:
                    return user['id']
            return None
        except Exception as e:
            print(f"⚠️ Error finding user {username}: {e}")
            return None

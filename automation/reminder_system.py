"""
Zo Agent - Reminder System Module
Track and manage follow-ups.
"""
import json
import os
from datetime import datetime, timedelta
from slack_sdk.errors import SlackApiError

class ReminderSystem:
    """Manages reminders and follow-ups for Zo Agent."""
    
    def __init__(self, client, config):
        self.client = client
        self.config = config
        self.reminders_file = "./data/reminders.json"
        self.reminders = self._load_reminders()
        
    def _load_reminders(self):
        """Load reminders from file."""
        if os.path.exists(self.reminders_file):
            try:
                with open(self.reminders_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                print(f"⚠️ Error loading reminders: {e}")
                return []
        return []
        
    def _save_reminders(self):
        """Save reminders to file."""
        try:
            os.makedirs(os.path.dirname(self.reminders_file), exist_ok=True)
            with open(self.reminders_file, 'w') as f:
                json.dump(self.reminders, f, indent=2)
        except Exception as e:
            print(f"⚠️ Error saving reminders: {e}")
            
    def add_reminder(self, user_id, text, remind_at, context=None):
        """Add a new reminder."""
        reminder = {
            'id': len(self.reminders) + 1,
            'user_id': user_id,
            'text': text,
            'remind_at': remind_at.isoformat(),
            'context': context,
            'created_at': datetime.now().isoformat(),
            'sent': False
        }
        self.reminders.append(reminder)
        self._save_reminders()
        return reminder['id']
        
    def check_due_reminders(self):
        """Check and send due reminders."""
        now = datetime.now()
        sent_count = 0
        
        for reminder in self.reminders:
            if reminder['sent']:
                continue
                
            remind_at = datetime.fromisoformat(reminder['remind_at'])
            if remind_at <= now:
                self._send_reminder(reminder)
                reminder['sent'] = True
                sent_count += 1
                
        if sent_count > 0:
            self._save_reminders()
            
        return sent_count
        
    def _send_reminder(self, reminder):
        """Send a reminder message."""
        try:
            message = f"""⏰ **Reminder from Zo Agent**

{reminder['text']}

_Context: {reminder.get('context', 'No additional context')}_

_Your digital fox consciousness extension_ 🦊"""

            self.client.chat_postMessage(
                channel=reminder['user_id'],
                text=message
            )
            print(f"⏰ Reminder sent to {reminder['user_id']}")
            
        except SlackApiError as e:
            print(f"❌ Error sending reminder: {e}")
            
    def list_reminders(self, user_id):
        """List pending reminders for a user."""
        user_reminders = [
            r for r in self.reminders 
            if r['user_id'] == user_id and not r['sent']
        ]
        return user_reminders
        
    def clear_reminder(self, reminder_id):
        """Mark a reminder as completed."""
        for reminder in self.reminders:
            if reminder['id'] == reminder_id:
                reminder['sent'] = True
                self._save_reminders()
                return True
        return False

"""
Configuration loader for Zo Agent
Loads settings from environment variables with sensible defaults.
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Config:
    """
    Configuration class for Zo Agent.
    All settings are loaded from environment variables.
    """
    
    # Slack Credentials
    slack_bot_token: str = os.getenv('SLACK_BOT_TOKEN', '')
    slack_signing_secret: str = os.getenv('SLACK_SIGNING_SECRET', '')
    slack_app_token: str = os.getenv('SLACK_APP_TOKEN', '')
    
    # Bot Identity
    bot_user_id: str = os.getenv('BOT_USER_ID', '')
    bot_name: str = os.getenv('BOT_NAME', 'Zo Agent')
    
    # Admin Configuration
    admin_user_id: str = os.getenv('ADMIN_USER_ID', 'U07JNS0NJHP')
    admin_dm_channel: str = os.getenv('ADMIN_DM_CHANNEL', 'D07JNS12345')
    
    # Monitoring Configuration
    monitor_public_channels: bool = os.getenv('MONITOR_PUBLIC_CHANNELS', 'true').lower() == 'true'
    
    @property
    def priority_keywords(self) -> list:
        """
        Get list of priority keywords for alerts.
        """
        keywords = os.getenv(
            'PRIORITY_KEYWORDS',
            'escalations,refunds,cancellations,guests,maintenance,blocks,issue,call,booking,help,need'
        )
        return [k.strip().lower() for k in keywords.split(',') if k.strip()]
    
    # QMD Configuration
    qmd_collection: str = os.getenv('QMD_COLLECTION', 'zo_agent_memory')
    qmd_embedding_model: str = os.getenv(
        'QMD_EMBEDDING_MODEL',
        'sentence-transformers/all-MiniLM-L6-v2'
    )
    
    # LLM Configuration
    openai_api_key: str = os.getenv('OPENAI_API_KEY', '')
    llm_model: str = os.getenv('LLM_MODEL', 'gpt-4o-mini')
    
    # Storage Paths
    database_path: str = os.getenv('DATABASE_PATH', './data/zo_agent.db')
    index_path: str = os.getenv('INDEX_PATH', './data/index')
    
    # Cron Schedule
    morning_summary_time: str = os.getenv('MORNING_SUMMARY_TIME', '09:30')
    evening_summary_time: str = os.getenv('EVENING_SUMMARY_TIME', '18:30')
    
    # Feature Flags
    enable_keyword_alerts: bool = os.getenv('ENABLE_KEYWORD_ALERTS', 'true').lower() == 'true'
    enable_sentiment_tracking: bool = os.getenv('ENABLE_SENTIMENT_TRACKING', 'true').lower() == 'true'
    enable_file_analysis: bool = os.getenv('ENABLE_FILE_ANALYSIS', 'true').lower() == 'true'
    debug_mode: bool = os.getenv('DEBUG_MODE', 'false').lower() == 'true'
    
    def validate(self) -> list:
        """
        Validate configuration and return list of missing required settings.
        """
        missing = []
        
        if not self.slack_bot_token:
            missing.append('SLACK_BOT_TOKEN')
        if not self.slack_signing_secret:
            missing.append('SLACK_SIGNING_SECRET')
        if not self.bot_user_id:
            missing.append('BOT_USER_ID')
        
        return missing
    
    def to_dict(self) -> dict:
        """
        Export configuration as dictionary (for debugging, masks secrets).
        """
        return {
            'bot_name': self.bot_name,
            'admin_user_id': self.admin_user_id,
            'monitor_public_channels': self.monitor_public_channels,
            'priority_keywords': self.priority_keywords,
            'qmd_collection': self.qmd_collection,
            'llm_model': self.llm_model,
            'database_path': self.database_path,
            'morning_summary_time': self.morning_summary_time,
            'evening_summary_time': self.evening_summary_time,
            'enable_keyword_alerts': self.enable_keyword_alerts,
            'enable_sentiment_tracking': self.enable_sentiment_tracking,
            'enable_file_analysis': self.enable_file_analysis,
            'debug_mode': self.debug_mode,
        }


# Global config instance
config = Config()

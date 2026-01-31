"""
Message and File Indexer
Indexes all messages and files to QMD + SQLite storage.
"""

import logging
from datetime import datetime
from typing import Dict, Any, Optional

from memory.qmd_store import QMDStore

logger = logging.getLogger(__name__)


class MessageIndexer:
    """
    Handles indexing of messages and files to the memory system.
    """
    
    def __init__(self):
        self.store = QMDStore()
    
    def index_message(self, message: Dict[str, Any]) -> bool:
        """
        Index a single message to memory.
        
        Args:
            message: Dictionary containing message data
                - channel_id: Channel where message was posted
                - user_id: User who posted the message
                - text: Message content
                - ts: Slack timestamp
                - thread_ts: Thread timestamp (if in thread)
                - timestamp: ISO timestamp
        
        Returns:
            bool: True if indexed successfully
        """
        try:
            # Prepare document for QMD indexing
            doc = {
                'id': f"msg_{message['channel_id']}_{message['ts']}",
                'type': 'message',
                'channel_id': message.get('channel_id'),
                'user_id': message.get('user_id'),
                'text': message.get('text', ''),
                'ts': message.get('ts'),
                'thread_ts': message.get('thread_ts'),
                'timestamp': message.get('timestamp', datetime.now().isoformat()),
                'indexed_at': datetime.now().isoformat()
            }
            
            # Store in QMD for semantic search
            self.store.add_document(doc)
            
            # Store in SQLite for structured queries
            self.store.save_to_sqlite(doc)
            
            logger.debug(f"Indexed message from {message.get('user_id')}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to index message: {e}")
            return False
    
    def index_file(self, file_data: Dict[str, Any]) -> bool:
        """
        Index file metadata and analysis to memory.
        
        Args:
            file_data: Dictionary containing file information
                - file_id: Slack file ID
                - channel_id: Channel where file was shared
                - user_id: User who shared the file
                - filename: Original filename
                - filetype: File extension/type
                - mimetype: MIME type
                - analysis: Analysis results from file_analyzer
                - timestamp: When file was shared
        
        Returns:
            bool: True if indexed successfully
        """
        try:
            # Prepare document for indexing
            doc = {
                'id': f"file_{file_data['file_id']}",
                'type': 'file',
                'file_id': file_data.get('file_id'),
                'channel_id': file_data.get('channel_id'),
                'user_id': file_data.get('user_id'),
                'filename': file_data.get('filename'),
                'filetype': file_data.get('filetype'),
                'mimetype': file_data.get('mimetype'),
                'text': file_data.get('analysis', {}).get('summary', ''),
                'ts': file_data.get('ts'),
                'timestamp': file_data.get('timestamp', datetime.now().isoformat()),
                'indexed_at': datetime.now().isoformat(),
                'metadata': {
                    'analysis': file_data.get('analysis', {})
                }
            }
            
            # Store in QMD
            self.store.add_document(doc)
            
            # Store in SQLite
            self.store.save_to_sqlite(doc)
            
            logger.info(f"Indexed file: {file_data.get('filename')}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to index file: {e}")
            return False
    
    def batch_index(self, messages: list) -> Dict[str, int]:
        """
        Index multiple messages in batch.
        
        Args:
            messages: List of message dictionaries
        
        Returns:
            Dictionary with success and failure counts
        """
        results = {'success': 0, 'failed': 0}
        
        for message in messages:
            if self.index_message(message):
                results['success'] += 1
            else:
                results['failed'] += 1
        
        logger.info(f"Batch indexing complete: {results['success']} success, {results['failed']} failed")
        return results
    
    def get_channel_history(self, channel_id: str, limit: int = 100) -> list:
        """
        Retrieve recent messages from a channel.
        
        Args:
            channel_id: Channel to query
            limit: Maximum number of messages
        
        Returns:
            List of message documents
        """
        return self.store.query_by_channel(channel_id, limit)
    
    def get_user_messages(self, user_id: str, limit: int = 100) -> list:
        """
        Retrieve messages from a specific user.
        
        Args:
            user_id: User to query
            limit: Maximum number of messages
        
        Returns:
            List of message documents
        """
        return self.store.query_by_user(user_id, limit)
    
    def search_by_keyword(self, keyword: str, limit: int = 50) -> list:
        """
        Search messages by keyword (exact match).
        
        Args:
            keyword: Keyword to search for
            limit: Maximum results
        
        Returns:
            List of matching messages
        """
        return self.store.search_keyword(keyword, limit)

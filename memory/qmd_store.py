"""
QMD + SQLite Hybrid Storage
Combines semantic search (QMD) with structured queries (SQLite).
"""

import os
import json
import logging
import sqlite3
from datetime import datetime
from typing import Dict, Any, List, Optional
from pathlib import Path

# Try to import QMD, fall back to basic implementation
try:
    import qmd
    QMD_AVAILABLE = True
except ImportError:
    QMD_AVAILABLE = False
    logging.warning("QMD not available, using fallback storage")

logger = logging.getLogger(__name__)


class QMDStore:
    """
    Hybrid storage using QMD for semantic search and SQLite for structured queries.
    """
    
    def __init__(self, db_path: str = None, index_path: str = None):
        self.db_path = db_path or os.getenv('DATABASE_PATH', './data/zo_agent.db')
        self.index_path = index_path or os.getenv('INDEX_PATH', './data/index')
        
        # Ensure directories exist
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        Path(self.index_path).mkdir(parents=True, exist_ok=True)
        
        # Initialize QMD if available
        self.qmd_collection = None
        if QMD_AVAILABLE:
            try:
                self.qmd_collection = qmd.Collection(
                    name=os.getenv('QMD_COLLECTION', 'zo_agent_memory'),
                    path=self.index_path
                )
            except Exception as e:
                logger.error(f"Failed to initialize QMD: {e}")
    
    def initialize(self):
        """
        Initialize database tables.
        """
        self._init_sqlite()
        logger.info("QMD Store initialized")
    
    def _init_sqlite(self):
        """
        Create SQLite tables if they don't exist.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Messages table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                type TEXT,
                channel_id TEXT,
                user_id TEXT,
                text TEXT,
                ts TEXT,
                thread_ts TEXT,
                timestamp TEXT,
                indexed_at TEXT,
                metadata TEXT
            )
        ''')
        
        # Create indexes
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_channel ON messages(channel_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_user ON messages(user_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_timestamp ON messages(timestamp)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_type ON messages(type)')
        
        # Files table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS files (
                id TEXT PRIMARY KEY,
                file_id TEXT,
                channel_id TEXT,
                user_id TEXT,
                filename TEXT,
                filetype TEXT,
                mimetype TEXT,
                text TEXT,
                ts TEXT,
                timestamp TEXT,
                indexed_at TEXT,
                metadata TEXT
            )
        ''')
        
        # Reactions table for sentiment tracking
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS reactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message_ts TEXT,
                channel_id TEXT,
                user_id TEXT,
                reaction TEXT,
                timestamp TEXT
            )
        ''')
        
        # Alerts table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alert_type TEXT,
                channel_id TEXT,
                user_id TEXT,
                message TEXT,
                keyword TEXT,
                ts TEXT,
                timestamp TEXT,
                sent BOOLEAN DEFAULT FALSE
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def add_document(self, doc: Dict[str, Any]) -> bool:
        """
        Add document to QMD for semantic search.
        
        Args:
            doc: Document dictionary with 'id' and 'text' fields
        
        Returns:
            bool: True if added successfully
        """
        if not QMD_AVAILABLE or not self.qmd_collection:
            logger.debug("QMD not available, skipping semantic indexing")
            return False
        
        try:
            self.qmd_collection.add(
                id=doc['id'],
                text=doc.get('text', ''),
                metadata={k: v for k, v in doc.items() if k != 'text'}
            )
            return True
        except Exception as e:
            logger.error(f"Failed to add to QMD: {e}")
            return False
    
    def save_to_sqlite(self, doc: Dict[str, Any]) -> bool:
        """
        Save document to SQLite for structured queries.
        
        Args:
            doc: Document dictionary
        
        Returns:
            bool: True if saved successfully
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Determine table based on type
            table = doc.get('type', 'message') + 's'
            
            # Prepare columns and values (don't mutate original)
            metadata = doc.get('metadata', {})
            doc_copy = doc.copy()
            doc_copy['metadata'] = json.dumps(metadata) if metadata else None
            
            columns = list(doc_copy.keys())
            placeholders = ', '.join(['?' for _ in columns])
            values = [doc_copy.get(col) for col in columns]
            
            # Insert or replace
            sql = f"INSERT OR REPLACE INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"
            cursor.execute(sql, values)
            
            conn.commit()
            conn.close()
            return True
            
        except Exception as e:
            logger.error(f"Failed to save to SQLite: {e}")
            return False
    
    def semantic_search(self, query: str, limit: int = 10) -> List[Dict]:
        """
        Search using semantic similarity (QMD).
        
        Args:
            query: Search query
            limit: Maximum results
        
        Returns:
            List of matching documents
        """
        if not QMD_AVAILABLE or not self.qmd_collection:
            logger.warning("QMD not available, falling back to keyword search")
            return self.search_keyword(query, limit)
        
        try:
            results = self.qmd_collection.search(query, top_k=limit)
            return [
                {
                    'id': r.id,
                    'text': r.text,
                    'score': r.score,
                    'metadata': r.metadata
                }
                for r in results
            ]
        except Exception as e:
            logger.error(f"Semantic search failed: {e}")
            return []
    
    def search_keyword(self, keyword: str, limit: int = 50) -> List[Dict]:
        """
        Search by keyword (LIKE query in SQLite).
        
        Args:
            keyword: Keyword to search
            limit: Maximum results
        
        Returns:
            List of matching documents
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM messages 
                WHERE text LIKE ? 
                ORDER BY timestamp DESC 
                LIMIT ?
            ''', (f'%{keyword}%', limit))
            
            rows = cursor.fetchall()
            conn.close()
            
            return [dict(row) for row in rows]
            
        except Exception as e:
            logger.error(f"Keyword search failed: {e}")
            return []
    
    def query_by_channel(self, channel_id: str, limit: int = 100) -> List[Dict]:
        """
        Query messages by channel.
        
        Args:
            channel_id: Channel ID
            limit: Maximum results
        
        Returns:
            List of messages
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM messages 
                WHERE channel_id = ? 
                ORDER BY timestamp DESC 
                LIMIT ?
            ''', (channel_id, limit))
            
            rows = cursor.fetchall()
            conn.close()
            
            return [dict(row) for row in rows]
            
        except Exception as e:
            logger.error(f"Channel query failed: {e}")
            return []
    
    def query_by_user(self, user_id: str, limit: int = 100) -> List[Dict]:
        """
        Query messages by user.
        
        Args:
            user_id: User ID
            limit: Maximum results
        
        Returns:
            List of messages
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM messages 
                WHERE user_id = ? 
                ORDER BY timestamp DESC 
                LIMIT ?
            ''', (user_id, limit))
            
            rows = cursor.fetchall()
            conn.close()
            
            return [dict(row) for row in rows]
            
        except Exception as e:
            logger.error(f"User query failed: {e}")
            return []
    
    def query_by_time_range(self, start_time: str, end_time: str, limit: int = 1000) -> List[Dict]:
        """
        Query messages within a time range.
        
        Args:
            start_time: ISO format start time
            end_time: ISO format end time
            limit: Maximum results
        
        Returns:
            List of messages
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM messages 
                WHERE timestamp BETWEEN ? AND ? 
                ORDER BY timestamp DESC 
                LIMIT ?
            ''', (start_time, end_time, limit))
            
            rows = cursor.fetchall()
            conn.close()
            
            return [dict(row) for row in rows]
            
        except Exception as e:
            logger.error(f"Time range query failed: {e}")
            return []
    
    def save_alert(self, alert: Dict[str, Any]) -> bool:
        """
        Save an alert to the database.
        
        Args:
            alert: Alert dictionary
        
        Returns:
            bool: True if saved successfully
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO alerts (alert_type, channel_id, user_id, message, keyword, ts, timestamp, sent)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                alert.get('alert_type'),
                alert.get('channel_id'),
                alert.get('user_id'),
                alert.get('message'),
                alert.get('keyword'),
                alert.get('ts'),
                alert.get('timestamp', datetime.now().isoformat()),
                alert.get('sent', False)
            ))
            
            conn.commit()
            conn.close()
            return True
            
        except Exception as e:
            logger.error(f"Failed to save alert: {e}")
            return False
    
    def get_pending_alerts(self, limit: int = 100) -> List[Dict]:
        """
        Get alerts that haven't been sent yet.
        
        Args:
            limit: Maximum results
        
        Returns:
            List of pending alerts
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM alerts 
                WHERE sent = FALSE 
                ORDER BY timestamp DESC 
                LIMIT ?
            ''', (limit,))
            
            rows = cursor.fetchall()
            conn.close()
            
            return [dict(row) for row in rows]
            
        except Exception as e:
            logger.error(f"Failed to get pending alerts: {e}")
            return []
    
    def mark_alert_sent(self, alert_id: int) -> bool:
        """
        Mark an alert as sent.
        
        Args:
            alert_id: Alert ID
        
        Returns:
            bool: True if updated successfully
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('UPDATE alerts SET sent = TRUE WHERE id = ?', (alert_id,))
            
            conn.commit()
            conn.close()
            return True
            
        except Exception as e:
            logger.error(f"Failed to mark alert sent: {e}")
            return False


# Helper function for initialization
def init_db():
    """
    Initialize the database (convenience function).
    """
    store = QMDStore()
    store.initialize()
    print("Database initialized successfully!")

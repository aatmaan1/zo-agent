"""
Memory Manager - Implements Sylvan's full memory architecture
"""
import os
import json
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from pathlib import Path

class MemoryManager:
    """
    Manages the multi-layer memory system:
    - Session memory (current conversation)
    - Working memory (daily raw logs)
    - Curated memory (distilled wisdom)
    - Skill memory (capabilities)
    """
    
    def __init__(self, base_path: str = "./data/memory"):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
        
        # Initialize SQLite for structured memory
        self.db_path = self.base_path / "memory.db"
        self._init_db()
        
        # Daily notes path
        self.daily_notes_path = self.base_path / "daily"
        self.daily_notes_path.mkdir(exist_ok=True)
        
        # Curated memory path
        self.curated_memory_path = self.base_path / "MEMORY.md"
        
    def _init_db(self):
        """Initialize database tables."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Raw events table (daily notes)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                date TEXT,
                category TEXT,
                content TEXT,
                tags TEXT,
                importance INTEGER DEFAULT 0
            )
        ''')
        
        # Curated insights table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS insights (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                category TEXT,
                insight TEXT,
                source_events TEXT,
                last_accessed TEXT
            )
        ''')
        
        # User preferences table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS preferences (
                key TEXT PRIMARY KEY,
                value TEXT,
                timestamp TEXT
            )
        ''')
        
        # Open loops tracking
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS open_loops (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                description TEXT,
                created_at TEXT,
                status TEXT DEFAULT 'open',
                resolved_at TEXT
            )
        ''')
        
        conn.commit()
        conn.close()
    
    # ========================================================================
    # WORKING MEMORY (Daily Raw Logs)
    # ========================================================================
    
    def log_event(self, content: str, category: str = "general", tags: List[str] = None, importance: int = 0):
        """
        Log an event to daily working memory.
        Like writing to memory/YYYY-MM-DD.md
        """
        timestamp = datetime.now()
        date_str = timestamp.strftime("%Y-%m-%d")
        
        # Write to SQLite
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO events (timestamp, date, category, content, tags, importance)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            timestamp.isoformat(),
            date_str,
            category,
            content,
            json.dumps(tags or []),
            importance
        ))
        conn.commit()
        conn.close()
        
        # Also write to markdown file (human-readable)
        md_file = self.daily_notes_path / f"{date_str}.md"
        with open(md_file, 'a') as f:
            f.write(f"\n## {timestamp.strftime('%H:%M:%S')}\n\n")
            f.write(f"**Category:** {category}\n\n")
            f.write(f"{content}\n\n")
            if tags:
                f.write(f"*Tags: {', '.join(tags)}*\n\n")
            f.write("---\n")
    
    def get_recent_events(self, hours: int = 24, category: str = None) -> List[Dict]:
        """Retrieve recent events from working memory."""
        cutoff = (datetime.now() - timedelta(hours=hours)).isoformat()
        
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        if category:
            cursor.execute('''
                SELECT * FROM events 
                WHERE timestamp > ? AND category = ?
                ORDER BY timestamp DESC
            ''', (cutoff, category))
        else:
            cursor.execute('''
                SELECT * FROM events 
                WHERE timestamp > ?
                ORDER BY timestamp DESC
            ''', (cutoff,))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    # ========================================================================
    # CURATED MEMORY (Distilled Wisdom)
    # ========================================================================
    
    def store_insight(self, insight: str, category: str = "general", source_events: List[int] = None):
        """
        Store a curated insight.
        Like updating MEMORY.md
        """
        timestamp = datetime.now().isoformat()
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO insights (timestamp, category, insight, source_events, last_accessed)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            timestamp,
            category,
            insight,
            json.dumps(source_events or []),
            timestamp
        ))
        conn.commit()
        conn.close()
        
        # Also update curated memory file
        self._update_curated_memory_file(category, insight)
    
    def _update_curated_memory_file(self, category: str, insight: str):
        """Update the human-readable MEMORY.md file."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        
        if not self.curated_memory_path.exists():
            with open(self.curated_memory_path, 'w') as f:
                f.write("# Curated Memory\n\n")
                f.write("Distilled wisdom and key learnings.\n\n")
        
        with open(self.curated_memory_path, 'a') as f:
            f.write(f"\n## {category.upper()} - {timestamp}\n\n")
            f.write(f"{insight}\n\n")
    
    def get_relevant_insights(self, query: str, category: str = None, limit: int = 5) -> List[Dict]:
        """Search curated insights."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Simple keyword search (can be enhanced with QMD)
        query_lower = f"%{query.lower()}%"
        
        if category:
            cursor.execute('''
                SELECT * FROM insights 
                WHERE insight LIKE ? AND category = ?
                ORDER BY last_accessed DESC
                LIMIT ?
            ''', (query_lower, category, limit))
        else:
            cursor.execute('''
                SELECT * FROM insights 
                WHERE insight LIKE ?
                ORDER BY last_accessed DESC
                LIMIT ?
            ''', (query_lower, limit))
        
        rows = cursor.fetchall()
        
        # Update last_accessed
        for row in rows:
            cursor.execute('''
                UPDATE insights SET last_accessed = ? WHERE id = ?
            ''', (datetime.now().isoformat(), row['id']))
        
        conn.commit()
        conn.close()
        
        return [dict(row) for row in rows]
    
    # ========================================================================
    # PREFERENCES (Stable User Preferences)
    # ========================================================================
    
    def set_preference(self, key: str, value: Any):
        """Store a user preference."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO preferences (key, value, timestamp)
            VALUES (?, ?, ?)
        ''', (key, json.dumps(value), datetime.now().isoformat()))
        conn.commit()
        conn.close()
    
    def get_preference(self, key: str, default=None) -> Any:
        """Retrieve a user preference."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT value FROM preferences WHERE key = ?', (key,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return json.loads(row[0])
        return default
    
    # ========================================================================
    # OPEN LOOPS (Task Tracking)
    # ========================================================================
    
    def track_open_loop(self, description: str) -> int:
        """Track an open task that needs follow-up."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO open_loops (description, created_at)
            VALUES (?, ?)
        ''', (description, datetime.now().isoformat()))
        loop_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return loop_id
    
    def resolve_open_loop(self, loop_id: int):
        """Mark an open loop as resolved."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE open_loops 
            SET status = 'resolved', resolved_at = ?
            WHERE id = ?
        ''', (datetime.now().isoformat(), loop_id))
        conn.commit()
        conn.close()
    
    def get_open_loops(self) -> List[Dict]:
        """Get all unresolved open loops."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute('''
            SELECT * FROM open_loops 
            WHERE status = 'open'
            ORDER BY created_at DESC
        ''')
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    # ========================================================================
    # MAINTENANCE (Heartbeat Tasks)
    # ========================================================================
    
    def distill_daily_to_insights(self):
        """
        Review daily notes and extract insights.
        Like periodic MEMORY.md maintenance.
        """
        # Get yesterday's high-importance events
        yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute('''
            SELECT * FROM events 
            WHERE date = ? AND importance >= 7
            ORDER BY timestamp DESC
        ''', (yesterday,))
        
        important_events = cursor.fetchall()
        conn.close()
        
        # In a real implementation, this would use LLM to synthesize
        # For now, log that distillation happened
        if important_events:
            self.log_event(
                f"Distilled {len(important_events)} important events from {yesterday}",
                category="maintenance",
                tags=["distillation", "memory"]
            )
    
    def get_memory_stats(self) -> Dict[str, Any]:
        """Get statistics about the memory system."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        stats = {}
        
        # Event count
        cursor.execute('SELECT COUNT(*) FROM events')
        stats['total_events'] = cursor.fetchone()[0]
        
        # Insight count
        cursor.execute('SELECT COUNT(*) FROM insights')
        stats['total_insights'] = cursor.fetchone()[0]
        
        # Open loops
        cursor.execute("SELECT COUNT(*) FROM open_loops WHERE status = 'open'")
        stats['open_loops'] = cursor.fetchone()[0]
        
        # Recent events (24h)
        yesterday = (datetime.now() - timedelta(days=1)).isoformat()
        cursor.execute('SELECT COUNT(*) FROM events WHERE timestamp > ?', (yesterday,))
        stats['events_24h'] = cursor.fetchone()[0]
        
        conn.close()
        return stats

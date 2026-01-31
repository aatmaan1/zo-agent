"""
Zo Agent - Main Flask Application
Handles Slack events via Socket Mode and HTTP endpoints
"""

import os
import sys
import logging
from datetime import datetime
from flask import Flask, request, jsonify

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import Config
from memory.indexer import MessageIndexer
from memory.qmd_store import QMDStore
from memory.context_builder import ContextBuilder
from intelligence.relevance_scorer import RelevanceScorer
from intelligence.file_analyzer import FileAnalyzer
from intelligence.sentiment_tracker import SentimentTracker
from intelligence.communication import CommunicationSkill
from query.search_engine import SearchEngine
from query.answer_generator import AnswerGenerator
from query.report_builder import ReportBuilder
from automation.keyword_alerts import KeywordAlerts
from automation.cron_jobs import CronJobs

# Initialize Flask app
app = Flask(__name__)
config = Config()

# Initialize components
indexer = MessageIndexer()
qmd_store = QMDStore()
context_builder = ContextBuilder()
relevance_scorer = RelevanceScorer()
file_analyzer = FileAnalyzer()
sentiment_tracker = SentimentTracker()
comm_skill = CommunicationSkill()
search_engine = SearchEngine()
answer_generator = AnswerGenerator()
report_builder = ReportBuilder()
# Slack Bolt imports (lazy to handle missing env)
slack_app = None
handler = None
alert_system = None
cron_scheduler = None

try:
    from slack_bolt import App
    from slack_bolt.adapter.flask import SlackRequestHandler
    from slack_bolt.adapter.socket_mode import SocketModeHandler
    
    slack_app = App(
        token=config.slack_bot_token,
        signing_secret=config.slack_signing_secret
    )
    handler = SlackRequestHandler(slack_app)
    
    # Initialize alert and cron systems after slack client is ready
    alert_system = KeywordAlerts(slack_app.client, config, indexer)
    cron_scheduler = CronJobs(slack_app.client, config, answer_generator)
    
except ImportError as e:
    logger.error(f"Failed to import Slack Bolt: {e}")
except Exception as e:
    logger.error(f"Failed to initialize Slack app: {e}")


# ============================================================================
# Slack Event Handlers
# ============================================================================

@slack_app.event("message") if slack_app else lambda f: f
def handle_message(event, say, client):
    """
    Handle all incoming messages.
    Silent indexing by default, respond only when @mentioned.
    """
    try:
        # Extract message data
        channel_id = event.get('channel')
        user_id = event.get('user')
        text = event.get('text', '')
        ts = event.get('ts')
        thread_ts = event.get('thread_ts')
        message_type = event.get('subtype', 'normal')
        
        # Skip bot messages and system messages
        if message_type != 'normal' or user_id == config.bot_user_id:
            return
        
        # Skip DMs from admin (avoid echo loop)
        if channel_id == config.admin_dm_channel and user_id != config.admin_user_id:
            return
        
        logger.info(f"Message received: channel={channel_id}, user={user_id}")
        
        # Check if this is a bot mention/command
        bot_mention = f"<@{config.bot_user_id}>"
        is_bot_command = bot_mention in text or f"@{config.bot_name}" in text
        
        # Skip indexing if this is a bot command/query
        if is_bot_command:
            logger.debug(f"Skipping bot command from {user_id}")
            return  # ADDED: Return early to prevent double processing
        else:
            # Index the message to memory
            success = indexer.index_message({
                'channel_id': channel_id,
                'user_id': user_id,
                'text': text,
                'ts': ts,
                'thread_ts': thread_ts,
                'timestamp': datetime.now().isoformat()
            })
            
            if success:
                logger.debug(f"Indexed message from {user_id} in {channel_id}")
            else:
                logger.warning(f"Failed to index message from {user_id}")
        
        # NOTE: Only respond to app_mention events, not message.channels
        # This prevents double-responding
        # DMs are handled by app_mention too (Slack sends app_mention for DM)
        
        # Track sentiment silently (no alerts)
        if config.enable_sentiment_tracking:
            sentiment_tracker.analyze_message(event)
        
    except Exception as e:
        logger.error(f"Error handling message: {e}", exc_info=True)


# Track recent responses to prevent duplicates
_recent_responses = {}

def handle_mention(event, say, client, is_dm=False):
    """
    Handle when the bot is @mentioned.
    Research from memory and generate intelligent response.
    """
    try:
        channel_id = event.get('channel')
        user_id = event.get('user')
        text = event.get('text', '')
        thread_ts = event.get('thread_ts')
        event_ts = event.get('ts')
        
        # Deduplication: Check if we already responded to this event
        event_key = f"{channel_id}:{event_ts}"
        if event_key in _recent_responses:
            logger.info(f"Already responded to event {event_key}, skipping")
            return
        _recent_responses[event_key] = True
        
        logger.info(f"Bot mentioned by {user_id} in {channel_id}")
        
        # Strip bot mention from query
        bot_mention = f"<@{config.bot_user_id}>"
        query = text.replace(bot_mention, '').replace(f"@{config.bot_name}", '').strip()
        
        # Check for system introspection queries
        query_lower = query.lower()
        if any(phrase in query_lower for phrase in ['how do you work', 'your architecture', 'how are you built', 'what makes you tick']):
            handle_system_info(event, say, client)
            return
        
        if not query:
            if is_dm:
                greeting = "👋 Hi! I'm Zo Agent. I'm monitoring your Slack workspace and can answer questions about conversations.\n\nTry asking me:\n• What happened in #general today?\n• Summarize discussions about pricing\n• What do you see in this channel?"
            else:
                greeting = "👋 Hi! I'm Zo Agent. I monitor conversations and can help you find information. What would you like to know?"
            say(text=greeting, thread_ts=thread_ts)
            return
        
        # Build context from memory
        context = context_builder.build_context(query, channel_id, user_id)
        
        # Get current message timestamp to exclude from search
        current_ts = event.get('ts')
        context['exclude_ts'] = current_ts
        
        # Search relevant information
        search_results = search_engine.search(query, context)
        
        # Filter out the user's own query message
        filtered_results = [
            r for r in search_results 
            if r.get('ts') != current_ts and r.get('text', '').strip() != text.strip()
        ]
        
        # Generate answer
        answer = answer_generator.generate(query, filtered_results, context)
        
        # Send response
        say(text=answer, thread_ts=thread_ts)
        
        logger.info(f"Responded to mention from {user_id}")
        
    except Exception as e:
        logger.error(f"Error handling mention: {e}", exc_info=True)
        say(
            text="I encountered an error while processing your request. Please try again.",
            thread_ts=thread_ts
        )


@slack_app.event("file_shared") if slack_app else lambda f: f
def handle_file_shared(event, client):
    """
    Handle file uploads - analyze and index relevant files.
    """
    try:
        if not config.enable_file_analysis:
            return
        
        file_id = event.get('file_id')
        channel_id = event.get('channel_id')
        user_id = event.get('user_id')
        
        logger.info(f"File shared: {file_id} by {user_id}")
        
        # Get file info from Slack
        file_info = client.files_info(file=file_id)
        file_data = file_info.get('file', {})
        
        # Analyze file
        analysis = file_analyzer.analyze(file_data, client)
        
        # Index file metadata and analysis
        indexer.index_file({
            'file_id': file_id,
            'channel_id': channel_id,
            'user_id': user_id,
            'filename': file_data.get('name'),
            'filetype': file_data.get('filetype'),
            'mimetype': file_data.get('mimetype'),
            'analysis': analysis,
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        logger.error(f"Error handling file: {e}", exc_info=True)


@slack_app.event("reaction_added") if slack_app else lambda f: f
def handle_reaction_added(event, client):
    """
    Track reactions for sentiment analysis.
    """
    try:
        if not config.enable_sentiment_tracking:
            return
        
        sentiment_tracker.track_reaction(event)
        
    except Exception as e:
        logger.error(f"Error tracking reaction: {e}", exc_info=True)


@slack_app.event("app_mention") if slack_app else lambda f: f
def handle_app_mention(event, say, client):
    """
    Handle app mentions - this is the ONLY place we respond to users.
    """
    try:
        channel_id = event.get('channel')
        is_dm = channel_id and channel_id.startswith('D')
        handle_mention(event, say, client, is_dm=is_dm)
    except Exception as e:
        logger.error(f"Error in app_mention handler: {e}")


def handle_system_info(event, say, client):
    """
    Explain the bot's architecture when asked.
    """
    try:
        info = """Zo Zo! Here's how I roll:

**What I do:**
• Monitor all channels
• Remember everything  
• Answer directly

**Memory:**
• Everything seen
• Patterns found
• Tasks tracked

**How:**
1. Watch
2. Store
3. Answer

Zo Zo! Ask me anything. 🎒"""
        
        # Add actual status
        if answer_generator:
            if answer_generator.memory:
                stats = answer_generator.get_memory_stats()
                info += f"\n• {stats.get('total_events', 0)} events logged"
                info += f"\n• {stats.get('total_insights', 0)} insights curated"
            if answer_generator.skills:
                info += f"\n• {len(answer_generator.skills.skill_registry)} skills available"
        
        info += "\n\n_Ask me about any channel or topic — I'm listening._"
        
        say(text=info, thread_ts=event.get('thread_ts'))
        
    except Exception as e:
        logger.error(f"Error in system info: {e}")
        say(text="Zo Zo! I watch, remember, answer. Ask me!", thread_ts=event.get('thread_ts'))


# ============================================================================
# HTTP Routes
# ============================================================================

@app.route("/slack/events", methods=["POST"])
def slack_events():
    """
    HTTP endpoint for Slack events (if not using Socket Mode).
    """
    if handler:
        return handler.handle(request)
    return jsonify({"error": "Slack handler not initialized"}), 500


@app.route("/health", methods=["GET"])
def health_check():
    """
    Health check endpoint with Zo Agent status.
    """
    status = {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "bot_name": config.bot_name,
        "monitoring": config.monitor_public_channels,
        "zo_agent": {
            "loaded": False,
            "persona": False,
            "memory": False,
            "skills": False
        }
    }
    
    # Check Zo Agent components
    if answer_generator:
        if answer_generator.persona:
            status["zo_agent"]["persona"] = True
            status["zo_agent"]["loaded"] = True
        if answer_generator.memory:
            status["zo_agent"]["memory"] = True
            status["zo_agent"]["loaded"] = True
            # Add memory stats
            try:
                status["memory_stats"] = answer_generator.get_memory_stats()
            except:
                pass
        if answer_generator.skills:
            status["zo_agent"]["skills"] = True
            status["zo_agent"]["loaded"] = True
            # Add skill count
            try:
                status["skills_available"] = len(answer_generator.skills.skill_registry)
            except:
                pass
    
    return jsonify(status)


@app.route("/api/search", methods=["POST"])
def api_search():
    """
    API endpoint for searching memory.
    """
    try:
        data = request.get_json()
        query = data.get('query', '')
        limit = data.get('limit', 10)
        
        results = search_engine.search(query, limit=limit)
        
        return jsonify({
            "query": query,
            "results": results,
            "count": len(results)
        })
    
    except Exception as e:
        logger.error(f"Error in search API: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/report", methods=["POST"])
def api_generate_report():
    """
    API endpoint for generating reports.
    """
    try:
        data = request.get_json()
        report_type = data.get('type', 'daily')
        channel_id = data.get('channel_id')
        
        report = report_builder.build_report(report_type, channel_id)
        
        return jsonify({
            "type": report_type,
            "report": report
        })
    
    except Exception as e:
        logger.error(f"Error in report API: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/alert", methods=["POST"])
def api_send_alert():
    """
    API endpoint for sending manual alerts.
    """
    try:
        from slack_sdk import WebClient
        
        data = request.get_json()
        message = data.get('message', '')
        priority = data.get('priority', 'normal')
        
        client = WebClient(token=config.slack_bot_token)
        
        alert_system.send_alert(client, message, priority)
        
        return jsonify({"status": "sent", "priority": priority})
    
    except Exception as e:
        logger.error(f"Error sending alert: {e}")
        return jsonify({"error": str(e)}), 500


# ============================================================================
# Main Entry Point
# ============================================================================

def initialize():
    """
    Initialize the bot components.
    """
    try:
        # Ensure data directory exists
        import os
        os.makedirs('./data', exist_ok=True)
        
        # Initialize database
        qmd_store.initialize()
        logger.info(f"Database initialized at {qmd_store.db_path}")
        
        # Start cron scheduler
        cron_scheduler.start()
        
        logger.info("Zo Agent initialized successfully")
        
    except Exception as e:
        logger.error(f"Initialization error: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    # Initialize components
    initialize()
    
    # Check if we should use Socket Mode or HTTP mode
    use_socket_mode = bool(config.slack_app_token)
    
    if use_socket_mode and slack_app:
        # Run with Socket Mode (recommended for development)
        logger.info("Starting in Socket Mode...")
        socket_handler = SocketModeHandler(slack_app, config.slack_app_token)
        socket_handler.start()
    else:
        # Run HTTP server (for production with event subscriptions)
        logger.info("Starting HTTP server on port 3000...")
        app.run(host='0.0.0.0', port=3000, debug=config.debug_mode)

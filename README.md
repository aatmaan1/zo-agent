# Zo Agent

A silent, intelligent Slack bot that monitors conversations, indexes everything to memory, and responds only when explicitly @mentioned or during scheduled summaries.

## Features

- 🔇 **Silent Monitoring** - Observes all public channels without interrupting
- 🧠 **Memory System** - Indexes all messages and files using QMD + SQLite
- 📢 **Smart Responses** - Responds intelligently when @Zo Agent is mentioned
- 📊 **Daily Summaries** - Automated reports at 9:30 AM and 6:30 PM
- 🚨 **Keyword Alerts** - Proactive DMs for critical keywords
- 📄 **File Analysis** - Processes PDFs, images, and text files
- 😊 **Sentiment Tracking** - Monitors reactions for mood analysis

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Create Slack App

1. Go to [api.slack.com/apps](https://api.slack.com/apps)
2. Click "Create New App" → "From manifest"
3. Copy the contents of `bot_manifest.json` and paste it
4. Install the app to your workspace

### 3. Configure Environment

```bash
cp .env.template .env
# Edit .env with your actual credentials
```

### 4. Initialize Database

```bash
python -c "from memory.qmd_store import init_db; init_db()"
```

### 5. Run the Bot

```bash
python app.py
```

## Architecture

```
zo-agent/
├── app.py              # Flask app + Socket Mode handler
├── config.py           # Configuration loader
├── memory/             # Storage and indexing
├── intelligence/       # AI/ML capabilities
├── query/              # Search and response generation
└── automation/         # Scheduled jobs and alerts
```

## Bot Behavior

- **Silent Mode**: Bot reads all messages but only responds when explicitly tagged
- **Mention Handler**: When @Zo Agent is mentioned, it researches from memory and responds
- **Scheduled Reports**: Daily summaries sent to admin DM at configured times
- **Proactive Alerts**: Critical keywords trigger immediate DM alerts

## Commands

When mentioned, Zo Agent understands natural language queries:

- "@Zo Agent what happened with the guest complaint yesterday?"
- "@Zo Agent summarize the maintenance issues this week"
- "@Zo Agent find all refund requests"

## License

MIT

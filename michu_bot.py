import logging
import re
import json
import datetime
import os
import sqlite3
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from fuzzywuzzy import fuzz, process
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', 
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ----------------------------
# Database functions
# ----------------------------
def get_db():
    return sqlite3.connect("michu.db")

def init_db():
    """Create tables if not exist"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER UNIQUE,
            username TEXT,
            first_name TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER,
            user_message TEXT,
            bot_reply TEXT,
            concern_type TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()
    logger.info("✅ Database initialized")

def save_user(user):
    """Save a user in DB if not exists"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR IGNORE INTO users (telegram_id, username, first_name)
        VALUES (?, ?, ?)
    """, (user.id, user.username, user.first_name))
    conn.commit()
    conn.close()

def save_message(user_id, message, bot_reply, concern_type):
    """Save a message + bot reply in DB"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO messages (telegram_id, user_message, bot_reply, concern_type)
        VALUES (?, ?, ?, ?)
    """, (user_id, message, bot_reply, concern_type))
    conn.commit()
    conn.close()

# ----------------------------
# Michu-Mizan knowledge base
# ----------------------------
MICHU_KNOWLEDGE = {
    "services": [
        "Customer support management",
        "Query resolution system", 
        "Service tracking",
        "Client communication platform"
    ],
    "features": [
        "Real-time query handling",
        "Automated response system",
        "User concern tracking",
        "Multi-channel support"
    ],
    "contact": [
        "Support email: support@michumizan.com",
        "Phone: +94-XXX-XXXXXX",
        "Office hours: 8:00 AM - 6:00 PM"
    ],
    "faq": {
        "how to use": "You can access Michu-Mizan through our web portal or mobile app. Would you like specific instructions?",
        "pricing": "We offer flexible pricing plans based on your business needs. Should I connect you with our sales team?",
        "technical issues": "For technical problems, please describe the issue and we'll escalate it to our tech team immediately.",
        "account setup": "New account setup takes 24-48 hours after documentation completion. Need help with registration?"
    }
}

# ----------------------------
# Bot engine
# ----------------------------
class MichuBotEngine:
    def __init__(self):
        self.threshold = 65  # Fuzzy matching threshold
        self.user_concerns = {}
        self.keywords = []
        for category, items in MICHU_KNOWLEDGE.items():
            if category != "faq":
                self.keywords.extend(items)
            else:
                self.keywords.extend(MICHU_KNOWLEDGE["faq"].keys())
        self.keywords.extend(["michu", "mizan", "michu mizan", "service", "support", "help"])

    def is_michu_related(self, text):
        text_lower = text.lower()
        greetings = ['hi', 'hello', 'hey', 'start', 'good morning', 'good afternoon']
        if any(greeting in text_lower for greeting in greetings):
            return True, "greeting"
        for faq_key in MICHU_KNOWLEDGE["faq"].keys():
            if faq_key in text_lower:
                return True, "faq"
        best_match, score = process.extractOne(text_lower, self.keywords)
        logger.info(f"Query: '{text}' | Match: '{best_match}' | Score: {score}")
        if score >= self.threshold:
            return True, "related"
        return False, "unrelated"

    def extract_concern_type(self, text):
        text_lower = text.lower()
        concern_patterns = {
            "technical": ["not working", "error", "bug", "crash", "broken", "technical", "problem", "issue"],
            "billing": ["payment", "bill", "invoice", "charge", "price", "cost", "pricing"],
            "account": ["login", "password", "account", "register", "sign up", "access"],
            "general": ["how to", "how do i", "what is", "where can i", "when does", "can i"]
        }
        for concern_type, patterns in concern_patterns.items():
            if any(pattern in text_lower for pattern in patterns):
                return concern_type
        return "general"

    def generate_response(self, text, intent):
        text_lower = text.lower()
        if intent == "greeting":
            return "👋 Hello! Welcome to Michu-Mizan Support. How can I assist you with our services today?"
        elif intent == "faq":
            for faq_key, answer in MICHU_KNOWLEDGE["faq"].items():
                if faq_key in text_lower:
                    return answer
            return "I can help you with that! Our support team will provide detailed information."
        elif intent == "related":
            if any(service.lower() in text_lower for service in MICHU_KNOWLEDGE["services"]):
                return "We offer these Michu-Mizan services: " + ", ".join(MICHU_KNOWLEDGE["services"]) + ". Which one interests you?"
            if any(feature.lower() in text_lower for feature in MICHU_KNOWLEDGE["features"]):
                return "Michu-Mizan features include: " + ", ".join(MICHU_KNOWLEDGE["features"]) + ". Want details on any?"
            concern_type = self.extract_concern_type(text)
            if concern_type != "general":
                return f"I see you have a {concern_type} concern. Can you provide more details?"
            return "Thank you for your Michu-Mizan query! How can I assist you specifically?"
        else:
            return "I'm sorry, your query seems outside Michu-Mizan services. For related queries, I'm here to help! 😊"

    def store_concern(self, user_id, username, message, concern_type, bot_reply):
        """Save concern in memory and database"""
        if user_id not in self.user_concerns:
            self.user_concerns[user_id] = []
        concern_data = {
            "username": username,
            "message": message,
            "type": concern_type,
            "timestamp": datetime.datetime.now().isoformat(),
            "status": "new"
        }
        self.user_concerns[user_id].append(concern_data)
        # Save to DB
        save_message(user_id, message, bot_reply, concern_type)

# ----------------------------
# Initialize engine
# ----------------------------
bot_engine = MichuBotEngine()
init_db()  # Create DB tables if not exist

# ----------------------------
# Bot Handlers
# ----------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.message.from_user
    save_user(user)  # Save user in DB
    welcome_text = f"""
👋 Hello {user.first_name}! Welcome to **Michu-Mizan Support Bot**!

I can help you with:
• Information about Michu-Mizan services
• Answering your queries
• Handling your concerns
• Providing technical support

What would you like to know?
"""
    await update.message.reply_text(welcome_text)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_message = update.message.text
    user = update.message.from_user
    user_id = user.id
    username = user.username or user.first_name

    save_user(user)  # Save user in DB
    logger.info(f"User {username} ({user_id}): {user_message}")

    is_related, intent = bot_engine.is_michu_related(user_message)
    response = bot_engine.generate_response(user_message, intent)

    if intent not in ["greeting", "unrelated"]:
        concern_type = bot_engine.extract_concern_type(user_message)
        bot_engine.store_concern(user_id, username, user_message, concern_type, response)

    await update.message.reply_text(response)

async def show_stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    total_concerns = sum(len(concerns) for concerns in bot_engine.user_concerns.values())
    stats_text = f"""
📊 **MichuBot Statistics**
Total users: {len(bot_engine.user_concerns)}
Total concerns: {total_concerns}
"""
    await update.message.reply_text(stats_text)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    help_text = """
🤖 **MichuBot Help**

Commands:
/start - Start conversation
/help - Show help
/stats - Show bot stats
"""
    await update.message.reply_text(help_text)

# ----------------------------
# Main Bot Setup
# ----------------------------
def main() -> None:
    BOT_TOKEN = os.getenv('BOT_TOKEN')
    if not BOT_TOKEN:
        print("❌ BOT_TOKEN not found in .env file")
        return

    application = Application.builder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("stats", show_stats))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("🤖 MichuBot is starting...")
    print("🚀 Bot is ready!")
    application.run_polling()

if __name__ == "__main__":
    main()

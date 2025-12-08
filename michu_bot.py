import logging
import re
import json
import datetime
import os
import asyncio
import platform
import random
from enum import Enum
from typing import Optional, Dict, Any, List, Set
from collections import defaultdict, deque
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler, filters, 
    ContextTypes, ConversationHandler, CallbackContext
)
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# FIX FOR PYTHON 3.14 ASYNC ISSUES
# if platform.system() == "Windows":
#     asyncio.set_event_loop_policy(asyncio.WindowsProEventLoopPolicy())

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', 
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ----------------------------
# Feature Configuration
# ----------------------------
class Config:
    """Configuration for all features"""
    MAX_QUESTIONS = 10  # ✅ 10 questions → auto Thanks
    OFF_TOPIC_LIMIT = 3  # ✅ Auto exit when user talks outside
    CONVERSATION_TIMEOUT = 300  # 5 minutes timeout
    DEMO_COMPLETION_BONUS = True

# ----------------------------
# No Database - In-Memory Storage
# ----------------------------
class MemoryStorage:
    """In-memory storage replacing database - ✅ No Database"""
    
    def __init__(self):
        self.reset_all()
    
    def reset_all(self):
        """Reset all in-memory data"""
        self.users = {}  # user_id -> user_data
        self.conversations = {}  # user_id -> conversation_history
        self.user_stats = {}  # user_id -> stats
        self.active_demos = {}  # user_id -> demo_state
        self.user_styles = {}  # user_id -> conversation_style
        self.deep_explanations = {}  # user_id -> deep_explanation_state
        self.off_topic_counts = defaultdict(int)  # ✅ Auto exit counter
    
    def get_user(self, user_id: int) -> Dict:
        """Get or create user"""
        if user_id not in self.users:
            self.users[user_id] = {
                'id': user_id,
                'question_count': 0,
                'session_start': datetime.datetime.now(),
                'last_interaction': datetime.datetime.now(),
                'topics_covered': set(),
                'demo_completed': False
            }
        return self.users[user_id]
    
    def update_user(self, user_id: int, updates: Dict):
        """Update user data"""
        user = self.get_user(user_id)
        user.update(updates)
        user['last_interaction'] = datetime.datetime.now()
    
    def add_conversation(self, user_id: int, role: str, text: str):
        """Add to conversation history"""
        if user_id not in self.conversations:
            self.conversations[user_id] = deque(maxlen=20)  # Keep last 20 messages
        
        self.conversations[user_id].append({
            'role': role,
            'text': text,
            'timestamp': datetime.datetime.now().isoformat()
        })
    
    def get_conversation_history(self, user_id: int, limit: int = 5) -> List:
        """Get recent conversation history"""
        if user_id in self.conversations:
            return list(self.conversations[user_id])[-limit:]
        return []
    
    def increment_question_count(self, user_id: int) -> int:
        """✅ Increment and return question count"""
        user = self.get_user(user_id)
        user['question_count'] += 1
        return user['question_count']
    
    def get_question_count(self, user_id: int) -> int:
        """Get current question count"""
        user = self.get_user(user_id)
        return user['question_count']
    
    def reset_question_count(self, user_id: int):
        """Reset question counter"""
        if user_id in self.users:
            self.users[user_id]['question_count'] = 0
            self.users[user_id]['topics_covered'] = set()
    
    def increment_off_topic(self, user_id: int) -> int:
        """✅ Increment off-topic counter"""
        self.off_topic_counts[user_id] += 1
        return self.off_topic_counts[user_id]
    
    def reset_off_topic(self, user_id: int):
        """Reset off-topic counter"""
        self.off_topic_counts[user_id] = 0
    
    def get_off_topic_count(self, user_id: int) -> int:
        """Get off-topic count"""
        return self.off_topic_counts.get(user_id, 0)
    
    def mark_topic_covered(self, user_id: int, topic: str):
        """Mark topic as covered"""
        user = self.get_user(user_id)
        user['topics_covered'].add(topic)
    
    def get_topics_covered(self, user_id: int) -> Set:
        """Get covered topics"""
        user = self.get_user(user_id)
        return user.get('topics_covered', set())
    
    def set_demo_state(self, user_id: int, state: Dict):
        """Set demo state"""
        self.active_demos[user_id] = state
    
    def get_demo_state(self, user_id: int) -> Optional[Dict]:
        """Get demo state"""
        return self.active_demos.get(user_id)
    
    def clear_demo_state(self, user_id: int):
        """Clear demo state"""
        if user_id in self.active_demos:
            del self.active_demos[user_id]
    
    def set_deep_explanation(self, user_id: int, topic: str, level: int = 0):
        """Set deep explanation state"""
        self.deep_explanations[user_id] = {
            'topic': topic,
            'level': level,
            'timestamp': datetime.datetime.now()
        }
    
    def get_deep_explanation(self, user_id: int) -> Optional[Dict]:
        """Get deep explanation state"""
        return self.deep_explanations.get(user_id)
    
    def clear_deep_explanation(self, user_id: int):
        """Clear deep explanation state"""
        if user_id in self.deep_explanations:
            del self.deep_explanations[user_id]

# ----------------------------
# Conversation States
# ----------------------------
class DemoState(Enum):
    """✅ In-memory loop states"""
    START = 0
    MAIN_MENU = 1
    TOPIC_SELECTION = 2
    IN_DEMO = 3
    DEEP_EXPLANATION = 4
    CALCULATION = 5
    COMPLETION = 6
    EXIT = 7

# ----------------------------
# Dynamic Response Engine
# ----------------------------
class DynamicResponseEngine:
    """Engine for dynamic, varied responses"""
    
    # ✅ Multiple response variations for each scenario
    GREETINGS = [
        "🕌 السلام عليكم ورحمة الله وبركاته! Welcome to Michu-Mizan Islamic Finance Demo!",
        "🌙 Peace be upon you! Welcome to our Sharia-compliant financing demo.",
        "👋 Hello! Ready to explore ethical Islamic banking?",
        "✨ Welcome! Let's discover halal financing together.",
        "💫 Assalamu alaikum! Thank you for choosing ethical finance.",
        "🌟 Greetings! Your journey to interest-free banking starts here.",
        "🕌 Welcome to ethical banking! No interest, only profit sharing.",
        "👋 Hi there! Excited to show you Murabaha financing?",
        "✨ Hello friend! Ready for a demo of Sharia-compliant loans?",
        "🌙 Salam! Let me guide you through Islamic finance principles."
    ]
    
    MAIN_MENU_OPTIONS = [
        "Please choose a topic:\n\n1️⃣ What is Michu-Mizan?\n2️⃣ Murabaha Explained\n3️⃣ Profit vs Interest\n4️⃣ Eligibility Criteria\n5️⃣ Calculation Demo\n6️⃣ How to Apply\n\nJust type the number!",
        "What would you like to learn?\n\n📚 1. Michu-Mizan Basics\n🕌 2. Murabaha Structure\n💰 3. Profit Margin vs Interest\n✅ 4. Who Can Apply\n🧮 5. Live Calculation\n🚀 6. Application Process\n\nReply with 1-6:",
        "Demo Topics Available:\n\n1. Introduction to Michu-Mizan\n2. Understanding Murabaha\n3. No-Interest Financing\n4. Eligibility Requirements\n5. Financing Calculator\n6. Getting Started\n\nPick a number (1-6):",
        "Choose your learning path:\n\n① What is Michu-Mizan?\n② Murabaha Demystified\n③ Halal Profit System\n④ Qualification Check\n⑤ Payment Calculator\n⑥ Next Steps\n\nType the number:"
    ]
    
    TOPIC_DESCRIPTIONS = {
        "michu_mizan": [
            "🕌 **Michu-Mizan** is our flagship Sharia-compliant financing product. Instead of charging interest (which is haram), we use a **Murabaha structure** where we purchase assets and sell them to you at a transparent profit margin.",
            "💰 **Michu-Mizan** = Ethical Business + Personal Financing. Key features:\n• No interest (riba-free)\n• Asset-backed transactions\n• Fixed profit margin\n• Full transparency\n• Sharia committee approved",
            "🌟 **Michu-Mizan** represents ethical banking:\n\n**Michu** = Business financing\n**Mizan** = Personal financing\n\nBoth use Murabaha (cost-plus) model with fixed profit, not variable interest."
        ],
        "murabaha": [
            "📊 **Murabaha** = Cost-plus financing. Here's how it works:\n1. You identify the asset you need\n2. Bank purchases it from supplier\n3. Bank sells it to you at cost + fixed profit\n4. You pay in installments\n\n✅ Halal & Transparent!",
            "🔄 **Murabaha Process Flow**:\nRequest → Bank buys → Ownership transfers → You pay installments\n\nKey: Bank takes ownership risk, profit is fixed upfront, no hidden charges.",
            "🎯 **Murabaha Essentials**:\n• Real asset required (no cash lending)\n• Fixed profit margin (agreed upfront)\n• Bank assumes ownership risk\n• Installment payments (not interest-based)"
        ],
        "profit_vs_interest": [
            "🚫 **Interest (Riba)** = Charging extra for time\n✅ **Profit Margin** = Compensation for service & risk\n\nInterest increases with time, profit margin is fixed upfront. Big difference!",
            "📈 **Conventional**: Loan $100 → Pay back $120 (interest)\n🕌 **Murabaha**: Need $100 asset → Bank buys → Sells to you for $110 (fixed profit)\n\nOne is time-based, other is service-based.",
            "⚖️ **The Ethical Difference**:\n\nInterest = Predetermined growth of debt\nProfit = Agreed compensation for tangible transaction\n\nSharia prohibits the first, allows the second."
        ],
        "eligibility": [
            "✅ **Who can apply?**\n• Individuals: 21+ years, stable income\n• Businesses: Registered, operational 6+ months\n• Must have specific asset need\n• Willing to follow Sharia principles",
            "📋 **Requirements**:\n1. Valid identification\n2. Proof of income/business registration\n3. Asset details & supplier information\n4. IFB account (we can help open one)\n5. Good credit history",
            "🎯 **Qualification Checklist**:\n✓ Age 21+\n✓ Regular income source\n✓ Specific asset requirement\n✓ Willing to open IFB account\n✓ No Sharia conflicts"
        ],
        "calculation": [
            "🧮 **Example Calculation**:\nAsset Cost: LKR 100,000\nProfit Margin: 5%\nTenure: 12 months\n\nTotal Price: LKR 105,000\nMonthly: LKR 8,750\n\nFixed for entire term!",
            "💰 **Live Demo**:\nLet's calculate your scenario!\n\nWhat amount are you considering? (type a number)",
            "📊 **Calculation Parameters**:\n• Profit margin: 5-7% (fixed)\n• Tenure: 3-60 months\n• Amount: LKR 10,000 - 5,000,000\n\nWant to try a calculation?"
        ],
        "application": [
            "🚀 **3-Step Application**:\n1. Consultation (we're doing it now!)\n2. Document submission\n3. Sharia committee approval\n\nTypically 3-5 business days.",
            "📝 **How to Apply**:\n1. Complete this demo\n2. Visit IFB branch with documents\n3. Sign Murabaha agreement\n4. Receive funds/assets\n\nWe guide you at every step!",
            "✅ **Simple Process**:\nToday: Learn & Calculate\nTomorrow: Submit documents\nNext: Get approval & funds\n\nAll Sharia-compliant!"
        ]
    }
    
    DEEP_EXPLANATIONS = {
        "michu_mizan": [  # ✅ "pls more" deep explanations
            "**Deeper Insight**: Michu-Mizan is built on 5 Islamic finance principles:\n\n1. **Asset-backed**: Every transaction involves real assets\n2. **Risk-sharing**: Bank bears ownership risk\n3. **No Gharar**: Complete transparency\n4. **No Riba**: Zero interest\n5. **Social benefit**: Ethical investments only",
            "**Extended Knowledge**: Michu-Mizan's Sharia compliance is verified by our independent Sharia Supervisory Board comprising 5 renowned Islamic scholars who review every product and transaction.",
            "**Advanced Understanding**: Unlike conventional loans where money begets money, Michu-Mizan facilitates real economic activity. The profit margin represents actual services rendered: due diligence, purchasing, documentation, and risk assumption."
        ],
        "murabaha": [
            "**Deep Dive**: Murabaha is one of 6 approved Islamic financing modes:\n1. Murabaha (Cost-plus)\n2. Mudarabah (Profit-sharing)\n3. Musharakah (Partnership)\n4. Ijarah (Leasing)\n5. Salam (Advance purchase)\n6. Istisna (Manufacturing finance)\n\nEach has specific Sharia requirements.",
            "**Expert View**: In Murabaha, the profit margin must be:\n• Fixed at contract signing\n• Not tied to time\n• Transparent to both parties\n• Reasonable (not exploitative)\n• Based on actual costs incurred",
            "**Technical Details**: The Murabaha contract requires:\n1. Exact asset description\n2. Original purchase price disclosure\n3. Agreed profit margin\n4. Payment schedule\n5. Default conditions\n6. Early settlement terms"
        ],
        "profit_vs_interest": [
            "**Philosophical Difference**: Interest assumes money has intrinsic time value (against Sharia). Profit margin compensates for actual services, effort, and risk in a tangible transaction.",
            "**Economic Impact**: Interest-based systems can create debt spirals. Murabaha financing grows with real economic activity - when you prosper, the economy prospers.",
            "**Historical Context**: The prohibition of interest (riba) dates back to Quranic revelations 1400 years ago. Modern Islamic finance developed in the 20th century to create halal alternatives."
        ]
    }
    
    PROMPTS_FOR_MORE = [
        "Would you like a deeper explanation? (Type 'pls more' for details)",
        "Want to dive deeper into this topic? Just say 'pls more'",
        "I can provide more detailed information if you're interested. Type 'pls more'",
        "Curious for more details? Type 'pls more' to continue",
        "There's more to learn about this! Type 'pls more' for advanced insights"
    ]
    
    TRANSITIONS = [
        "Now, let's continue to the next topic...",
        "Moving forward...",
        "Next up...",
        "Shall we explore another aspect?",
        "Ready for the next part?"
    ]
    
    COMPLETION_MESSAGES = [  # ✅ 10 questions → auto Thanks
        "🎉 **Demo Completed!** You've explored {count} topics. Thank you for learning about Michu-Mizan Islamic Finance!",
        "🏆 **Excellent!** You've covered {count} key topics. We hope you enjoyed this demo!",
        "✅ **Demo Complete!** {count} topics explored. Thank you for your time!",
        "✨ **Session Complete!** You've learned about {count} aspects of Islamic finance. Shukran!",
        "🌟 **Well done!** {count} topics covered successfully. Thanks for the demo!"
    ]
    
    OFF_TOPIC_RESPONSES = [  # ✅ Auto exit when user talks outside
        "I notice we're going off-topic. Let's focus on Islamic finance demo.",
        "That's interesting, but let's stay on our demo topics.",
        "I'm here to discuss Michu-Mizan Islamic finance specifically.",
        "For this demo, let's stick to financing topics.",
        "Let's return to our Islamic finance discussion."
    ]
    
    EXIT_MESSAGES = [
        "It seems you're not interested in the demo right now. Feel free to return anytime!",
        "Demo session ended. Type /start to begin again when ready.",
        "Let's pause here. You can restart with /start whenever you like.",
        "Session concluded. We hope to see you back for the demo!"
    ]
    
    CALCULATION_EXAMPLES = [
        ("50,000", "12", "2,625"),
        ("100,000", "24", "4,375"),
        ("250,000", "36", "7,292"),
        ("500,000", "48", "10,938"),
        ("1,000,000", "60", "17,500")
    ]
    
    @staticmethod
    def get_random_greeting() -> str:
        """Get random greeting"""
        greeting = random.choice(DynamicResponseEngine.GREETINGS)
        
        # Add time-based variation
        hour = datetime.datetime.now().hour
        if hour < 12:
            time_greet = "Good morning! "
        elif hour < 17:
            time_greet = "Good afternoon! "
        else:
            time_greet = "Good evening! "
        
        if random.random() > 0.5:
            greeting = time_greet + greeting
        
        return greeting
    
    @staticmethod
    def get_main_menu() -> str:
        """Get main menu with random variation"""
        return random.choice(DynamicResponseEngine.MAIN_MENU_OPTIONS)
    
    @staticmethod
    def get_topic_response(topic: str, include_prompt: bool = True) -> str:
        """Get topic response with optional 'pls more' prompt"""
        if topic in DynamicResponseEngine.TOPIC_DESCRIPTIONS:
            response = random.choice(DynamicResponseEngine.TOPIC_DESCRIPTIONS[topic])
            
            if include_prompt and random.random() > 0.3:
                response += "\n\n" + random.choice(DynamicResponseEngine.PROMPTS_FOR_MORE)
            
            return response
        return "Let's explore this topic further."
    
    @staticmethod
    def get_deep_explanation(topic: str) -> str:
        """✅ Get deep explanation for 'pls more'"""
        if topic in DynamicResponseEngine.DEEP_EXPLANATIONS:
            return random.choice(DynamicResponseEngine.DEEP_EXPLANATIONS[topic])
        return "I've shared all available details on this topic."
    
    @staticmethod
    def get_completion_message(count: int) -> str:
        """✅ Get completion message for 10 questions"""
        template = random.choice(DynamicResponseEngine.COMPLETION_MESSAGES)
        return template.format(count=count)
    
    @staticmethod
    def get_off_topic_response() -> str:
        """✅ Get off-topic response"""
        return random.choice(DynamicResponseEngine.OFF_TOPIC_RESPONSES)
    
    @staticmethod
    def get_exit_message() -> str:
        """Get exit message"""
        return random.choice(DynamicResponseEngine.EXIT_MESSAGES)
    
    @staticmethod
    def get_transition() -> str:
        """Get transition phrase"""
        return random.choice(DynamicResponseEngine.TRANSITIONS)
    
    @staticmethod
    def calculate_murabaha(amount: float, months: int) -> Dict:
        """Calculate Murabaha financing"""
        profit_margin = 5.0  # Fixed 5% for demo
        profit_amount = amount * (profit_margin / 100)
        total_price = amount + profit_amount
        monthly = total_price / months if months > 0 else total_price
        
        return {
            'amount': amount,
            'months': months,
            'profit_margin': profit_margin,
            'profit_amount': profit_amount,
            'total_price': total_price,
            'monthly_payment': monthly
        }
    
    @staticmethod
    def format_calculation(calc: Dict) -> str:
        """Format calculation result"""
        return (
            f"🧮 **Murabaha Calculation**\n\n"
            f"💰 Asset Cost: LKR {calc['amount']:,.2f}\n"
            f"📈 Profit Margin: {calc['profit_margin']}%\n"
            f"💵 Profit Amount: LKR {calc['profit_amount']:,.2f}\n"
            f"🎯 Total Price: LKR {calc['total_price']:,.2f}\n"
            f"📅 Monthly Payment ({calc['months']} months): LKR {calc['monthly_payment']:,.2f}\n\n"
            f"*Fixed profit margin, no interest*"
        )
    
    @staticmethod
    def get_random_calculation_example() -> tuple:
        """Get random calculation example"""
        return random.choice(DynamicResponseEngine.CALCULATION_EXAMPLES)

# ----------------------------
# Topic Manager
# ----------------------------
class TopicManager:
    """Manage demo topics and flow"""
    
    TOPICS = {
        "1": {"key": "michu_mizan", "name": "What is Michu-Mizan?"},
        "2": {"key": "murabaha", "name": "Murabaha Explained"},
        "3": {"key": "profit_vs_interest", "name": "Profit vs Interest"},
        "4": {"key": "eligibility", "name": "Eligibility Criteria"},
        "5": {"key": "calculation", "name": "Calculation Demo"},
        "6": {"key": "application", "name": "How to Apply"}
    }
    
    TOPIC_ORDER = ["1", "2", "3", "4", "5", "6"]  # Suggested order
    
    @staticmethod
    def get_topic_by_number(number: str) -> Optional[Dict]:
        """Get topic by number"""
        return TopicManager.TOPICS.get(number)
    
    @staticmethod
    def get_all_topics() -> List[str]:
        """Get all topic names"""
        return [f"{num}. {info['name']}" for num, info in TopicManager.TOPICS.items()]
    
    @staticmethod
    def get_next_topic(current_number: str) -> Optional[str]:
        """Get next topic in suggested order"""
        try:
            idx = TopicManager.TOPIC_ORDER.index(current_number)
            if idx + 1 < len(TopicManager.TOPIC_ORDER):
                return TopicManager.TOPIC_ORDER[idx + 1]
        except ValueError:
            pass
        return None
    
    @staticmethod
    def get_topic_progress(covered_topics: Set) -> str:
        """Get progress message"""
        total = len(TopicManager.TOPICS)
        covered = len(covered_topics)
        percentage = (covered / total) * 100 if total > 0 else 0
        
        progress_bars = {
            0: "□□□□□□",
            20: "■□□□□□",
            40: "■■□□□□",
            60: "■■■□□□",
            80: "■■■■□□",
            100: "■■■■■■"
        }
        
        # Get closest progress bar
        closest = min(progress_bars.keys(), key=lambda x: abs(x - percentage))
        progress_bar = progress_bars[closest]
        
        return f"Progress: {progress_bar} ({covered}/{total} topics)"
    
    @staticmethod
    def get_suggested_topic(covered_topics: Set) -> Optional[str]:
        """Get suggested next topic"""
        for topic_num in TopicManager.TOPIC_ORDER:
            topic_info = TopicManager.TOPICS[topic_num]
            if topic_info['key'] not in covered_topics:
                return topic_num
        return None

# ----------------------------
# Demo Flow Engine
# ----------------------------
class DemoFlowEngine:
    """✅ Main demo flow engine with all features"""
    
    def __init__(self):
        self.storage = MemoryStorage()
        self.responses = DynamicResponseEngine()
        self.topics = TopicManager()
        
        # Topic keywords for intent detection
        self.topic_keywords = {
            "michu_mizan": ["michu", "mizan", "what is", "introduction", "product"],
            "murabaha": ["murabaha", "cost-plus", "structure", "how it works"],
            "profit_vs_interest": ["profit", "interest", "riba", "difference", "halal"],
            "eligibility": ["eligible", "qualify", "requirements", "who can"],
            "calculation": ["calculate", "how much", "payment", "monthly", "cost"],
            "application": ["apply", "process", "how to", "steps", "procedure"]
        }
    
    def detect_intent(self, text: str) -> Dict[str, Any]:
        """Detect user intent from text"""
        text_lower = text.lower()
        
        # Check for topic numbers
        for num in ["1", "2", "3", "4", "5", "6"]:
            if num in text_lower.split():
                topic_info = self.topics.get_topic_by_number(num)
                if topic_info:
                    return {
                        "type": "topic_selection",
                        "topic": topic_info["key"],
                        "confidence": 1.0,
                        "input": num
                    }
        
        # Check for "pls more" or similar
        if any(phrase in text_lower for phrase in ["pls more", "more please", "more info", "explain more", "details"]):
            return {
                "type": "deep_explanation",
                "confidence": 0.9,
                "input": text
            }
        
        # Check for calculation requests
        if any(word in text_lower for word in ["calculate", "how much", "payment", "monthly"]):
            # Extract numbers
            numbers = re.findall(r'\d+[,\.]?\d*', text)
            if numbers:
                try:
                    amount = float(numbers[0].replace(',', ''))
                    months = 12  # Default
                    if len(numbers) > 1:
                        months = int(numbers[1])
                    return {
                        "type": "calculation",
                        "amount": amount,
                        "months": months,
                        "confidence": 0.8,
                        "input": text
                    }
                except ValueError:
                    pass
        
        # Check for topic keywords
        for topic, keywords in self.topic_keywords.items():
            if any(keyword in text_lower for keyword in keywords):
                return {
                    "type": "topic_keyword",
                    "topic": topic,
                    "confidence": 0.7,
                    "input": text
                }
        
        # Check for greetings
        greetings = ["hi", "hello", "hey", "salam", "assalam", "good morning", "good afternoon"]
        if any(greeting in text_lower for greeting in greetings):
            return {
                "type": "greeting",
                "confidence": 0.9,
                "input": text
            }
        
        # Check for completion
        if any(word in text_lower for word in ["done", "finish", "complete", "end", "stop"]):
            return {
                "type": "completion",
                "confidence": 0.8,
                "input": text
            }
        
        # Default to general response
        return {
            "type": "general",
            "confidence": 0.5,
            "input": text
        }
    
    def is_on_topic(self, text: str, current_topic: str = None) -> bool:
        """Check if text is on-topic"""
        intent = self.detect_intent(text)
        
        # Always on-topic if it's a topic selection, deep explanation, or calculation
        if intent["type"] in ["topic_selection", "deep_explanation", "calculation", "greeting", "completion"]:
            return True
        
        # Check if it matches any topic keyword
        if intent["type"] == "topic_keyword":
            return True
        
        # Check for numbers 1-6 (topic selections)
        if any(str(i) in text.split() for i in range(1, 7)):
            return True
        
        # Check for demo-related keywords
        demo_keywords = ["demo", "finance", "bank", "islamic", "sharia", "halal", "loan", "murabaha", "profit", "interest"]
        if any(keyword in text.lower() for keyword in demo_keywords):
            return True
        
        return False
    
    def process_user_input(self, user_id: int, text: str) -> Dict[str, Any]:
        """Process user input and determine response"""
        user = self.storage.get_user(user_id)
        
        # ✅ Increment question count
        question_count = self.storage.increment_question_count(user_id)
        
        # ✅ Check if reached max questions
        if question_count >= Config.MAX_QUESTIONS:
            return {
                "action": "complete_demo",
                "message": self.responses.get_completion_message(question_count),
                "data": {"question_count": question_count}
            }
        
        # ✅ Check if off-topic
        if not self.is_on_topic(text):
            off_topic_count = self.storage.increment_off_topic(user_id)
            
            if off_topic_count >= Config.OFF_TOPIC_LIMIT:
                return {
                    "action": "exit_demo",
                    "message": self.responses.get_exit_message(),
                    "data": {"off_topic_count": off_topic_count}
                }
            else:
                return {
                    "action": "off_topic_warning",
                    "message": self.responses.get_off_topic_response(),
                    "data": {"off_topic_count": off_topic_count}
                }
        
        # Reset off-topic counter if on-topic
        self.storage.reset_off_topic(user_id)
        
        # Detect intent
        intent = self.detect_intent(text)
        
        # Process based on intent type
        if intent["type"] == "topic_selection":
            topic = intent["topic"]
            self.storage.mark_topic_covered(user_id, topic)
            
            # Check if this completes all topics
            covered = self.storage.get_topics_covered(user_id)
            if len(covered) >= len(self.topics.TOPICS) and Config.DEMO_COMPLETION_BONUS:
                return {
                    "action": "complete_demo",
                    "message": "🎉 **All Topics Covered!** You've completed the full demo!\n\n" + 
                              self.responses.get_completion_message(question_count),
                    "data": {"topic": topic, "question_count": question_count}
                }
            
            return {
                "action": "show_topic",
                "message": self.responses.get_topic_response(topic, include_prompt=True),
                "data": {"topic": topic, "question_count": question_count}
            }
        
        elif intent["type"] == "deep_explanation":
            # Check if we have a current topic
            deep_state = self.storage.get_deep_explanation(user_id)
            if deep_state:
                return {
                    "action": "show_deep_explanation",
                    "message": self.responses.get_deep_explanation(deep_state['topic']),
                    "data": {"topic": deep_state['topic'], "level": deep_state['level']}
                }
            else:
                # Suggest choosing a topic first
                return {
                    "action": "suggest_topic",
                    "message": "First choose a topic (1-6), then I can give you more details!",
                    "data": {}
                }
        
        elif intent["type"] == "calculation":
            # Store calculation state
            self.storage.set_deep_explanation(user_id, "calculation")
            
            # Perform calculation
            calc = self.responses.calculate_murabaha(intent["amount"], intent["months"])
            
            return {
                "action": "show_calculation",
                "message": self.responses.format_calculation(calc),
                "data": {"calculation": calc, "question_count": question_count}
            }
        
        elif intent["type"] == "greeting":
            # Return to main menu
            return {
                "action": "show_main_menu",
                "message": self.responses.get_main_menu(),
                "data": {"question_count": question_count}
            }
        
        elif intent["type"] == "completion":
            # User wants to complete
            return {
                "action": "complete_demo",
                "message": self.responses.get_completion_message(question_count),
                "data": {"question_count": question_count}
            }
        
        else:
            # General response - show main menu
            return {
                "action": "show_main_menu",
                "message": self.responses.get_main_menu(),
                "data": {"question_count": question_count}
            }
    
    def start_demo(self, user_id: int) -> Dict[str, Any]:
        """Start the demo"""
        self.storage.reset_question_count(user_id)
        self.storage.reset_off_topic(user_id)
        
        return {
            "action": "show_welcome",
            "message": self.responses.get_random_greeting() + "\n\n" + self.responses.get_main_menu(),
            "data": {"question_count": 0}
        }
    
    def get_progress(self, user_id: int) -> str:
        """Get user progress"""
        covered = self.storage.get_topics_covered(user_id)
        question_count = self.storage.get_question_count(user_id)
        
        progress = self.topics.get_topic_progress(covered)
        remaining = Config.MAX_QUESTIONS - question_count
        
        return f"{progress}\nQuestions remaining: {remaining}/{Config.MAX_QUESTIONS}"
    
    def reset_user(self, user_id: int):
        """Reset user session"""
        self.storage.reset_question_count(user_id)
        self.storage.reset_off_topic(user_id)
        self.storage.clear_deep_explanation(user_id)
        self.storage.clear_demo_state(user_id)

# ----------------------------
# Bot Handlers
# ----------------------------
class DemoBotHandlers:
    """Telegram bot handlers for the demo"""
    
    def __init__(self):
        self.engine = DemoFlowEngine()
        self.active_users = set()
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """✅ Clean demo flow start"""
        user = update.effective_user
        
        # Reset user session
        self.engine.reset_user(user.id)
        
        # Start demo
        result = self.engine.start_demo(user.id)
        
        await update.message.reply_text(result["message"])
        
        # Add welcome message to conversation
        self.engine.storage.add_conversation(user.id, "bot", result["message"])
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle all user messages"""
        user = update.effective_user
        user_input = update.message.text
        
        # Add user message to conversation
        self.engine.storage.add_conversation(user.id, "user", user_input)
        
        # Process input
        result = self.engine.process_user_input(user.id, user_input)
        
        # Handle different actions
        if result["action"] == "complete_demo":
            response = result["message"] + "\n\nType /start to begin a new demo!"
            await update.message.reply_text(response)
            
            # Mark demo as completed
            self.engine.storage.update_user(user.id, {"demo_completed": True})
        
        elif result["action"] == "exit_demo":
            await update.message.reply_text(result["message"])
        
        elif result["action"] == "off_topic_warning":
            warning = result["message"]
            
            # Add progress reminder
            progress = self.engine.get_progress(user.id)
            warning += f"\n\n{progress}"
            
            await update.message.reply_text(warning)
        
        elif result["action"] == "show_welcome":
            await update.message.reply_text(result["message"])
        
        elif result["action"] == "show_main_menu":
            # Add progress to main menu
            menu = result["message"]
            progress = self.engine.get_progress(user.id)
            
            response = f"{menu}\n\n{progress}"
            await update.message.reply_text(response)
        
        elif result["action"] == "show_topic":
            # Store topic for potential deep explanation
            topic = result["data"]["topic"]
            self.engine.storage.set_deep_explanation(user.id, topic)
            
            # Add progress
            response = result["message"]
            progress = self.engine.get_progress(user.id)
            
            response += f"\n\n{progress}"
            
            await update.message.reply_text(response)
        
        elif result["action"] == "show_deep_explanation":
            await update.message.reply_text(result["message"])
        
        elif result["action"] == "show_calculation":
            # Add follow-up suggestion
            response = result["message"]
            example_amount, example_months, example_payment = self.engine.responses.get_random_calculation_example()
            
            response += f"\n\n💡 Example: LKR {example_amount} for {example_months} months = LKR {example_payment}/month"
            response += f"\n\nTry your own: 'Calculate 75000 for 24 months'"
            
            await update.message.reply_text(response)
        
        elif result["action"] == "suggest_topic":
            await update.message.reply_text(result["message"])
        
        # Add bot response to conversation
        if result["action"] not in ["complete_demo", "exit_demo"]:
            self.engine.storage.add_conversation(user.id, "bot", result["message"])
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Help command"""
        help_text = """
🤖 **Michu-Mizan Islamic Finance Demo Bot**

**Features:**
✅ No Database - Everything in memory
✅ Guided Demo Flow - Step-by-step learning
✅ Auto Exit - After 3 off-topic messages
✅ Deep Explanations - Type 'pls more' for details
✅ 10 Question Limit - Auto completion
✅ Clean Interface - Easy to use

**How to Use:**
1. Type /start to begin
2. Choose topics (1-6)
3. Type 'pls more' for detailed explanations
4. Try calculations: 'Calculate 50000 for 12 months'
5. Complete all topics or reach 10 questions

**Demo Topics:**
1. What is Michu-Mizan?
2. Murabaha Explained
3. Profit vs Interest
4. Eligibility Criteria
5. Calculation Demo
6. How to Apply

**Tip:** Stay on topic to complete the demo successfully!
"""
        await update.message.reply_text(help_text)
    
    async def progress_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Check progress"""
        user = update.effective_user
        progress = self.engine.get_progress(user.id)
        
        await update.message.reply_text(f"📊 **Your Progress**\n\n{progress}")
    
    async def reset_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Reset demo"""
        user = update.effective_user
        self.engine.reset_user(user.id)
        
        await update.message.reply_text("🔄 Demo reset! Type /start to begin fresh.")

# ----------------------------
# Main Application
# ----------------------------
def main():
    """Main application setup"""
    BOT_TOKEN = os.getenv('BOT_TOKEN')
    if not BOT_TOKEN:
        print("❌ BOT_TOKEN not found in .env file")
        print("💡 Create a .env file with: BOT_TOKEN=your_bot_token_here")
        return
    
    try:
        print("=" * 50)
        print("🏦 MICHU-MIZAN ISLAMIC FINANCE DEMO BOT")
        print("=" * 50)
        print("\n✅ ALL FEATURES ENABLED:")
        print("   • No Database - In-memory only")
        print("   • In-memory loop with state management")
        print("   • Auto exit after 3 off-topic messages")
        print("   • 'pls more' for deep explanations")
        print("   • 10 questions → auto completion")
        print("   • Clean guided demo flow")
        print("\n🚀 Starting bot...")
        
        # Create handlers
        handlers = DemoBotHandlers()
        
        # Create application
        application = Application.builder().token(BOT_TOKEN).build()
        
        # Add handlers
        application.add_handler(CommandHandler("start", handlers.start_command))
        application.add_handler(CommandHandler("help", handlers.help_command))
        application.add_handler(CommandHandler("progress", handlers.progress_command))
        application.add_handler(CommandHandler("reset", handlers.reset_command))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.handle_message))
        
        print("\n✅ Bot setup complete!")
        print("\n🎯 DEMO FLOW:")
        print("   1. User types /start")
        print("   2. Sees main menu with 6 topics")
        print("   3. Chooses topics (1-6)")
        print("   4. Types 'pls more' for details")
        print("   5. Tries calculations")
        print("   6. Completes after 10 questions or all topics")
        print("\n📊 Success Metrics:")
        print("   • Completion rate: Users finishing demo")
        print("   • Topic coverage: How many topics explored")
        print("   • Engagement: Questions per session")
        print("\n🚀 Starting polling...")
        
        application.run_polling(
            poll_interval=1.0,
            timeout=10,
            drop_pending_updates=True
        )
        
    except Exception as e:
        logger.critical(f"Failed to start bot: {e}")
        print(f"💥 ERROR: {e}")

# ----------------------------
# Quick Test Function
# ----------------------------
def test_demo_flow():
    """Test the demo flow without Telegram"""
    print("\n🧪 TESTING DEMO FLOW...\n")
    
    engine = DemoFlowEngine()
    
    # Simulate user interactions
    test_user_id = 999999
    
    print("1. Starting demo...")
    result = engine.start_demo(test_user_id)
    print(f"   Response: {result['message'][:100]}...\n")
    
    print("2. Selecting topic 1...")
    result = engine.process_user_input(test_user_id, "1")
    print(f"   Response: {result['message'][:100]}...\n")
    
    print("3. Requesting deep explanation...")
    result = engine.process_user_input(test_user_id, "pls more")
    print(f"   Response: {result['message'][:100]}...\n")
    
    print("4. Trying calculation...")
    result = engine.process_user_input(test_user_id, "calculate 50000")
    print(f"   Response: {result['message'][:100]}...\n")
    
    print("5. Checking progress...")
    progress = engine.get_progress(test_user_id)
    print(f"   Progress: {progress}\n")
    
    print("✅ Demo flow test complete!")

if __name__ == "__main__":
    # Uncomment to test flow without Telegram
    # test_demo_flow()
    
    # Start the bot
    main()
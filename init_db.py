import sqlite3

conn = sqlite3.connect("michu.db")
cursor = conn.cursor()

# Users table
cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT, 
    telegram_id INTEGER UNIQUE,
    username TEXT,
    first_name TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
)
""")

# Messages table (with concern_type)
cursor.execute("""
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER,
    user_message TEXT,
    bot_reply TEXT,
    concern_type TEXT DEFAULT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (telegram_id) REFERENCES users(telegram_id)
)
""")

# Loan products table
cursor.execute("""
CREATE TABLE IF NOT EXISTS loan_products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE,
    description TEXT,
    interest_rate REAL,
    min_amount REAL,
    max_amount REAL,
    duration_months INTEGER
)
""")

# User loan requests / queries
cursor.execute("""
CREATE TABLE IF NOT EXISTS user_loans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER,
    loan_product_id INTEGER,
    amount REAL,
    status TEXT DEFAULT 'pending',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (telegram_id) REFERENCES users(telegram_id),
    FOREIGN KEY (loan_product_id) REFERENCES loan_products(id)
)
""")

conn.commit()
conn.close()

print("✅ Database initialized successfully!")

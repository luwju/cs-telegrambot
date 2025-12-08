import os
import sqlite3

# Remove old DB if exists
if os.path.exists("michu.db"):
    os.remove("michu.db")
    print("Old database deleted.")

# Create new DB
conn = sqlite3.connect("michu.db")
cursor = conn.cursor()

# Users table
cursor.execute("""
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER UNIQUE,
    username TEXT,
    first_name TEXT,
    phone TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
)
""")

# Messages table
cursor.execute("""
CREATE TABLE messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER,
    user_message TEXT,
    bot_reply TEXT,
    concern_type TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
)
""")

# FAQ table
cursor.execute("""
CREATE TABLE faq (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question TEXT UNIQUE,
    answer TEXT,
    category TEXT
)
""")

# Loan products table
cursor.execute("""
CREATE TABLE loan_products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE,
    description TEXT,
    interest_rate REAL,
    min_amount REAL,
    max_amount REAL,
    duration INTEGER,
    requirements TEXT
)
""")

# User loans table
cursor.execute("""
CREATE TABLE user_loans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER,
    loan_product_id INTEGER,
    amount REAL,
    status TEXT DEFAULT 'requested',
    requested_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (telegram_id) REFERENCES users (telegram_id),
    FOREIGN KEY (loan_product_id) REFERENCES loan_products (id)
)
""")

# Insert loan products
cursor.execute("""
INSERT INTO loan_products (name, description, interest_rate, min_amount, max_amount, duration, requirements)
VALUES 
('Michu', 'Business development loan for SMEs', 8.5, 50000, 5000000, 60, 'Business registration, 2 years financial statements'),
('Mizan', 'Personal loan for employees', 12.0, 10000, 1000000, 36, 'Employment proof, 3 months payslips')
""")

# Insert FAQs
cursor.execute("""
INSERT INTO faq (question, answer, category)
VALUES 
('What is Michu loan?', 'Michu is a business development loan for SMEs with competitive interest rates and flexible repayment terms.', 'loan'),
('What is Mizan loan?', 'Mizan is a personal loan designed for salaried employees with straightforward documentation.', 'loan'),
('What are the requirements?', 'Requirements vary by loan type. Business loans need business registration, while personal loans need employment proof.', 'general'),
('How to apply?', 'You can start by providing your basic information and desired loan amount. I will guide you.', 'application'),
('What is the interest rate?', 'Michu has 8.5% interest, Mizan has 12%.', 'loan'),
('How long does approval take?', 'Loan approval takes 3–5 business days.', 'application')
""")

conn.commit()
conn.close()

print("✅ Database recreated successfully!")

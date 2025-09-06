# file: seed.py
import sqlite3, os
from werkzeug.security import generate_password_hash

# database file (inside app folder)
DB = os.path.join('app', 'ecofinds.db')
conn = sqlite3.connect(DB)
cur = conn.cursor()

# ✅ Add demo user
try:
    cur.execute(
        "INSERT INTO users (email, password_hash, username) VALUES (?, ?, ?)",
        ("demo@ecofinds.test", generate_password_hash("demo123"), "DemoUser")
    )
except Exception:
    pass  # if already exists, skip

# ✅ Get demo user's id
user_id = cur.execute(
    "SELECT id FROM users WHERE email=?", ("demo@ecofinds.test",)
).fetchone()

if user_id:
    uid = user_id[0]
    sample = [
        (
            uid,
            "Used DSLR Camera",
            "Good condition DSLR with 18-55mm kit lens.",
            "Electronics",
            12000.0,
            "https://picsum.photos/seed/dslr/600/400"
        ),
        (
            uid,
            "Wooden Coffee Table",
            "Solid wood, minor scratches",
            "Furniture",
            3500.0,
            "https://picsum.photos/seed/table/600/400"
        ),
        (
            uid,
            "Data Structures Book",
            "Like new, good for interview prep",
            "Books",
            500.0,
            "https://picsum.photos/seed/book/600/400"
        ),
        (
            uid,
            "Mountain Bike",
            "Well maintained, 21-gear bicycle.",
            "Sports",
            7500.0,
            "https://picsum.photos/seed/bike/600/400"
        ),
        (
            uid,
            "Bluetooth Speaker",
            "Portable JBL speaker, great sound.",
            "Electronics",
            2500.0,
            "https://picsum.photos/seed/speaker/600/400"
        )
    ]

    # ✅ Insert products if they don’t already exist
    for p in sample:
        try:
            cur.execute(
                "INSERT INTO products (user_id, title, description, category, price, image_url) VALUES (?, ?, ?, ?, ?, ?)",
                p
            )
        except Exception:
            pass

conn.commit()
conn.close()

print("✅ Seed done. Demo user: demo@ecofinds.test / demo123")

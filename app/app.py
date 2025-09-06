from flask import Flask, render_template, request, redirect, url_for, session, flash, g
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(os.path.dirname(BASE_DIR), 'ecofinds.db')

def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
        g.db.row_factory = sqlite3.Row
    return g.db

def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()

def init_db():
    db = get_db()
    db.executescript('''
    PRAGMA foreign_keys=ON;
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        username TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        description TEXT,
        category TEXT,
        price REAL NOT NULL,
        image_url TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS cart_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        qty INTEGER NOT NULL DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
        UNIQUE(user_id, product_id)
    );
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        qty INTEGER NOT NULL DEFAULT 1,
        price_at_purchase REAL NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
    );
    ''')
    db.commit()

def create_app():
    app = Flask(__name__, static_folder='static', template_folder='templates')
    app.secret_key = os.environ.get('FLASK_SECRET_KEY', 'dev-secret-change-me')

    @app.before_request
    def before_request():
        init_db()

    @app.teardown_appcontext
    def teardown_db(exception):
        close_db()

    def current_user():
        uid = session.get('user_id')
        if not uid: return None
        db = get_db()
        return db.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()

    def login_required():
        if not session.get('user_id'):
            flash('Please log in to continue.', 'warning')
            return redirect(url_for('login'))

    # ---------- Auth ----------
    @app.route('/signup', methods=['GET','POST'])
    def signup():
        if request.method == 'POST':
            email = request.form['email'].strip().lower()
            password = request.form['password']
            if not email or not password:
                flash('Email and password are required.', 'danger')
                return render_template('signup.html')
            db = get_db()
            try:
                db.execute('INSERT INTO users (email, password_hash) VALUES (?,?)',
                           (email, generate_password_hash(password)))
                db.commit()
                flash('Account created. Please log in.', 'success')
                return redirect(url_for('login'))
            except sqlite3.IntegrityError:
                flash('Email already registered.', 'danger')
        return render_template('signup.html')

    @app.route('/login', methods=['GET','POST'])
    def login():
        if request.method == 'POST':
            email = request.form['email'].strip().lower()
            password = request.form['password']
            db = get_db()
            user = db.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone()
            if user and check_password_hash(user['password_hash'], password):
                session['user_id'] = user['id']
                flash('Welcome back!', 'success')
                return redirect(url_for('feed'))
            flash('Invalid credentials.', 'danger')
        return render_template('login.html')

    @app.route('/logout')
    def logout():
        session.clear()
        flash('Logged out.', 'info')
        return redirect(url_for('login'))

    # ---------- Dashboard ----------
    @app.route('/dashboard', methods=['GET','POST'])
    def dashboard():
        if not session.get('user_id'):
            return login_required() or ''
        db = get_db()
        user = current_user()
        if request.method == 'POST':
            username = request.form['username'].strip()
            db.execute('UPDATE users SET username=? WHERE id=?', (username, user['id']))
            db.commit()
            flash('Profile updated.', 'success')
            return redirect(url_for('dashboard'))
        return render_template('dashboard.html', user=user)

    # ---------- Feed ----------
    @app.route('/')
    def feed():
        db = get_db()
        q = request.args.get('q','').strip()
        cat = request.args.get('category','').strip()
        sql = 'SELECT p.*, u.username FROM products p JOIN users u ON p.user_id=u.id WHERE 1=1'
        params = []
        if q:
            sql += ' AND LOWER(p.title) LIKE ?'
            params.append(f'%{q.lower()}%')
        if cat:
            sql += ' AND p.category = ?'
            params.append(cat)
        sql += ' ORDER BY p.created_at DESC'
        products = db.execute(sql, params).fetchall()
        categories = [row['category'] for row in db.execute('SELECT DISTINCT category FROM products WHERE category IS NOT NULL AND category!=""').fetchall()]
        return render_template('feed.html', products=products, q=q, category=cat, categories=categories, me=current_user())

    # ---------- Products ----------
    @app.route('/product/new', methods=['GET','POST'])
    def product_new():
        if not session.get('user_id'):
            return login_required() or ''
        db = get_db()
        if request.method == 'POST':
            title = request.form['title'].strip()
            category = request.form['category'].strip()
            description = request.form['description'].strip()
            price = float(request.form['price'] or 0)
            image_url = request.form['image_url'].strip() or 'https://picsum.photos/seed/ecofinds/600/400'
            if not title or price <= 0:
                flash('Title and positive price are required.', 'danger')
                return render_template('add_product.html')
            db.execute('INSERT INTO products (user_id,title,description,category,price,image_url) VALUES (?,?,?,?,?,?)',
                       (session['user_id'], title, description, category, price, image_url))
            db.commit()
            flash('Product listed!', 'success')
            return redirect(url_for('my_listings'))
        return render_template('add_product.html')

    @app.route('/my-listings')
    def my_listings():
        if not session.get('user_id'):
            return login_required() or ''
        db = get_db()
        items = db.execute('SELECT * FROM products WHERE user_id=? ORDER BY created_at DESC', (session['user_id'],)).fetchall()
        return render_template('my_listings.html', products=items)

    @app.route('/product/<int:pid>')
    def product_detail(pid):
        db = get_db()
        p = db.execute('SELECT p.*, u.username FROM products p JOIN users u ON p.user_id=u.id WHERE p.id=?', (pid,)).fetchone()
        if not p:
            flash('Product not found.', 'warning')
            return redirect(url_for('feed'))
        me = current_user()
        return render_template('product_detail.html', p=p, me=me)

    @app.route('/product/<int:pid>/edit', methods=['GET','POST'])
    def product_edit(pid):
        if not session.get('user_id'):
            return login_required() or ''
        db = get_db()
        p = db.execute('SELECT * FROM products WHERE id=? AND user_id=?', (pid, session['user_id'])).fetchone()
        if not p:
            flash('Not found or not yours.', 'danger')
            return redirect(url_for('my_listings'))
        if request.method == 'POST':
            title = request.form['title'].strip()
            category = request.form['category'].strip()
            description = request.form['description'].strip()
            price = float(request.form['price'] or 0)
            image_url = request.form['image_url'].strip() or 'https://picsum.photos/seed/ecofinds/600/400'
            db.execute('UPDATE products SET title=?, description=?, category=?, price=?, image_url=? WHERE id=?',
                       (title, description, category, price, image_url, pid))
            db.commit()
            flash('Updated.', 'success')
            return redirect(url_for('my_listings'))
        return render_template('add_product.html', p=p, editing=True)

    @app.route('/product/<int:pid>/delete', methods=['POST'])
    def product_delete(pid):
        if not session.get('user_id'):
            return login_required() or ''
        db = get_db()
        db.execute('DELETE FROM products WHERE id=? AND user_id=?', (pid, session['user_id']))
        db.commit()
        flash('Deleted.', 'info')
        return redirect(url_for('my_listings'))

    # ---------- Cart ----------
    @app.route('/cart')
    def cart():
        if not session.get('user_id'):
            return login_required() or ''
        db = get_db()
        rows = db.execute('''
            SELECT ci.*, p.title, p.price, p.image_url FROM cart_items ci
            JOIN products p ON ci.product_id = p.id
            WHERE ci.user_id=?
        ''', (session['user_id'],)).fetchall()
        total = sum(r['price'] * r['qty'] for r in rows)
        return render_template('cart.html', items=rows, total=total)

    @app.route('/cart/add/<int:pid>', methods=['POST'])
    def cart_add(pid):
        if not session.get('user_id'):
            return login_required() or ''
        db = get_db()
        owner = db.execute('SELECT user_id FROM products WHERE id=?', (pid,)).fetchone()
        if not owner:
            flash('Product not found.', 'warning')
            return redirect(url_for('feed'))
        if owner['user_id'] == session['user_id']:
            flash('You cannot add your own product to cart.', 'warning')
            return redirect(url_for('product_detail', pid=pid))
        try:
            db.execute('INSERT INTO cart_items (user_id, product_id, qty) VALUES (?,?,1)', (session['user_id'], pid))
        except sqlite3.IntegrityError:
            db.execute('UPDATE cart_items SET qty = qty + 1 WHERE user_id=? AND product_id=?', (session['user_id'], pid))
        db.commit()
        flash('Added to cart.', 'success')
        return redirect(url_for('cart'))

    @app.route('/cart/remove/<int:cid>', methods=['POST'])
    def cart_remove(cid):
        if not session.get('user_id'):
            return login_required() or ''
        db = get_db()
        db.execute('DELETE FROM cart_items WHERE id=? AND user_id=?', (cid, session['user_id']))
        db.commit()
        flash('Removed from cart.', 'info')
        return redirect(url_for('cart'))

    @app.route('/checkout', methods=['POST'])
    def checkout():
        if not session.get('user_id'):
            return login_required() or ''
        db = get_db()
        items = db.execute('''
            SELECT ci.*, p.price FROM cart_items ci JOIN products p ON ci.product_id=p.id
            WHERE ci.user_id=?
        ''', (session['user_id'],)).fetchall()
        if not items:
            flash('Cart is empty.', 'warning')
            return redirect(url_for('cart'))
        cur = db.execute('INSERT INTO orders (user_id) VALUES (?)', (session['user_id'],))
        order_id = cur.lastrowid
        for it in items:
            db.execute('INSERT INTO order_items (order_id, product_id, qty, price_at_purchase) VALUES (?,?,?,?)',
                       (order_id, it['product_id'], it['qty'], it['price']))
        db.execute('DELETE FROM cart_items WHERE user_id=?', (session['user_id'],))
        db.commit()
        flash('Purchase complete!', 'success')
        return redirect(url_for('purchases'))

    @app.route('/purchases')
    def purchases():
        if not session.get('user_id'):
            return login_required() or ''
        db = get_db()
        orders = db.execute('SELECT * FROM orders WHERE user_id=? ORDER BY created_at DESC', (session['user_id'],)).fetchall()
        items = db.execute('''
            SELECT oi.*, p.title, p.image_url FROM order_items oi
            JOIN products p ON oi.product_id=p.id
            WHERE oi.order_id IN (SELECT id FROM orders WHERE user_id=?)
            ORDER BY oi.id DESC
        ''', (session['user_id'],)).fetchall()
        by_order = {}
        for it in items:
            by_order.setdefault(it['order_id'], []).append(it)
        return render_template('purchases.html', orders=orders, by_order=by_order)

    @app.route('/about')
    def about():
        return render_template('about.html')

    return app

app=create_app()
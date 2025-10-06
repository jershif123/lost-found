from flask import Flask, render_template, request, redirect, url_for, session, flash
import csv, os, hashlib, uuid
from datetime import datetime

app = Flask(__name__)
app.secret_key = "replace_this_with_a_random_secret"

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
USERS_CSV = os.path.join(DATA_DIR, "users.csv")
LOST_CSV = os.path.join(DATA_DIR, "lost_items.csv")
FOUND_CSV = os.path.join(DATA_DIR, "found_items.csv")

os.makedirs(DATA_DIR, exist_ok=True)

def ensure_csv(path, headers):
    if not os.path.exists(path):
        with open(path, "w", newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(headers)

ensure_csv(USERS_CSV, ["user_id", "name", "email", "password_hash", "phone", "created_at"])
ensure_csv(LOST_CSV, ["report_id", "user_id", "item_name", "category", "location", "date", "description", "created_at"])
ensure_csv(FOUND_CSV, ["report_id", "user_id", "item_name", "category", "location", "date", "description", "created_at"])

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def read_csv(path):
    with open(path, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        return list(reader)

def append_csv(path, row: dict):
    with open(path, 'a', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=row.keys())
        writer.writerow(row)

@app.route('/')
def home():
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name').strip()
        email = request.form.get('email').strip().lower()
        password = request.form.get('password')
        phone = request.form.get('phone', '').strip()

        users = read_csv(USERS_CSV)
        if any(u['email'] == email for u in users):
            flash('Email already registered', 'danger')
            return redirect(url_for('register'))

        user_id = str(uuid.uuid4())
        created_at = datetime.utcnow().isoformat()
        append_csv(USERS_CSV, {
            'user_id': user_id,
            'name': name,
            'email': email,
            'password_hash': hash_password(password),
            'phone': phone,
            'created_at': created_at
        })
        flash('Registration successful. Please login.', 'success')
        return redirect(url_for('home'))

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email').strip().lower()
        password = request.form.get('password')
        password_hash = hash_password(password)

        users = read_csv(USERS_CSV)
        for u in users:
            if u['email'] == email and u['password_hash'] == password_hash:
                session['user_id'] = u['user_id']
                session['name'] = u['name']
                flash('Welcome, ' + u['name'], 'success')
                return redirect(url_for('dashboard'))
        flash('Invalid credentials', 'danger')
        return redirect(url_for('home'))
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out', 'info')
    return redirect(url_for('home'))

def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login first', 'warning')
            return redirect(url_for('home'))
        return f(*args, **kwargs)
    return decorated

@app.route('/dashboard')
@login_required
def dashboard():
    user_id = session['user_id']
    lost = [r for r in read_csv(LOST_CSV) if r['user_id'] == user_id]
    found = [r for r in read_csv(FOUND_CSV) if r['user_id'] == user_id]
    return render_template('dashboard.html', lost=lost, found=found)

@app.route('/report_lost', methods=['GET', 'POST'])
@login_required
def report_lost():
    if request.method == 'POST':
        user_id = session['user_id']
        item_name = request.form.get('item_name').strip()
        category = request.form.get('category').strip()
        location = request.form.get('location').strip()
        date = request.form.get('date').strip()
        description = request.form.get('description').strip()

        report = {
            'report_id': str(uuid.uuid4()),
            'user_id': user_id,
            'item_name': item_name,
            'category': category,
            'location': location,
            'date': date,
            'description': description,
            'created_at': datetime.utcnow().isoformat()
        }
        append_csv(LOST_CSV, report)

        found_items = read_csv(FOUND_CSV)
        matches = [f for f in found_items if f['item_name'].lower() == item_name.lower() and f['category'].lower() == category.lower()]
        if matches:
            flash(f'Possible match found! Check Search page. ({len(matches)} match(es))', 'info')
        else:
            flash('Lost item reported successfully', 'success')
        return redirect(url_for('dashboard'))
    return render_template('report_lost.html')

@app.route('/report_found', methods=['GET', 'POST'])
@login_required
def report_found():
    if request.method == 'POST':
        user_id = session['user_id']
        item_name = request.form.get('item_name').strip()
        category = request.form.get('category').strip()
        location = request.form.get('location').strip()
        date = request.form.get('date').strip()
        description = request.form.get('description').strip()

        report = {
            'report_id': str(uuid.uuid4()),
            'user_id': user_id,
            'item_name': item_name,
            'category': category,
            'location': location,
            'date': date,
            'description': description,
            'created_at': datetime.utcnow().isoformat()
        }
        append_csv(FOUND_CSV, report)

        lost_items = read_csv(LOST_CSV)
        matches = [l for l in lost_items if l['item_name'].lower() == item_name.lower() and l['category'].lower() == category.lower()]
        if matches:
            flash(f'Possible match found! Check Search page. ({len(matches)} match(es))', 'info')
        else:
            flash('Found item reported successfully', 'success')
        return redirect(url_for('dashboard'))
    return render_template('report_found.html')

@app.route('/search', methods=['GET', 'POST'])
@login_required
def search():
    results = {'lost': [], 'found': []}
    query = {}
    if request.method == 'POST':
        item_name = request.form.get('item_name', '').strip()
        category = request.form.get('category', '').strip()
        location = request.form.get('location', '').strip()
        date = request.form.get('date', '').strip()

        def match_row(r):
            if item_name and item_name.lower() not in r['item_name'].lower():
                return False
            if category and category.lower() != r['category'].lower():
                return False
            if location and location.lower() not in r['location'].lower():
                return False
            if date and date != r['date']:
                return False
            return True

        lost_items = read_csv(LOST_CSV)
        found_items = read_csv(FOUND_CSV)
        results['lost'] = [r for r in lost_items if match_row(r)]
        results['found'] = [r for r in found_items if match_row(r)]
        query = {'item_name': item_name, 'category': category, 'location': location, 'date': date}

    return render_template('search.html', results=results, query=query)

if __name__ == '__main__':
    app.run(debug=True)


@app.route('/dashboard')
@login_required
def dashboard():
    user_id = session['user_id']
    # user's own reports
    lost = [r for r in read_csv(LOST_CSV) if r['user_id'] == user_id]
    found = [r for r in read_csv(FOUND_CSV) if r['user_id'] == user_id]
    # community recent lost items (other users) - show latest 10
    all_lost = read_csv(LOST_CSV)
    community_lost = [r for r in reversed(all_lost) if r['user_id'] != user_id]
    community_lost = community_lost[:10]
    return render_template('dashboard.html', lost=lost, found=found, community_lost=community_lost)

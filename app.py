from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_cors import CORS
import sqlite3
import os
import requests
import logging
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from datetime import datetime
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
import ipaddress
import socket

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'default-dev-key-change-it')
CORS(app)

# Database setup
DATABASE = os.getenv('DATABASE_URL', 'linktree.db')


def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def get_metadata(url):
    """Fetch title, icon, and description from a URL"""
    try:
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url
            
        # SSRF Protection: Prevent fetching internal/private network resources
        parsed_url = urlparse(url)
        hostname = parsed_url.hostname
        if not hostname:
            return None
            
        try:
            # Resolve the hostname and check the IP
            ip_addr = socket.gethostbyname(hostname)
            ip_obj = ipaddress.ip_address(ip_addr)
            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_multicast:
                logging.warning(f"SSRF attempt blocked for: {url} (IP: {ip_addr})")
                return None
        except Exception:
            return None

        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        # Resource Limits: Use stream=True and limit the download size to 1MB
        response = requests.get(url, headers=headers, timeout=5, stream=True)
        response.raise_for_status()
        
        content = b""
        max_size = 1024 * 1024 # 1MB limit
        for chunk in response.iter_content(chunk_size=8192):
            content += chunk
            if len(content) > max_size:
                response.close()
                break
        
        soup = BeautifulSoup(content, 'html.parser')
        
        # Get Title
        title = soup.title.string if soup.title else ""
        if not title:
            og_title = soup.find('meta', property='og:title')
            title = og_title['content'] if og_title else ""
        if not title:
            title = urlparse(url).netloc
            
        # Get Favicon
        icon = None
        icon_tags = soup.find_all('link', rel=lambda x: x and 'icon' in x.lower())
        
        # Scoring system for icons to pick the most specific one
        best_score = -1
        for tag in icon_tags:
            href = tag.get('href')
            if not href: continue
            
            full_url = urljoin(url, href)
            score = 0
            rel = [r.lower() for r in tag.get('rel', [])]
            
            # Prefer 'icon' over 'shortcut icon'
            if 'shortcut' in rel: score += 1
            if 'icon' in rel: score += 2
            if 'apple-touch-icon' in rel: score += 5
            
            # Specific domain prioritization (e.g., Google Sheets)
            path = urlparse(url).path.lower()
            if 'spreadsheets' in path and 'spreadsheets' in full_url.lower(): score += 10
            if 'document' in path and 'documents' in full_url.lower(): score += 10
            if 'presentation' in path and 'presentation' in full_url.lower(): score += 10
            
            if score > best_score:
                best_score = score
                icon = full_url
                    
        if not icon:
            og_image = soup.find('meta', property='og:image')
            if og_image:
                icon = og_image['content']
                
        if not icon:
            icon = urljoin(url, '/favicon.ico')
            
        # Get Description
        description = ""
        desc_tag = soup.find('meta', attrs={'name': 'description'})
        if desc_tag:
            description = desc_tag.get('content', '')
        if not description:
            og_desc = soup.find('meta', property='og:description')
            if og_desc:
                description = og_desc.get('content', '')
                
        return {
            'title': title.strip() if title else "",
            'icon': icon,
            'description': description.strip() if description else ""
        }
    except Exception as e:
        print(f"Error fetching metadata for {url}: {e}")
        return None

def init_db():
    """Initialize database with tables and default admin"""
    if not os.path.exists(DATABASE):
        conn = get_db_connection()
        c = conn.cursor()
        
        # Create admin table
        c.execute('''CREATE TABLE admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )''')
        
        # Create settings table
        c.execute('''CREATE TABLE settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            logo_url TEXT,
            site_title TEXT DEFAULT 'Your Linktree',
            site_subtitle TEXT DEFAULT 'Linktree'
        )''')
        
        # Create links table
        c.execute('''CREATE TABLE links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            url TEXT NOT NULL,
            icon TEXT NOT NULL,
            card_bg TEXT NOT NULL,
            icon_color TEXT NOT NULL,
            description TEXT,
            position INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )''')
        
        # Insert default admin (username: admin, password: alooparatha)
        hashed_pw = generate_password_hash('alooparatha')
        c.execute('INSERT INTO admins (username, password) VALUES (?, ?)', 
                  ('admin', hashed_pw))
        
        # Initialize settings
        c.execute('''INSERT INTO settings (site_title, site_subtitle) 
                    VALUES (?, ?)''',
                  ('Your Linktree', 'Linktree'))
        
        # Insert sample links
        sample_links = [
            ('Website', '#', 'fas fa-globe', '#111111', '#555555', 'Visit my portfolio', 0),
            ('GitHub', '#', 'fab fa-github', '#FFFFFF', '#000000', '@yourprofile', 1),
            ('Instagram', '#', 'fab fa-instagram', 'linear-gradient(to bottom right, #f09433, #e6683c, #dc2743, #cc2366, #bc1888)', '#FFFFFF', '@yourhandle', 2),
        ]
        
        for link in sample_links:
            c.execute('''INSERT INTO links (title, url, icon, card_bg, icon_color, description, position) 
                        VALUES (?, ?, ?, ?, ?, ?, ?)''', link)
        
        conn.commit()
        conn.close()
        print("Database initialized!")

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'admin_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def require_same_origin(f):
    """Basic CSRF protection by verifying the origin/referer"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        origin = request.headers.get('Origin')
        referer = request.headers.get('Referer')
        host = request.host_url
        
        # Verify if request comes from the same host
        if origin and not origin.startswith(host.rstrip('/')):
            logging.warning(f"Blocked CSRF attempt from origin: {origin}")
            return jsonify({'error': 'Unauthorized origin'}), 403
        if not origin and referer and not referer.startswith(host):
            logging.warning(f"Blocked CSRF attempt from referer: {referer}")
            return jsonify({'error': 'Unauthorized referer'}), 403
            
        return f(*args, **kwargs)
    return decorated_function

# ==================== ROUTES ====================

@app.route('/')
def index():
    """Display the linktree"""
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Admin login page"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        conn = get_db_connection()
        try:
            admin = conn.execute('SELECT * FROM admins WHERE username = ?', 
                                (username,)).fetchone()
            if admin and check_password_hash(admin['password'], password):
                session['admin_id'] = admin['id']
                session['username'] = admin['username']
                return redirect(url_for('admin_panel'))
            else:
                return render_template('login.html', error='Invalid credentials', username=username)
        finally:
            conn.close()
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    """Logout admin"""
    session.clear()
    return redirect(url_for('login'))

@app.route('/admin', methods=['GET'])
@login_required
def admin_panel():
    """Admin dashboard"""
    conn = get_db_connection()
    try:
        links = conn.execute('SELECT * FROM links ORDER BY position').fetchall()
        return render_template('admin.html', links=links)
    finally:
        conn.close()

# ==================== API ENDPOINTS ====================

@app.route('/api/fetch-metadata', methods=['GET'])
@login_required
def fetch_metadata():
    """Fetch metadata for a given URL"""
    url = request.args.get('url')
    if not url:
        return jsonify({'error': 'URL is required'}), 400
        
    metadata = get_metadata(url)
    if metadata:
        return jsonify(metadata)
    else:
        return jsonify({'error': 'Could not fetch metadata'}), 500

@app.route('/api/links', methods=['GET'])
def get_links():
    """Get all links (public API)"""
    conn = get_db_connection()
    try:
        links = conn.execute('SELECT * FROM links ORDER BY position').fetchall()
        return jsonify([dict(link) for link in links])
    finally:
        conn.close()

@app.route('/api/links', methods=['POST'])
@login_required
@require_same_origin
def add_link():
    """Add a new link (admin only)"""
    data = request.get_json()
    
    # Input Validation
    title = data.get('title', '').strip()
    url = data.get('url', '').strip()
    if not title or not url:
        return jsonify({'error': 'Title and URL are required'}), 400
    if len(title) > 100 or len(url) > 500:
        return jsonify({'error': 'Title or URL too long'}), 400
        
    conn = get_db_connection()
    try:
        position = conn.execute('SELECT COUNT(*) as count FROM links').fetchone()['count']
        
        conn.execute('''INSERT INTO links (title, url, icon, card_bg, icon_color, description, position)
                       VALUES (?, ?, ?, ?, ?, ?, ?)''',
                    (title, url, data.get('icon', '').strip(), 
                     data.get('card_bg', '#111111'), data.get('icon_color', '#555555'), 
                     data.get('description', '').strip(), position))
        
        conn.commit()
    finally:
        conn.close()
    
    return jsonify({'success': True, 'message': 'Link added'}), 201

@app.route('/api/links/<int:link_id>', methods=['PUT'])
@login_required
@require_same_origin
def update_link(link_id):
    """Update a link (admin only)"""
    data = request.get_json()
    
    # Input Validation
    title = data.get('title', '').strip()
    url = data.get('url', '').strip()
    if not title or not url:
        return jsonify({'error': 'Title and URL are required'}), 400
        
    conn = get_db_connection()
    try:
        conn.execute('''UPDATE links SET title = ?, url = ?, icon = ?, card_bg = ?, 
                       icon_color = ?, description = ? WHERE id = ?''',
                    (title, url, data.get('icon', '').strip(), 
                     data.get('card_bg', '#111111'), data.get('icon_color', '#555555'), 
                     data.get('description', '').strip(), link_id))
        conn.commit()
    finally:
        conn.close()
    
    return jsonify({'success': True, 'message': 'Link updated'})

@app.route('/api/links/<int:link_id>', methods=['DELETE'])
@login_required
@require_same_origin
def delete_link(link_id):
    """Delete a link (admin only)"""
    conn = get_db_connection()
    try:
        conn.execute('DELETE FROM links WHERE id = ?', (link_id,))
        conn.commit()
    finally:
        conn.close()
    
    return jsonify({'success': True, 'message': 'Link deleted'})

@app.route('/api/links/reorder', methods=['POST'])
@login_required
@require_same_origin
def reorder_links():
    """Reorder links"""
    data = request.get_json()
    
    conn = get_db_connection()
    try:
        for idx, link_id in enumerate(data['order']):
            conn.execute('UPDATE links SET position = ? WHERE id = ?', (idx, link_id))
        conn.commit()
    finally:
        conn.close()
    
    return jsonify({'success': True, 'message': 'Links reordered'})

@app.route('/api/settings', methods=['GET'])
def get_settings():
    """Get site settings (public)"""
    conn = get_db_connection()
    try:
        settings = conn.execute('SELECT * FROM settings ORDER BY id DESC LIMIT 1').fetchone()
        if settings:
            return jsonify(dict(settings))
        return jsonify({'error': 'Settings not found'}), 404
    finally:
        conn.close()

@app.route('/api/settings', methods=['POST'])
@login_required
@require_same_origin
def update_settings():
    """Update site settings (admin only)"""
    data = request.get_json()
    
    conn = get_db_connection()
    try:
        # Check if settings exists
        settings = conn.execute('SELECT * FROM settings').fetchone()
        
        if settings:
            conn.execute('''UPDATE settings SET site_title = ?, site_subtitle = ?
                           WHERE id = ?''',
                        (data['site_title'], data['site_subtitle'], settings['id']))
        else:
            conn.execute('''INSERT INTO settings (site_title, site_subtitle) 
                           VALUES (?, ?)''',
                        (data['site_title'], data['site_subtitle']))
        
        conn.commit()
        logging.info(f"Site settings updated by admin_id: {session['admin_id']}")
    finally:
        conn.close()
    return jsonify({'success': True, 'message': 'Settings updated'})

@app.route('/api/admin/change-password', methods=['POST'])
@login_required
@require_same_origin
def change_password():
    """Change admin password"""
    data = request.get_json()
    new_password = data.get('new_password')
    
    if not new_password:
        return jsonify({'error': 'New password is required'}), 400
        
    hashed_pw = generate_password_hash(new_password)
    
    conn = get_db_connection()
    try:
        conn.execute('UPDATE admins SET password = ? WHERE id = ?', 
                    (hashed_pw, session['admin_id']))
        conn.commit()
    finally:
        conn.close()
    
    logging.info(f"Password changed for admin_id: {session['admin_id']}")
    return jsonify({'success': True, 'message': 'Password changed successfully'})

if __name__ == '__main__':
    init_db()
    # Debug mode is OFF for production; enable only during development in .env
    is_debug = os.getenv('ENV') == 'development'
    app.run(debug=is_debug, port=5000)

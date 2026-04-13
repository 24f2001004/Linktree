# Generic Linktree - Functional Admin System

A modern, fully functional Linktree clone with admin authentication and link management.

## 🚀 Features

✅ **Admin Authentication** - Secure login system  
✅ **Add/Edit/Delete Links** - Full CRUD operations  
✅ **Dynamic Loading** - Links fetched from database  
✅ **Beautiful UI** - Modern design with hover effects  
✅ **Responsive** - Works on desktop, tablet, and mobile  
✅ **Icon Support** - Font Awesome icons  

## 📋 Setup Instructions

### 1. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the Flask Server

```bash
python app.py
```

The server will start at `http://localhost:5000`

### 3. Access the Application

- **Public Linktree:** http://localhost:5000/
- **Admin Panel:** http://localhost:5000/admin
- **Admin Login:** http://localhost:5000/login

## 🔐 Default Admin Credentials

```
Username: admin
Password: admin123
```

⚠️ **IMPORTANT:** Change these credentials in production!

Edit credentials in `app.py` line ~51:
```python
c.execute('INSERT INTO admins (username, password) VALUES (?, ?)', 
          ('admin', 'admin123'))
```

## 📝 How to Add Links

1. Go to http://localhost:5000/login
2. Login with admin credentials
3. Click "Add New Link" and fill in:
   - **Title:** e.g., "GitHub"
   - **URL:** e.g., "https://github.com/yourprofile"
   - **Icon:** e.g., "fab fa-github" (from [fontawesome.com](https://fontawesome.com/icons))
   - **Description:** e.g., "@yourprofile"
   - **Background Color/Gradient:** e.g., "#FFFFFF" or "linear-gradient(...)"
   - **Icon Color:** e.g., "#000000"
4. Click "Add Link"

## 🎨 Popular Icon Names

| Platform | Icon Code |
|----------|-----------|
| Website | `fas fa-globe` |
| GitHub | `fab fa-github` |
| LinkedIn | `fab fa-linkedin` |
| Instagram | `fab fa-instagram` |
| Twitter | `fab fa-twitter` |
| YouTube | `fab fa-youtube` |
| TikTok | `fab fa-tiktok` |
| Discord | `fab fa-discord` |
| Email | `fas fa-envelope` |
| Portfolio | `fas fa-briefcase` |

**Find more at:** https://fontawesome.com/icons

## 📂 Project Structure

```
LINK-TREE/
├── app.py                 # Flask backend
├── requirements.txt       # Python dependencies
├── linktree.db           # SQLite database (auto-created)
├── static/
│   └── styles.css        # Shared CSS styles
├── templates/
│   ├── index.html        # Public linktree page
│   ├── login.html        # Admin login page
│   └── admin.html        # Admin panel
└── index.html            # Old static version (not used)
```

## 🗄️ Database Schema

### admins table
```sql
CREATE TABLE admins (
    id INTEGER PRIMARY KEY,
    username TEXT UNIQUE,
    password TEXT
)
```

### links table
```sql
CREATE TABLE links (
    id INTEGER PRIMARY KEY,
    title TEXT,
    url TEXT,
    icon TEXT,
    card_bg TEXT,
    icon_color TEXT,
    description TEXT,
    position INTEGER,
    created_at TIMESTAMP
)
```

## 🔧 API Endpoints

### Public Endpoints
- `GET /` - Display linktree
- `GET /api/links` - Get all links (JSON)

### Admin Protected Endpoints
- `GET /login` - Login page
- `POST /login` - Submit login
- `GET /logout` - Logout
- `GET /admin` - Admin panel
- `POST /api/links` - Create new link
- `PUT /api/links/<id>` - Update link
- `DELETE /api/links/<id>` - Delete link
- `POST /api/links/reorder` - Reorder links

## 🚨 Security Notes

1. **Change the secret key** in `app.py`:
   ```python
   app.secret_key = 'your-secret-key-change-this'
   ```

2. **Change default credentials** before deployment

3. **Use HTTPS** in production

4. **Use environment variables** for sensitive data:
   ```python
   import os
   SECRET_KEY = os.getenv('SECRET_KEY', 'default')
   ```

## 🐛 Troubleshooting

**Port 5000 already in use?**
```bash
python app.py --port 5001
```

**Database errors?**
Delete `linktree.db` and restart - it will recreate automatically

**Links not showing?**
- Check browser console for errors
- Verify Flask server is running
- Check `/api/links` endpoint

## 📦 Deployment

To deploy to production:

1. Use a production WSGI server (Gunicorn)
2. Set `debug=False` in app.py
3. Use a reverse proxy (Nginx)
4. Store database on persistent storage
5. Use environment variables for secrets

Example with Gunicorn:
```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:8000 app:app
```

## 📝 License

Free to use and modify!

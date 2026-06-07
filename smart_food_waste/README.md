# Smart Food Waste Management System (SmartFWMS)
## Final Year College Project

### Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the application
python app.py

# 3. Open browser → http://127.0.0.1:5000
```

### Default Admin Login
- **Email:** admin@sfwms.com  
- **Password:** admin123

### Project Structure
```
smart_food_waste/
├── app.py                  # Main Flask application
├── requirements.txt        # Python dependencies
├── instance/
│   └── sfwms.db            # SQLite database (auto-created)
└── templates/
    ├── base.html           # Base layout with sidebar
    ├── login.html          # Login page
    ├── register.html       # Registration page
    ├── dashboard.html      # User dashboard
    ├── waste_list.html     # Waste records list
    ├── waste_add.html      # Add waste record
    ├── waste_edit.html     # Edit waste record
    ├── donations.html      # Donation management
    ├── donation_add.html   # Add donation
    ├── analysis.html       # Waste analysis charts
    ├── tips.html           # Food saving tips
    └── admin.html          # Admin dashboard
```

### Features
- ✅ User Registration & Login (with password hashing)
- ✅ Admin Dashboard
- ✅ Food Waste Tracking (CRUD)
- ✅ Food Donation Management
- ✅ Waste Analysis with Charts (Chart.js)
- ✅ Monthly Waste Reports
- ✅ Food Saving Tips & Awareness
- ✅ Responsive Design (Bootstrap 5)
- ✅ CO₂ Impact Calculator

### Technology Stack
- **Frontend:** HTML5, CSS3, JavaScript, Bootstrap 5, Chart.js
- **Backend:** Python Flask
- **Database:** SQLite3
- **Icons:** Font Awesome 6

# Smart Parking System with License Plate Recognition and AI Security

## 🏗️ System Architecture

```
smart_parking_system/
├── modules/
│   ├── __init__.py
│   ├── lpr_module.py          # License Plate Recognition
│   ├── security_module.py     # Security features (fake plate, duplicate, re-ID)
│   ├── analytics_module.py    # Parking analysis and statistics
│   ├── database_module.py     # Database management
│   ├── payment_module.py      # Automatic payment calculation
│   └── guidance_module.py     # Parking guidance system
├── models/
│   └── (pre-trained models will be stored here)
├── data/
│   └── parking.db             # SQLite database
├── static/
│   ├── css/
│   └── js/
├── templates/
│   └── dashboard.html
├── tests/
│   └── test_modules.py
├── main.py                    # Main application entry point
├── api.py                     # FastAPI backend
├── config.py                  # Configuration settings
└── requirements.txt           # Dependencies
```

## 📋 Module Descriptions

### 1. LPR Module (`lpr_module.py`)
- Real-time license plate detection using YOLO + EasyOCR
- Returns plate number, confidence score, and bounding box
- Timestamps for entry/exit tracking

### 2. Security Module (`security_module.py`)
- **Fake Plate Detection**: Analyzes OCR confidence, plate format anomalies
- **Duplicate Plate Detection**: Compares timestamp, camera ID, vehicle appearance
- **Vehicle Re-Identification**: Uses color, shape, and type features
- **Facial Recognition**: Optional driver face capture and comparison

### 3. Analytics Module (`analytics_module.py`)
- Real-time occupancy counting
- Free/occupied/reserved spot detection
- Entry/exit statistics

### 4. Database Module (`database_module.py`)
- SQLite/PostgreSQL support
- Tables: vehicles, entries, exits, payments, alerts, parking_spots
- Optimized queries for real-time performance

### 5. Payment Module (`payment_module.py`)
- Duration-based fee calculation
- API integration ready for payment gateways

### 6. Guidance Module (`guidance_module.py`)
- Nearest free spot algorithm
- Path guidance logic

### 7. API (`api.py`)
- FastAPI backend
- Endpoints for all modules
- Real-time WebSocket support for live feed

### 8. Dashboard (`templates/dashboard.html`)
- Live camera visualization
- Occupancy display
- Alerts panel
- Statistics charts

## 🚀 Getting Started

1. Install dependencies: `pip install -r requirements.txt`
2. Run the system: `python main.py`
3. Access API: `http://localhost:8000`
4. Access Dashboard: `http://localhost:8000/dashboard`

## 🔐 Security Features Highlights

- Multi-layer verification for plate authenticity
- Cross-camera duplicate detection
- Vehicle fingerprinting for re-identification
- Suspicious activity alerts

## 📊 Smart Features

- Automatic payment calculation
- Real-time parking guidance
- Predictive analytics for occupancy

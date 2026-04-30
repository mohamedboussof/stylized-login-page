# Smart Parking System - Quick Start Guide

## 🚀 Installation & Setup

### 1. Install Dependencies

```bash
cd smart_parking_system
pip install -r requirements.txt
```

**Note:** Some packages like `dlib` and `face-recognition` may require additional system dependencies:

**Ubuntu/Debian:**
```bash
sudo apt-get install cmake libopenblas-dev liblapack-dev libx11-dev libgtk-3-dev
sudo apt-get install python3-dev python3-pip
```

**macOS:**
```bash
brew install cmake boost
```

### 2. Initialize the System

The database will be automatically initialized on first run.

```bash
# Show help
python main.py --help

# Run demo scenario
python main.py --demo

# View current statistics
python main.py --stats
```

### 3. Start the API Server

```bash
# Start API with dashboard
python main.py --api
```

Or directly:
```bash
python api.py
```

Access points:
- **API Documentation**: http://localhost:8000/docs
- **Dashboard**: http://localhost:8000/dashboard
- **Root Endpoint**: http://localhost:8000

### 4. Live Camera Demo (Optional)

```bash
# Use camera 0 (default webcam)
python main.py --camera 0
```

Press 'q' to quit the camera view.

---

## 📁 Project Structure

```
smart_parking_system/
├── modules/
│   ├── __init__.py           # Package initialization
│   ├── database_module.py    # Database models & operations
│   ├── lpr_module.py         # License Plate Recognition
│   ├── security_module.py    # Security features
│   ├── analytics_module.py   # Analytics & statistics
│   ├── payment_module.py     # Payment processing
│   └── guidance_module.py    # Parking guidance
├── templates/
│   └── dashboard.html        # Web dashboard
├── static/                   # Static files (CSS, JS)
├── data/
│   └── parking.db           # SQLite database
├── models/                   # ML models storage
├── tests/
│   └── test_modules.py      # Unit tests
├── config.py                # Configuration settings
├── api.py                   # FastAPI backend
├── main.py                  # Main entry point
├── requirements.txt         # Python dependencies
└── README.md               # This file
```

---

## 🔧 Configuration

Edit `config.py` or create a `.env` file to customize settings:

```env
# Database
DATABASE_URL=sqlite:///./data/parking.db

# Parking Settings
TOTAL_PARKING_SPOTS=100
HOURLY_RATE=5.0

# LPR Settings
LPR_CONFIDENCE_THRESHOLD=0.7

# Security
FAKE_PLATE_CONFIDENCE_THRESHOLD=0.5
DUPLICATE_TIME_WINDOW_SECONDS=60

# API
API_HOST=0.0.0.0
API_PORT=8000
```

---

## 📡 API Endpoints

### Vehicles
- `GET /api/vehicles` - List all vehicles
- `POST /api/vehicles` - Register new vehicle
- `GET /api/vehicles/{plate}` - Get vehicle by plate

### Parking Entries
- `GET /api/entries` - List parking entries
- `POST /api/entries/entry` - Record vehicle entry
- `POST /api/entries/{id}/exit` - Process vehicle exit

### LPR
- `POST /api/lpr/process-image` - Process image for plates
- `POST /api/lpr/security-check` - Security check on plate

### Analytics
- `GET /api/analytics/occupancy` - Occupancy statistics
- `GET /api/analytics/entry-exit` - Entry/exit counts
- `GET /api/analytics/alerts` - Security alerts
- `GET /api/analytics/peak-hours` - Peak hours analysis

### Payments
- `GET /api/payments/pending` - Pending payments
- `POST /api/payments/{id}/pay` - Mark payment paid
- `GET /api/payments/invoice/{entry_id}` - Generate invoice

### Guidance
- `GET /api/guidance/nearest-spot` - Find nearest spot
- `GET /api/guidance/map` - Parking lot map
- `GET /api/spots` - All spots status

---

## 🧪 Running Tests

```bash
# Run all tests
pytest tests/test_modules.py -v

# Run specific test class
pytest tests/test_modules.py::TestSecurityModule -v
```

---

## 🎯 Key Features

### 1. License Plate Recognition (LPR)
- Real-time plate detection using YOLO
- OCR with EasyOCR/Tesseract
- Confidence scoring and validation

### 2. Security Features
- **Fake Plate Detection**: Analyzes OCR confidence, plate format, patterns
- **Duplicate Detection**: Cross-camera, time-window analysis
- **Vehicle Re-Identification**: Color, type, appearance matching
- **Facial Recognition**: Optional driver face capture

### 3. Smart Analytics
- Real-time occupancy tracking
- Entry/exit statistics
- Peak hours analysis
- Revenue reporting

### 4. Automatic Payment
- Duration-based fee calculation
- Multiple payment methods
- Invoice generation
- Payment gateway integration ready

### 5. Parking Guidance
- Nearest available spot algorithm
- Zone-based navigation
- Step-by-step instructions
- Interactive parking map

---

## 🔌 Integration Examples

### Python SDK Usage

```python
from modules.database_module import get_db_manager
from modules.lpr_module import get_lpr_module
from modules.security_module import get_security_module

# Initialize
db = get_db_manager()
lpr = get_lpr_module()
security = get_security_module(db)

# Process image
import cv2
image = cv2.imread('vehicle.jpg')
results = lpr.process_frame(image, camera_id=0)

for result in results:
    plate = result['license_plate']
    
    # Security check
    check = security.process_entry_security(
        license_plate=plate,
        camera_id=0,
        lpr_result=result
    )
    
    if check['approved']:
        print(f"✓ {plate} approved for entry")
    else:
        print(f"✗ {plate} denied: {check['risk_level']}")
```

### REST API Usage

```bash
# Register vehicle
curl -X POST http://localhost:8000/api/vehicles \
  -H "Content-Type: application/json" \
  -d '{"license_plate": "ABC123", "color": "blue"}'

# Record entry
curl -X POST "http://localhost:8000/api/entries/entry?license_plate=ABC123"

# Get occupancy
curl http://localhost:8000/api/analytics/occupancy

# Process exit
curl -X POST http://localhost:8000/api/entries/1/exit
```

---

## 🐛 Troubleshooting

### Common Issues

**1. Module Import Errors**
```bash
# Ensure you're in the project directory
cd smart_parking_system
export PYTHONPATH=$PYTHONPATH:$(pwd)
```

**2. Database Locked**
```bash
# Delete and recreate database
rm data/parking.db
python main.py --stats
```

**3. Camera Not Found**
```bash
# List available cameras
ls /dev/video*  # Linux
# Try different camera ID
python main.py --camera 1
```

**4. Port Already in Use**
```bash
# Change port in .env or config.py
API_PORT=8001
```

---

## 📝 License

This project is provided as-is for educational and commercial use.

---

## 🤝 Contributing

Contributions are welcome! Please follow these guidelines:
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add/update tests
5. Submit a pull request

---

## 📞 Support

For issues and questions:
- Check the documentation
- Review existing issues
- Create a new issue with details

---

**Built with ❤️ using Python, FastAPI, OpenCV, and AI**

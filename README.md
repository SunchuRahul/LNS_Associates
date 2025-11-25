# LNS Associates - Booking System

A full-stack booking system with React frontend and Flask backend. The Flask backend serves the React static files and provides API endpoints for booking services.

## Project Structure

```
LNS_Associates/
├── app.py                 # Flask backend server
├── requirements.txt       # Python dependencies
├── client/               # React frontend
│   ├── src/             # React source code
│   ├── public/          # Public assets
│   └── build/           # Built React app (generated)
├── Bookings/            # Booking Excel files (generated)
└── static/              # Static files (legacy)
```

## Setup Instructions

### Prerequisites

- Python 3.8+ installed
- Node.js 14+ and npm installed
- Virtual environment (recommended)

### Step 1: Install Python Dependencies

1. Navigate to the project directory:
```bash
cd LNS_Associates
```

2. Create and activate a virtual environment (if not already created):
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux/Mac
python3 -m venv venv
source venv/bin/activate
```

3. Install Python dependencies:
```bash
pip install -r requirements.txt
```

### Step 2: Build React Frontend

1. Navigate to the client directory:
```bash
cd client
```

2. Install Node.js dependencies (if not already installed):
```bash
npm install
```

3. Build the React app for production:
```bash
npm run build
```

This will create a `build` folder in the `client` directory with optimized production files.

4. Navigate back to the main directory:
```bash
cd ..
```

### Step 3: Start the Flask Server

1. Make sure you're in the `LNS_Associates` directory and your virtual environment is activated.

2. Run the Flask application:
```bash
python app.py
```

The server will start on `http://localhost:5000` (or `http://0.0.0.0:5000`).

3. Open your browser and navigate to:
```
http://localhost:5000
```

## How It Works

### Backend (Flask)

- **Static File Serving**: Flask serves the React build files from `client/build` directory
- **API Endpoints**:
  - `GET /api/services` - Returns list of services for both employees
  - `POST /api/submit-booking` - Submits a booking and saves to Excel file
- **React Router Support**: All non-API routes are handled by React Router (serves `index.html`)

### Frontend (React)

- Built with React 19 and Material-UI
- Uses React Router for client-side routing
- Routes:
  - `/` - Booking page
  - `/confirmation` - Confirmation page

### Booking Storage

- Bookings are saved as Excel files in `Bookings/` directory
- Files are organized by employee name and date
- Format: `Bookings/{EMPLOYEE_NAME}/bookings_{DD-MM-YYYY}.xlsx`

## Development Workflow

### For Frontend Changes

1. Make changes in `client/src/`
2. Rebuild the React app:
```bash
cd client
npm run build
cd ..
```
3. Restart Flask server (if running)

### For Backend Changes

1. Make changes in `app.py`
2. Flask will auto-reload if `debug=True` (already set)

### Development Mode (Optional)

If you want to run React in development mode separately:

1. Terminal 1 - React dev server:
```bash
cd client
npm start
```
Runs on `http://localhost:3000`

2. Terminal 2 - Flask API server:
```bash
python app.py
```
Runs on `http://localhost:5000`

**Note**: You'll need to configure React to proxy API requests to Flask, or update API calls to use `http://localhost:5000/api/...`

## Production Deployment

1. Ensure React app is built: `npm run build` in `client/` directory
2. Set Flask to production mode (change `debug=False` in `app.py`)
3. Use a production WSGI server like Gunicorn:
```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

## Troubleshooting

### Build folder not found
- Make sure you've run `npm run build` in the `client/` directory
- Check that `client/build/index.html` exists

### API routes not working
- Ensure API routes are defined before the catch-all route in `app.py`
- Check browser console for errors
- Verify Flask server is running

### React Router routes not working
- Ensure `index.html` is served for all non-API routes
- Check that the catch-all route is at the end of `app.py`

## Dependencies

### Python
- Flask==3.0.3
- pandas==2.2.2
- openpyxl==3.1.5

### Node.js
- React 19.2.0
- Material-UI 7.3.5
- React Router

## Notes

- The Flask server serves both the API and static React files
- React Router uses BrowserRouter, which requires server-side configuration to serve `index.html` for all routes
- Bookings are automatically organized by employee and date
- WhatsApp integration is included for booking notifications


#!/bin/bash

echo "========================================"
echo "LNS Associates - Booking System"
echo "========================================"
echo ""

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo ""
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate
echo ""

# Check if requirements are installed
echo "Checking Python dependencies..."
pip install -q -r requirements.txt
echo ""

# Check if React build exists
if [ ! -f "client/build/index.html" ]; then
    echo "React build not found. Building React app..."
    echo ""
    cd client
    npm install
    npm run build
    cd ..
    echo ""
else
    echo "React build found."
    echo ""
fi

# Start Flask server
echo "Starting Flask server..."
echo "Server will be available at: http://localhost:5000"
echo "Press Ctrl+C to stop the server"
echo ""
python app.py


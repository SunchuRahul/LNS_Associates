@echo off
echo ========================================
echo LNS Associates - Booking System
echo ========================================
echo.

REM Check if virtual environment exists
if not exist "venv\Scripts\activate.bat" (
    echo Creating virtual environment...
    python -m venv venv
    echo.
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat
echo.

REM Check if requirements are installed
echo Checking Python dependencies...
pip install -q -r requirements.txt
echo.

REM Check if React build exists
if not exist "client\build\index.html" (
    echo React build not found. Building React app...
    echo.
    cd client
    call npm install
    call npm run build
    cd ..
    echo.
) else (
    echo React build found.
    echo.
)

REM Start Flask server
echo Starting Flask server...
echo Server will be available at: http://localhost:5000
echo Press Ctrl+C to stop the server
echo.
python app.py


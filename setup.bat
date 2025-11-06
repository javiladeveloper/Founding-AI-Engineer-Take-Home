@echo off
echo =========================================
echo Document Tagging ^& Extraction MVP Setup
echo =========================================
echo.

REM Check Python version
echo Checking Python version...
python --version
echo.

REM Check Node version
echo Checking Node version...
node --version
echo.

REM Setup Backend
echo Setting up backend...
cd backend

REM Create virtual environment
echo Creating Python virtual environment...
python -m venv venv

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat

REM Install dependencies
echo Installing Python dependencies...
python -m pip install --upgrade pip
pip install -r requirements.txt

REM Copy env file
if not exist .env (
    echo Creating .env file...
    copy .env.example .env
    echo.
    echo WARNING: Edit backend\.env and add your OPENAI_API_KEY
    echo.
)

REM Create directories
echo Creating data directories...
if not exist data mkdir data
if not exist uploads mkdir uploads

cd ..

REM Setup Frontend
echo.
echo Setting up frontend...
cd frontend

REM Install dependencies
echo Installing Node dependencies...
call npm install

cd ..

echo.
echo =========================================
echo Setup Complete!
echo =========================================
echo.
echo Next steps:
echo 1. Edit backend\.env and add your OPENAI_API_KEY
echo 2. Install Tesseract OCR if not already installed:
echo    Download from https://github.com/UB-Mannheim/tesseract/wiki
echo    Then set TESSERACT_CMD in backend\.env
echo.
echo 3. Start the backend:
echo    cd backend
echo    venv\Scripts\activate
echo    uvicorn app.main:app --reload --port 8000
echo.
echo 4. Start the frontend (in a new terminal):
echo    cd frontend
echo    npm run dev
echo.
echo 5. Access the application at http://localhost:5173
echo.
pause

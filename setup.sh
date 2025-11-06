#!/bin/bash

# Setup script for Document Tagging & Extraction MVP

echo "========================================="
echo "Document Tagging & Extraction MVP Setup"
echo "========================================="
echo ""

# Check Python version
echo "Checking Python version..."
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python version: $python_version"

# Check Node version
echo "Checking Node version..."
node_version=$(node --version)
echo "Node version: $node_version"

# Setup Backend
echo ""
echo "Setting up backend..."
cd backend

# Create virtual environment
echo "Creating Python virtual environment..."
python3 -m venv venv

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate  # For Windows use: venv\Scripts\activate

# Install dependencies
echo "Installing Python dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Copy env file
if [ ! -f .env ]; then
    echo "Creating .env file..."
    cp .env.example .env
    echo ""
    echo "⚠️  IMPORTANT: Edit backend/.env and add your OPENAI_API_KEY"
    echo ""
fi

# Create directories
echo "Creating data directories..."
mkdir -p data uploads

cd ..

# Setup Frontend
echo ""
echo "Setting up frontend..."
cd frontend

# Install dependencies
echo "Installing Node dependencies..."
npm install

cd ..

echo ""
echo "========================================="
echo "Setup Complete!"
echo "========================================="
echo ""
echo "Next steps:"
echo "1. Edit backend/.env and add your OPENAI_API_KEY"
echo "2. Install Tesseract OCR if not already installed:"
echo "   - Mac: brew install tesseract"
echo "   - Ubuntu: sudo apt-get install tesseract-ocr"
echo "   - Windows: Download from https://github.com/UB-Mannheim/tesseract/wiki"
echo ""
echo "3. Start the backend:"
echo "   cd backend"
echo "   source venv/bin/activate  # Windows: venv\\Scripts\\activate"
echo "   uvicorn app.main:app --reload --port 8000"
echo ""
echo "4. Start the frontend (in a new terminal):"
echo "   cd frontend"
echo "   npm run dev"
echo ""
echo "5. Access the application at http://localhost:5173"
echo ""

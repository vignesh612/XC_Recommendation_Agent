#!/bin/bash
# Installation script for DFT Functional Search Agent
# Compatible with Python 3.13.11

echo "🚀 Setting up DFT Functional Search Agent..."

# Check Python version
python_version=$(python3 --version 2>&1 | grep -Po '(?<=Python )\d+\.\d+\.\d+')
echo "📌 Python version: $python_version"

# Create virtual environment (recommended for Python 3.13)
echo "📦 Creating virtual environment..."
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate

# Upgrade pip
echo "⬆️ Upgrading pip..."
pip install --upgrade pip

# Install requirements
echo "📚 Installing dependencies..."
pip install -r requirements.txt

# Check if Ollama is installed
if ! command -v ollama &> /dev/null; then
    echo "⚠️ Ollama not found. Installing Ollama..."
    curl -fsSL https://ollama.com/install.sh | sh
fi

# Pull recommended model
echo "🔄 Pulling Llama 3.1 model (this may take a while)..."
ollama pull llama3.1:8b

# Initialize database
echo "🗄️ Initializing database..."
python3 database/init_db.py

echo ""
echo "✅ Installation complete!"
echo ""
echo "To start the application:"
echo "  1. Activate the virtual environment: source venv/bin/activate"
echo "  2. Run: streamlit run app.py"
echo ""
echo "🌐 The app will open at http://localhost:8501"

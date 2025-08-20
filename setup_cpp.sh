#!/bin/bash

echo "StreamBbox C++ Setup Script"
echo "============================"

# Initialize submodules if needed
if [ ! -f "third_party/libzmq/CMakeLists.txt" ]; then
    echo "🔧 Initializing git submodules..."
    
    if [ ! -d ".git" ]; then
        echo "Initializing git repository..."
        git init
    fi
    
    git submodule update --init --recursive
    
    if [ $? -eq 0 ]; then
        echo "✅ Submodules initialized successfully"
    else
        echo "❌ Failed to initialize submodules"
        exit 1
    fi
else
    echo "✅ Submodules already initialized"
fi

# Check and install dependencies
echo ""
echo "🔍 Checking system dependencies..."

MISSING_DEPS=""

if ! command -v cmake &> /dev/null; then
    MISSING_DEPS+=" cmake"
fi

if ! command -v make &> /dev/null || ! command -v g++ &> /dev/null; then
    MISSING_DEPS+=" build-essential"
fi

if [ ! -z "$MISSING_DEPS" ]; then
    echo "❌ Missing dependencies:$MISSING_DEPS"
    echo ""
    echo "Install with:"
    echo "  sudo apt-get update"
    echo "  sudo apt-get install$MISSING_DEPS"
    echo ""
    read -p "Install now? (y/N): " -n 1 -r
    echo
    
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        sudo apt-get update
        sudo apt-get install$MISSING_DEPS
        
        if [ $? -ne 0 ]; then
            echo "❌ Failed to install dependencies"
            exit 1
        fi
        echo "✅ Dependencies installed"
    else
        echo "Please install dependencies manually and run again"
        exit 1
    fi
else
    echo "✅ All dependencies found"
fi

# Build the project
echo ""
echo "🔨 Building C++ inference..."
./build.sh

if [ $? -eq 0 ]; then
    echo ""
    echo "🎉 Setup complete!"
    echo "==================="
    echo ""
    echo "Available commands:"
    echo "  ./run_cpp_inference.sh     # Run C++ inference (infinite)"
    echo "  ./dummy_inference_cpp      # Direct binary execution"
    echo "  ./build.sh                 # Rebuild if needed"
    echo ""
    echo "Compare performance:"
    echo "  Terminal 1: ./run_cpp_inference.sh"
    echo "  Terminal 2: ./run_video_receiver.sh"
    echo ""
    echo "Python version:"
    echo "  Terminal 1: ./run_infinite_inference.sh"
    echo "  Terminal 2: ./run_video_receiver.sh"
else
    echo "❌ Setup failed during build"
    exit 1
fi
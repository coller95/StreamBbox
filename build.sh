#!/bin/bash

echo "Building C++ StreamBbox dummy inference with submodules..."
echo "=================================================="

# Check if submodules are initialized
if [ ! -f "third_party/libzmq/CMakeLists.txt" ]; then
    echo "Initializing git submodules..."
    git submodule update --init --recursive
    
    if [ $? -ne 0 ]; then
        echo "❌ Failed to initialize submodules"
        echo "Make sure you're in a git repository and have internet access"
        exit 1
    fi
    echo "✅ Submodules initialized"
fi

# Check for required build tools
echo "Checking build dependencies..."

if ! command -v cmake &> /dev/null; then
    echo "❌ CMake not found. Install with:"
    echo "  sudo apt-get install cmake"
    exit 1
fi

if ! command -v make &> /dev/null; then
    echo "❌ Make not found. Install with:"
    echo "  sudo apt-get install build-essential"
    exit 1
fi

if ! command -v g++ &> /dev/null; then
    echo "❌ g++ not found. Install with:"
    echo "  sudo apt-get install build-essential"
    exit 1
fi

echo "✅ Build tools found"

# Create build directory
echo "Setting up build directory..."
rm -rf build
mkdir -p build
cd build

# Configure with CMake
echo "Configuring with CMake..."
cmake .. -DCMAKE_BUILD_TYPE=Release

if [ $? -ne 0 ]; then
    echo "❌ CMake configuration failed"
    cd ..
    exit 1
fi

echo "✅ CMake configuration successful"

# Build with make
echo "Building with make (using $(nproc) parallel jobs)..."
make -j$(nproc)

if [ $? -eq 0 ]; then
    echo ""
    echo "🎉 C++ dummy inference built successfully!"
    echo "=================================================="
    echo "Binary location: build/dummy_inference_cpp"
    echo ""
    echo "Usage:"
    echo "  Single trajectory: ./build/dummy_inference_cpp"
    echo "  Infinite mode:     ./build/dummy_inference_cpp --infinite"
    echo "  Custom port:       ./build/dummy_inference_cpp --infinite --port=5556"
    echo ""
    
    # Copy to root directory for convenience
    cp dummy_inference_cpp ../dummy_inference_cpp
    echo "✅ Copied to: ./dummy_inference_cpp"
    
    # Show file info
    echo ""
    echo "Binary info:"
    ls -lh ../dummy_inference_cpp
    ldd ../dummy_inference_cpp | head -5
    echo ""
    
    echo "🚀 Ready to run! Use: ./run_cpp_inference.sh"
    
else
    echo "❌ Build failed"
    echo "Check the error messages above for details"
    cd ..
    exit 1
fi

cd ..
echo "Build complete!"
#!/bin/bash

echo "Starting C++ dummy inference (infinite mode)..."

# Check if C++ binary exists
if [ -f "./dummy_inference_cpp" ]; then
    echo "Using: ./dummy_inference_cpp"
    ./dummy_inference_cpp --infinite
elif [ -f "./build/dummy_inference" ]; then
    echo "Using: ./build/dummy_inference"
    ./build/dummy_inference --infinite
else
    echo "C++ binary not found. Building first..."
    ./build.sh
    
    if [ -f "./dummy_inference_cpp" ]; then
        echo "Build successful, starting inference..."
        ./dummy_inference_cpp --infinite
    else
        echo "Build failed. Please check dependencies:"
        echo "  sudo apt-get install libzmq3-dev nlohmann-json3-dev"
        exit 1
    fi
fi
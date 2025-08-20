# StreamBbox - Real-time Video Processing with Lag Measurement

Real-time video processing system that generates dummy inference with realistic bounding box trajectories, streams data via ZeroMQ, and displays RTSP video with comprehensive lag measurement and synchronization.

![StreamBbox Demo](https://img.shields.io/badge/Status-Production%20Ready-brightgreen)
![Language](https://img.shields.io/badge/Language-Python%20%7C%20C%2B%2B-blue)
![ZeroMQ](https://img.shields.io/badge/Messaging-ZeroMQ-orange)
![OpenCV](https://img.shields.io/badge/Video-OpenCV-red)

## 🚀 Quick Start

### Option 1: C++ Version (Recommended)
```bash
# One-time setup (builds from source)
./setup_cpp.sh

# Terminal 1: Start C++ inference
./run_cpp_inference.sh

# Terminal 2: Start video receiver
./run_video_receiver.sh
```

### Option 2: Python Version
```bash
# Terminal 1: Start Python inference
source venv/bin/activate && ./run_infinite_inference.sh

# Terminal 2: Start video receiver  
source venv/bin/activate && ./run_video_receiver.sh
```

## ✨ Key Features

- 🎯 **Real-time bounding box trajectory generation** with realistic physics simulation
- ⚡ **High-performance C++ and Python implementations** (fully compatible)
- 📡 **ZeroMQ pub/sub messaging** for reliable real-time communication
- 📹 **RTSP video stream integration** with OpenCV optimizations
- 📊 **Comprehensive lag measurement** showing stream delay in milliseconds
- 🔄 **Automatic bbox-to-frame synchronization** with lag compensation
- 📈 **Real-time diagnostics** (FPS, processing times, sync status, dropped frames)
- 🔌 **Disconnect detection** with automatic cleanup
- ⚙️ **Intel i9-13900H optimizations** (8-thread processing, SIMD)
- 🛠️ **Git submodules** for C++ dependencies (no system packages required)

## 📋 What You'll See

The video overlay displays comprehensive real-time metrics:

- **Stream Lag**: RTSP stream delay (typically 85-110ms)
- **Bbox Age**: How old the bbox data is in seconds  
- **Sync Status**: Color-coded sync status (🟢 SYNCED, 🟡 SLIGHT LAG, 🟠 LAGGING, 🔴 OUT OF SYNC)
- **Processing Times**: Frame processing performance metrics
- **Sync Compensation**: Buffer status and lag compensation mode
- **FPS Monitoring**: Both display and actual processing frame rates
- **Frame Diagnostics**: Frame counts and dropped frame statistics

## 🏗️ Architecture

```
┌─────────────────┐    ZeroMQ     ┌─────────────────┐    OpenCV    ┌─────────────────┐
│  Dummy Inference │  ────────────→│  Bbox Receiver  │ ────────────→│   RTSP Stream   │
│   (Python/C++)  │   JSON msgs   │     (Python)    │  with bboxes │   with Overlay  │
│                 │               │                 │              │                 │
│ • Physics sim   │               │ • Lag measure   │              │ • Sync status   │
│ • Trajectories  │               │ • Sync comp     │              │ • Diagnostics   │
│ • ZMQ publish   │               │ • Video display │              │ • Performance   │
└─────────────────┘               └─────────────────┘              └─────────────────┘
```

## 📦 Installation

### Prerequisites
```bash
# For Python version
sudo apt-get install python3-venv python3-pip

# For C++ version (handled automatically by setup_cpp.sh)
sudo apt-get install cmake build-essential
```

### Python Setup
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### C++ Setup (Automated)
```bash
./setup_cpp.sh  # Handles everything: submodules, dependencies, compilation
```

## 🎮 Usage Examples

### Basic Testing
```bash
# Test lag measurement system
python test_lag_system.py

# Single trajectory (30 frames)
./dummy_inference_cpp
# OR
python dummy_inference.py

# Custom port
./dummy_inference_cpp --infinite --port=5556
```

### Performance Comparison
```bash
# C++ version (higher performance)
./run_cpp_inference.sh

# Python version (easier to modify)  
./run_infinite_inference.sh
```

### Video Display Controls
- `q`: Quit
- `f`: Toggle fullscreen
- `Esc`: Exit fullscreen

## ⚙️ Configuration

### RTSP Stream
Edit `bbox_receiver.py` line 328:
```python
rtsp_url = "rtsp://admin:Password@192.168.1.122:554/Streaming/Channels/102"
```

### Hardware Optimization
Configured for Intel i9-13900H in `bbox_receiver.py`:
```python
cv2.setNumThreads(8)        # Multi-threading
cv2.setUseOptimized(True)   # SIMD optimizations
```

### ZeroMQ Port
```bash
# Python
python dummy_inference.py --infinite --port=5556

# C++
./dummy_inference_cpp --infinite --port=5556
```

## 🔧 Development

### File Structure
```
StreamBbox/
├── dummy_inference.py          # Python inference engine
├── dummy_inference.cpp         # C++ inference engine
├── bbox_receiver.py           # Video receiver with lag measurement
├── test_lag_system.py         # Validation test suite
├── CMakeLists.txt             # C++ build configuration
├── setup_cpp.sh               # C++ automated setup
├── build.sh                   # C++ build script
├── run_*.sh                   # Execution scripts
├── third_party/               # Git submodules (C++)
│   ├── libzmq/               # ZeroMQ source
│   ├── cppzmq/               # C++ bindings
│   └── json/                 # JSON library
└── venv/                      # Python environment
```

### Adding New Features
1. **Physics simulation**: Modify trajectory generation in `DummyInference` class
2. **Message format**: Update JSON structure in both Python and C++ versions
3. **Video processing**: Enhance `bbox_receiver.py` overlay rendering
4. **Lag measurement**: Tune sync algorithms in `calculate_stream_lag()`

## 🐛 Troubleshooting

### Common Issues

**ZMQ "Address already in use"**
```bash
./kill_inference.sh
# OR manually:
lsof -ti :5555 | xargs kill
```

**C++ Build Fails**
```bash
# Clean rebuild
rm -rf build/ dummy_inference_cpp
./build.sh
```

**RTSP Stream Issues**
```bash
# Test RTSP URL first
ffplay rtsp://your-camera-url
```

**No Bbox Data**
- Verify inference is running: `ps aux | grep dummy_inference`
- Check ZMQ port conflicts
- Ensure virtual environment is activated (Python version)

### Performance Issues
- Monitor "Process" times in overlay (should be <10ms)
- Check "Dropped" frame count
- Verify sync compensation is active ("SYNC-COMP" status)

## 📊 Performance Targets

- **Stream Lag**: 85-110ms (measured and displayed)
- **Processing Time**: <10ms per frame
- **FPS**: 25-30fps video, ~10fps bbox data
- **Sync Accuracy**: <1 second bbox-to-frame offset
- **Buffer Size**: ~40 entries for 5-second sync history

## 🤝 Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Test with both Python and C++ versions
4. Update CLAUDE.md for future agent reference
5. Submit pull request

## 📄 License

MIT License - see LICENSE file for details

## 🙏 Acknowledgments

- **ZeroMQ** for high-performance messaging
- **OpenCV** for video processing
- **nlohmann/json** for JSON handling
- **Intel i9-13900H** optimization target

---

**Built with ❤️ for real-time video processing**

Need help? Check [CLAUDE.md](CLAUDE.md) for detailed technical documentation.
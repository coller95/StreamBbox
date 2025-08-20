# StreamBbox Project - Claude Code Reference

## Project Overview
Real-time video processing system that generates dummy inference with random bounding box trajectories, streams bbox data via ZeroMQ, and displays RTSP video with bbox overlays including comprehensive lag measurement and synchronization.

## Architecture
- **dummy_inference.py**: ZeroMQ publisher generating realistic moving bounding boxes
- **bbox_receiver.py**: ZeroMQ subscriber with RTSP stream display, lag measurement, and sync compensation
- **Hardware Optimized**: Intel i9-13900H with OpenCV optimizations (8 threads, SIMD)

## Key Features
✅ **Real-time bbox trajectory generation** with physics simulation  
✅ **ZeroMQ pub/sub messaging** for bbox streaming  
✅ **RTSP video stream integration** with OpenCV  
✅ **Lag measurement system** showing stream delay in milliseconds  
✅ **Bbox-to-frame synchronization** with automatic lag compensation  
✅ **Comprehensive diagnostics** (FPS, processing times, sync status)  
✅ **Disconnect detection** with automatic bbox clearing  
✅ **Process management** with port conflict resolution  

## Quick Start Commands

### Start Infinite Inference (Terminal 1)
```bash
source venv/bin/activate
./run_infinite_inference.sh
# OR manually:
python dummy_inference.py --infinite
```

### Start Video Receiver with Lag Measurement (Terminal 2)
```bash
source venv/bin/activate
./run_video_receiver.sh
# OR manually:
python bbox_receiver.py --video
```

### Test System
```bash
source venv/bin/activate
python test_lag_system.py
```

### Kill Processes
```bash
./kill_inference.sh
```

## Configuration

### RTSP Stream
Default RTSP URL in bbox_receiver.py:328:
```python
rtsp_url = "rtsp://admin:Password@192.168.1.122:554/Streaming/Channels/102"
```

### ZeroMQ Port
Default port 5555, can override with:
```bash
python dummy_inference.py --infinite --port=5556
```

### Hardware Optimization
OpenCV settings in bbox_receiver.py:36-37:
```python
cv2.setNumThreads(8)        # Intel i9-13900H optimization
cv2.setUseOptimized(True)   # Enable SIMD optimizations
```

## Dependencies (requirements.txt)
```
numpy>=1.21.0
pyzmq>=22.0.0
opencv-python>=4.5.0
```

## File Structure
```
StreamBbox/
├── dummy_inference.py          # Main inference engine
├── bbox_receiver.py           # Video receiver with lag measurement
├── test_lag_system.py         # Validation test suite
├── requirements.txt           # Python dependencies
├── run_infinite_inference.sh  # Start inference script
├── run_video_receiver.sh      # Start video receiver script
├── kill_inference.sh          # Process cleanup script
├── venv/                      # Virtual environment
└── .gitignore                # Comprehensive ignore file
```

## Lag Measurement System

### What's Displayed on Video Overlay
- **Stream Lag**: RTSP stream delay in milliseconds
- **Bbox Age**: Age of bbox data in seconds
- **Sync Status**: Color-coded sync status (Green/Yellow/Orange/Red)
- **Processing Times**: Current and average frame processing
- **Sync Compensation**: Buffer status and compensation mode
- **FPS Monitoring**: Display FPS vs actual processing FPS
- **Frame Diagnostics**: Frame count and dropped frames

### Sync Compensation Algorithm
1. **Buffer Management**: Stores bbox data with timestamps in 5-second sliding window
2. **Lag Calculation**: Measures stream timing vs expected frame intervals
3. **Timestamp Matching**: Finds bbox data closest to compensated frame time
4. **Automatic Fallback**: Uses latest data if no good timestamp match

## Common Issues & Solutions

### ZMQ "Address already in use" Error
```bash
./kill_inference.sh  # Kill existing processes
lsof -ti :5555 | xargs kill  # Manual cleanup if needed
```

### RTSP Stream Issues
- Check network connectivity to camera
- Verify RTSP URL and credentials
- Test with `ffplay rtsp://your-url` first

### Performance Issues
- Monitor "Process" times in overlay (should be <10ms)
- Check "Dropped" frame count
- Verify hardware acceleration is active

### No Bbox Data
- Ensure inference is running (`ps aux | grep dummy_inference`)
- Check ZMQ port conflicts
- Verify virtual environment activation

## Testing & Validation

### Manual Test
1. Start inference: `./run_infinite_inference.sh`
2. Start receiver: `./run_video_receiver.sh`  
3. Observe lag measurements in video overlay
4. Check sync compensation status (should show "SYNC-COMP")

### Automated Test
```bash
python test_lag_system.py
# Expected: ~110ms avg lag, sync compensation active
```

## Development Notes

### Physics Simulation
- Bboxes have velocity and bounce off boundaries
- Small random noise added for realism
- Confidence values randomized between 0.5-1.0

### OpenCV Optimizations
- Buffer size limited to 1 frame for minimal lag
- Multi-threading enabled for Intel i9-13900H
- Anti-aliasing on text/rectangles

### ZeroMQ Pattern
- Publisher: dummy_inference.py (PUB socket)
- Subscriber: bbox_receiver.py (SUB socket)
- JSON message format with frame ID, timestamp, bbox array

## Keyboard Controls (Video Window)
- `q`: Quit
- `f`: Toggle fullscreen
- `Esc`: Exit fullscreen

## Performance Targets
- **Stream Lag**: 85-110ms (measured and displayed)
- **Processing Time**: <10ms per frame
- **FPS**: 25-30fps video, ~10fps bbox data
- **Sync Accuracy**: <1 second bbox-to-frame offset
- **Buffer Size**: ~40 entries for 5-second history

## Recent Updates
- **v2024.12**: Added comprehensive lag measurement system
- **v2024.12**: Implemented bbox-to-frame synchronization with compensation
- **v2024.12**: Enhanced diagnostics with processing times and sync status
- **v2024.12**: Added automated validation testing
- **v2024.12**: Optimized for Intel i9-13900H hardware

This system successfully addresses real-time video processing with accurate lag measurement and synchronization between RTSP streams and inference data.
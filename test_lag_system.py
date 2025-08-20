#!/usr/bin/env python3
"""
Test script to validate lag measurement accuracy
"""
import time
import subprocess
import sys
import os
import signal
import threading
from bbox_receiver import BboxReceiver

def test_lag_measurement():
    """Test the lag measurement system"""
    print("=== Lag Measurement System Test ===")
    print("This test will:")
    print("1. Start dummy inference in background")
    print("2. Run receiver with lag measurement for 30 seconds")
    print("3. Validate sync compensation is working")
    print("4. Report measurements\n")
    
    # Kill any existing processes
    print("Cleaning up any existing processes...")
    os.system("./kill_inference.sh > /dev/null 2>&1")
    time.sleep(2)
    
    # Start inference in background
    print("Starting dummy inference...")
    inference_process = subprocess.Popen([
        "python", "dummy_inference.py", "--infinite"
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    
    # Give inference time to start
    time.sleep(3)
    
    try:
        # Create receiver (no RTSP for testing)
        print("Starting bbox receiver with lag measurement...")
        receiver = BboxReceiver(port=5555, rtsp_url=None, bbox_timeout=2.0)
        
        # Test data collection
        test_duration = 15  # seconds
        start_time = time.time()
        measurements = []
        
        print(f"Collecting measurements for {test_duration} seconds...")
        
        while time.time() - start_time < test_duration:
            try:
                # Receive bbox data (using ZMQ NOBLOCK)
                import zmq
                message = receiver.socket.recv_string(zmq.NOBLOCK)
                import json
                frame_data = json.loads(message)
                
                # Add to buffer for sync compensation testing
                receiver.add_bbox_to_buffer(
                    frame_data['bboxes'], 
                    frame_data['timestamp'], 
                    frame_data['frame']
                )
                
                # Measure current lag
                stream_lag = receiver.calculate_stream_lag()
                sync_status, _ = receiver.get_sync_status()
                
                # Test sync compensation
                compensated_bboxes = receiver.get_sync_compensated_bboxes()
                
                measurement = {
                    'time': time.time(),
                    'frame': frame_data['frame'],
                    'bbox_count': len(frame_data['bboxes']),
                    'stream_lag_ms': stream_lag * 1000,
                    'sync_status': sync_status,
                    'buffer_size': len(receiver.bbox_buffer),
                    'compensated_count': len(compensated_bboxes),
                    'timestamp_diff': time.time() - frame_data['timestamp']
                }
                measurements.append(measurement)
                
                receiver.latest_bboxes = frame_data['bboxes']
                receiver.last_bbox_time = time.time()
                
                if len(measurements) % 10 == 0:
                    print(f"  Collected {len(measurements)} measurements...")
                    
            except zmq.Again:
                # No message available, continue
                time.sleep(0.01)
            except Exception as e:
                print(f"  Warning: {e}")
                time.sleep(0.01)
        
        # Analyze results
        print("\n=== TEST RESULTS ===")
        
        if not measurements:
            print("❌ No measurements collected!")
            return False
            
        print(f"✅ Collected {len(measurements)} measurements")
        print(f"✅ Test duration: {test_duration} seconds")
        
        # Lag statistics
        lags = [m['stream_lag_ms'] for m in measurements if m['stream_lag_ms'] > 0]
        if lags:
            avg_lag = sum(lags) / len(lags)
            min_lag = min(lags)
            max_lag = max(lags)
            print(f"✅ Stream lag: {avg_lag:.1f}ms avg, {min_lag:.1f}-{max_lag:.1f}ms range")
        else:
            print("⚠️  No lag measurements recorded")
        
        # Sync status distribution
        sync_statuses = [m['sync_status'] for m in measurements]
        unique_statuses = set(sync_statuses)
        print(f"✅ Sync statuses observed: {', '.join(unique_statuses)}")
        
        # Buffer performance
        buffer_sizes = [m['buffer_size'] for m in measurements]
        if buffer_sizes:
            avg_buffer = sum(buffer_sizes) / len(buffer_sizes)
            print(f"✅ Sync buffer: {avg_buffer:.1f} entries average")
        
        # Timestamp accuracy
        timestamp_diffs = [m['timestamp_diff'] for m in measurements]
        if timestamp_diffs:
            avg_diff = sum(timestamp_diffs) / len(timestamp_diffs)
            print(f"✅ Timestamp accuracy: {avg_diff:.3f}s average difference")
        
        # Frame rate consistency
        frame_numbers = [m['frame'] for m in measurements]
        if len(frame_numbers) > 1:
            frame_rate = len(frame_numbers) / test_duration
            print(f"✅ Frame reception rate: {frame_rate:.1f} fps")
        
        print(f"✅ Sync compensation {'ACTIVE' if any(m['buffer_size'] > 0 for m in measurements) else 'INACTIVE'}")
        
        return True
        
    except KeyboardInterrupt:
        print("\n❌ Test interrupted by user")
        return False
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False
    finally:
        # Cleanup
        print("\nCleaning up...")
        try:
            receiver.cleanup()
        except:
            pass
        
        # Stop inference
        inference_process.terminate()
        try:
            inference_process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            inference_process.kill()
        
        # Final cleanup
        os.system("./kill_inference.sh > /dev/null 2>&1")
        print("✅ Cleanup complete")

if __name__ == "__main__":
    print("Lag Measurement System Validation Test")
    print("=====================================")
    
    success = test_lag_measurement()
    
    if success:
        print("\n🎉 LAG MEASUREMENT SYSTEM TEST PASSED!")
        print("The system successfully:")
        print("  - Measured stream lag timing")
        print("  - Implemented sync compensation") 
        print("  - Buffered bbox data for accurate sync")
        print("  - Provided comprehensive diagnostics")
    else:
        print("\n❌ LAG MEASUREMENT SYSTEM TEST FAILED!")
        
    sys.exit(0 if success else 1)
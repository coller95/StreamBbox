#!/usr/bin/env python3
import zmq
import json
import time
import cv2
import numpy as np
from typing import Dict, List

class BboxReceiver:
    def __init__(self, port: int = 5555, rtsp_url: str = None, bbox_timeout: float = 2.0):
        self.context = zmq.Context()
        self.socket = self.context.socket(zmq.SUB)
        self.socket.connect(f"tcp://localhost:{port}")
        self.socket.setsockopt(zmq.SUBSCRIBE, b"")
        
        self.cap = None
        self.latest_bboxes = []
        self.last_bbox_time = 0
        self.bbox_timeout = bbox_timeout
        
        # Lag measurement
        self.frame_receive_times = []
        self.stream_start_time = None
        self.current_lag = 0
        self.lag_history = []
        self.frame_count = 0
        self.last_bbox_frame_id = None
        
        # Frame timing diagnostics
        self.frame_process_times = []
        self.dropped_frames = 0
        self.total_frames_processed = 0
        self.last_fps_calc_time = 0
        self.current_fps = 0
        
        # Sync compensation
        self.bbox_buffer = []  # Buffer to store timed bbox data
        self.frame_timestamp = 0
        self.sync_compensation_enabled = True
        
        cv2.setNumThreads(8)
        cv2.setUseOptimized(True)
        
        if rtsp_url:
            self.cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
            if self.cap.isOpened():
                self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                self.cap.set(cv2.CAP_PROP_FPS, 25)
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
                
                actual_fps = self.cap.get(cv2.CAP_PROP_FPS)
                actual_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                actual_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                
                self.stream_start_time = time.time()
                
                print(f"Successfully opened RTSP stream: {rtsp_url}")
                print(f"Stream settings: {actual_width}x{actual_height} @ {actual_fps:.1f}fps")
                print(f"Lag measurement enabled - monitoring sync between stream and bboxes")
            else:
                print(f"Failed to open RTSP stream: {rtsp_url}")
                self.cap = None
        
    def draw_bboxes_on_frame(self, frame, bboxes):
        if frame is None or len(bboxes) == 0:
            return frame
            
        frame_height, frame_width = frame.shape[:2]
        
        x_ratio = frame_width / 1920.0
        y_ratio = frame_height / 1080.0
        
        colors = [(0, 255, 0), (255, 0, 0), (0, 0, 255), (255, 255, 0), (255, 0, 255)]
        
        for i, bbox in enumerate(bboxes):
            x, y = bbox['x'], bbox['y']
            w, h = bbox['width'], bbox['height']
            conf = bbox['confidence']
            
            scaled_x = int(x * x_ratio)
            scaled_y = int(y * y_ratio)
            scaled_w = int(w * x_ratio)
            scaled_h = int(h * y_ratio)
            
            color = colors[i % len(colors)]
            thickness = 2
            
            pt1 = (scaled_x, scaled_y)
            pt2 = (scaled_x + scaled_w, scaled_y + scaled_h)
            cv2.rectangle(frame, pt1, pt2, color, thickness, cv2.LINE_AA)
            
            label = f"ID{i}: {conf:.2f}"
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.5
            font_thickness = 1
            
            (label_w, label_h), _ = cv2.getTextSize(label, font, font_scale, font_thickness)
            
            label_bg_pt1 = (scaled_x, scaled_y - label_h - 8)
            label_bg_pt2 = (scaled_x + label_w + 4, scaled_y)
            cv2.rectangle(frame, label_bg_pt1, label_bg_pt2, color, -1)
            
            text_pt = (scaled_x + 2, scaled_y - 4)
            cv2.putText(frame, label, text_pt, font, font_scale, (0, 0, 0), font_thickness, cv2.LINE_AA)
        
        return frame
    
    def check_bbox_timeout(self):
        current_time = time.time()
        if self.last_bbox_time > 0 and (current_time - self.last_bbox_time) > self.bbox_timeout:
            if self.latest_bboxes:
                print(f"No bbox data received for {self.bbox_timeout}s - clearing drawings")
                self.latest_bboxes = []
    
    def calculate_stream_lag(self):
        current_time = time.time()
        
        # Store frame receive time
        self.frame_receive_times.append(current_time)
        self.frame_count += 1
        
        # Keep only recent frames (last 5 seconds)
        cutoff_time = current_time - 5.0
        self.frame_receive_times = [t for t in self.frame_receive_times if t > cutoff_time]
        
        # Calculate expected vs actual frame timing
        if len(self.frame_receive_times) >= 2:
            expected_frame_interval = 1.0 / 25.0  # 25 FPS
            actual_intervals = []
            
            for i in range(1, min(len(self.frame_receive_times), 25)):
                interval = self.frame_receive_times[-i] - self.frame_receive_times[-i-1]
                actual_intervals.append(interval)
            
            if actual_intervals:
                avg_interval = sum(actual_intervals) / len(actual_intervals)
                # Lag is the difference between expected and actual timing
                frame_lag = avg_interval - expected_frame_interval
                
                # Also consider buffer lag (simplified)
                buffer_lag = 0.1  # Assume 100ms buffer lag
                
                total_lag = max(0, frame_lag + buffer_lag)
                self.current_lag = total_lag
                
                # Keep lag history for smoothing
                self.lag_history.append(total_lag)
                if len(self.lag_history) > 10:
                    self.lag_history.pop(0)
                
                # Return smoothed lag
                return sum(self.lag_history) / len(self.lag_history)
        
        return self.current_lag
    
    def get_sync_status(self):
        if not self.latest_bboxes or self.last_bbox_time == 0:
            return "NO BBOX DATA", (0, 0, 255)  # Red
        
        current_time = time.time()
        bbox_age = current_time - self.last_bbox_time
        
        if bbox_age < 0.5:
            return "SYNCED", (0, 255, 0)  # Green
        elif bbox_age < 1.0:
            return "SLIGHT LAG", (0, 255, 255)  # Yellow
        elif bbox_age < 2.0:
            return "LAGGING", (0, 165, 255)  # Orange
        else:
            return "OUT OF SYNC", (0, 0, 255)  # Red
    
    def get_frame_diagnostics(self):
        current_time = time.time()
        
        # Calculate actual FPS based on processed frames
        if self.last_fps_calc_time == 0:
            self.last_fps_calc_time = current_time
            return {
                'processing_time': 0,
                'avg_processing': 0,
                'dropped_frames': self.dropped_frames,
                'fps_actual': 0
            }
        
        time_diff = current_time - self.last_fps_calc_time
        if time_diff >= 1.0:  # Update FPS every second
            self.current_fps = self.total_frames_processed / time_diff
            self.last_fps_calc_time = current_time
            self.total_frames_processed = 0
        
        # Average processing time
        avg_processing = 0
        if self.frame_process_times:
            avg_processing = sum(self.frame_process_times[-10:]) / len(self.frame_process_times[-10:])
        
        # Latest processing time
        latest_processing = self.frame_process_times[-1] if self.frame_process_times else 0
        
        return {
            'processing_time': latest_processing * 1000,  # Convert to ms
            'avg_processing': avg_processing * 1000,      # Convert to ms
            'dropped_frames': self.dropped_frames,
            'fps_actual': self.current_fps
        }
    
    def add_bbox_to_buffer(self, bboxes, timestamp, frame_id):
        """Add bbox data to buffer with timing information"""
        bbox_entry = {
            'bboxes': bboxes,
            'timestamp': timestamp,
            'frame_id': frame_id,
            'received_at': time.time()
        }
        
        self.bbox_buffer.append(bbox_entry)
        
        # Keep buffer size reasonable (last 5 seconds of data)
        current_time = time.time()
        self.bbox_buffer = [
            entry for entry in self.bbox_buffer 
            if current_time - entry['received_at'] < 5.0
        ]
    
    def get_sync_compensated_bboxes(self):
        """Get the best bbox data for current frame with lag compensation"""
        if not self.sync_compensation_enabled or not self.bbox_buffer:
            return self.latest_bboxes
        
        current_time = time.time()
        stream_lag = self.calculate_stream_lag()
        
        # Target timestamp: current time minus stream lag
        target_timestamp = current_time - stream_lag
        
        # Find the bbox data closest to target timestamp
        best_entry = None
        min_time_diff = float('inf')
        
        for entry in self.bbox_buffer:
            # Use the original bbox timestamp, not when we received it
            time_diff = abs(entry['timestamp'] - target_timestamp)
            
            if time_diff < min_time_diff:
                min_time_diff = time_diff
                best_entry = entry
        
        if best_entry and min_time_diff < 1.0:  # Only use if within 1 second
            return best_entry['bboxes']
        else:
            # Fall back to latest if no good match
            return self.latest_bboxes
    
    def receive_and_display_with_video(self):
        print("Lag-aware bbox receiver started...")
        print(f"Hardware: Intel i9-13900H, OpenCV {cv2.__version__}")
        print(f"Bbox timeout: {self.bbox_timeout}s")
        print("Lag measurement: ENABLED")
        print("Press 'q' to quit, 'l' to toggle lag info\n")
        
        frame_skip = 0
        max_fps = 30
        frame_time = 1.0 / max_fps
        last_frame_time = 0
        
        cv2.namedWindow('RTSP Stream with Bboxes', cv2.WINDOW_AUTOSIZE)
        
        try:
            while True:
                current_time = time.time()
                self.check_bbox_timeout()
                
                if self.cap and self.cap.isOpened():
                    if current_time - last_frame_time >= frame_time:
                        ret, frame = self.cap.read()
                        if ret:
                            if frame_skip == 0:
                                # Start frame processing timing
                                frame_start_time = time.time()
                                
                                # Calculate lag and sync status
                                stream_lag = self.calculate_stream_lag()
                                sync_status, status_color = self.get_sync_status()
                                diagnostics = self.get_frame_diagnostics()
                                
                                # Get sync-compensated bboxes for this frame
                                compensated_bboxes = self.get_sync_compensated_bboxes()
                                frame_with_bboxes = self.draw_bboxes_on_frame(frame, compensated_bboxes)
                                
                                # Enhanced status with lag information
                                fps_display = f"FPS: {1.0/(current_time - last_frame_time):.1f}" if last_frame_time > 0 else "FPS: --"
                                fps_actual = f"Actual: {diagnostics['fps_actual']:.1f}" if diagnostics['fps_actual'] > 0 else "Actual: --"
                                objects_text = f"Objects: {len(compensated_bboxes)}"
                                
                                # Sync compensation status
                                comp_status = "SYNC-COMP" if self.sync_compensation_enabled and len(self.bbox_buffer) > 0 else "NO-COMP"
                                buffer_size = len(self.bbox_buffer)
                                
                                # Stream lag information
                                stream_lag_ms = stream_lag * 1000
                                lag_text = f"Stream Lag: {stream_lag_ms:.0f}ms"
                                
                                # Bbox data age
                                if self.last_bbox_time > 0:
                                    bbox_age = current_time - self.last_bbox_time
                                    bbox_text = f"Bbox Age: {bbox_age:.1f}s"
                                else:
                                    bbox_text = "Bbox Age: No data"
                                
                                # Sync status with color coding
                                sync_text = f"Sync: {sync_status}"
                                
                                # Frame timing diagnostics
                                frame_info = f"Frame #{self.frame_count}"
                                process_text = f"Process: {diagnostics['processing_time']:.1f}ms (avg: {diagnostics['avg_processing']:.1f}ms)"
                                dropped_text = f"Dropped: {diagnostics['dropped_frames']}"
                                comp_text = f"{comp_status} (Buffer: {buffer_size})"
                                
                                # Display all information
                                y_offset = 25
                                line_height = 22
                                
                                # Basic info (white text)
                                cv2.putText(frame_with_bboxes, fps_display, (10, y_offset), 
                                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
                                cv2.putText(frame_with_bboxes, fps_actual, (150, y_offset), 
                                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
                                y_offset += line_height
                                
                                cv2.putText(frame_with_bboxes, objects_text, (10, y_offset), 
                                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
                                cv2.putText(frame_with_bboxes, frame_info, (150, y_offset), 
                                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
                                y_offset += line_height
                                
                                # Lag information (yellow text for visibility)
                                cv2.putText(frame_with_bboxes, lag_text, (10, y_offset), 
                                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA)
                                y_offset += line_height
                                
                                cv2.putText(frame_with_bboxes, bbox_text, (10, y_offset), 
                                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA)
                                y_offset += line_height
                                
                                # Processing diagnostics (cyan text)
                                cv2.putText(frame_with_bboxes, process_text, (10, y_offset), 
                                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1, cv2.LINE_AA)
                                y_offset += line_height
                                
                                cv2.putText(frame_with_bboxes, dropped_text, (10, y_offset), 
                                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1, cv2.LINE_AA)
                                y_offset += line_height
                                
                                # Sync status (color-coded based on status)
                                cv2.putText(frame_with_bboxes, sync_text, (10, y_offset), 
                                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, status_color, 1, cv2.LINE_AA)
                                y_offset += line_height
                                
                                # Sync compensation status (magenta text)
                                comp_color = (255, 0, 255) if comp_status == "SYNC-COMP" else (128, 128, 128)
                                cv2.putText(frame_with_bboxes, comp_text, (10, y_offset), 
                                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, comp_color, 1, cv2.LINE_AA)
                                
                                cv2.imshow('RTSP Stream with Bboxes', frame_with_bboxes)
                                
                                # End frame processing timing
                                frame_end_time = time.time()
                                processing_time = frame_end_time - frame_start_time
                                self.frame_process_times.append(processing_time)
                                
                                # Keep only recent processing times
                                if len(self.frame_process_times) > 30:
                                    self.frame_process_times.pop(0)
                                
                                self.total_frames_processed += 1
                                last_frame_time = current_time
                            else:
                                self.dropped_frames += 1
                            
                            frame_skip = (frame_skip + 1) % 2
                
                try:
                    message = self.socket.recv_string(zmq.NOBLOCK)
                    frame_data = json.loads(message)
                    
                    frame_num = frame_data['frame']
                    timestamp = frame_data['timestamp']
                    bboxes = frame_data['bboxes']
                    
                    # Update latest for backward compatibility
                    self.latest_bboxes = bboxes
                    self.last_bbox_time = current_time
                    
                    # Add to sync compensation buffer
                    self.add_bbox_to_buffer(bboxes, timestamp, frame_num)
                    
                    if frame_num % 10 == 0:
                        print(f"Frame {frame_num}: {len(bboxes)} objects (buffered for sync)")
                    
                except zmq.Again:
                    pass
                
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q'):
                    break
                elif key == ord('f'):
                    cv2.setWindowProperty('RTSP Stream with Bboxes', cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
                elif key == 27:
                    cv2.setWindowProperty('RTSP Stream with Bboxes', cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_NORMAL)
                    
                time.sleep(0.001)
                
        except KeyboardInterrupt:
            print("\nReceiver stopped by user")
        finally:
            self.cleanup()
    
    def receive_and_display(self):
        print("Bbox receiver started. Waiting for data...")
        print("Press Ctrl+C to stop\n")
        
        try:
            while True:
                message = self.socket.recv_string(zmq.NOBLOCK)
                frame_data = json.loads(message)
                
                frame_num = frame_data['frame']
                timestamp = frame_data['timestamp']
                bboxes = frame_data['bboxes']
                
                print(f"Received Frame {frame_num} (timestamp: {timestamp:.3f})")
                print(f"  Number of objects: {len(bboxes)}")
                
                for i, bbox in enumerate(bboxes):
                    x, y = bbox['x'], bbox['y']
                    w, h = bbox['width'], bbox['height']
                    conf = bbox['confidence']
                    print(f"  Object {i}: bbox=({x:.1f}, {y:.1f}, {w:.1f}, {h:.1f}) conf={conf:.3f}")
                
                print("-" * 50)
                
        except zmq.Again:
            time.sleep(0.01)
        except KeyboardInterrupt:
            print("\nReceiver stopped by user")
        finally:
            self.cleanup()
    
    def receive_batch(self, timeout_ms: int = 5000) -> List[Dict]:
        received_frames = []
        start_time = time.time() * 1000
        
        print("Receiving batch of frames...")
        
        while (time.time() * 1000 - start_time) < timeout_ms:
            try:
                message = self.socket.recv_string(zmq.NOBLOCK)
                frame_data = json.loads(message)
                received_frames.append(frame_data)
                print(f"Received frame {frame_data['frame']}")
                
            except zmq.Again:
                time.sleep(0.01)
                continue
        
        print(f"Batch complete: received {len(received_frames)} frames")
        return received_frames
    
    def cleanup(self):
        if self.cap:
            self.cap.release()
        cv2.destroyAllWindows()
        self.socket.close()
        self.context.term()

def draw_ascii_bbox(frame_data: Dict, canvas_width: int = 80, canvas_height: int = 20):
    canvas = [[' ' for _ in range(canvas_width)] for _ in range(canvas_height)]
    
    bboxes = frame_data['bboxes']
    
    for i, bbox in enumerate(bboxes):
        x_ratio = bbox['x'] / 1920
        y_ratio = bbox['y'] / 1080
        w_ratio = bbox['width'] / 1920
        h_ratio = bbox['height'] / 1080
        
        start_x = max(0, int(x_ratio * canvas_width))
        start_y = max(0, int(y_ratio * canvas_height))
        end_x = min(canvas_width - 1, int((x_ratio + w_ratio) * canvas_width))
        end_y = min(canvas_height - 1, int((y_ratio + h_ratio) * canvas_height))
        
        char = str(i)
        
        for y in range(start_y, end_y + 1):
            for x in range(start_x, end_x + 1):
                if y < len(canvas) and x < len(canvas[y]):
                    if y == start_y or y == end_y or x == start_x or x == end_x:
                        canvas[y][x] = char
    
    print(f"Frame {frame_data['frame']} Visualization:")
    for row in canvas:
        print(''.join(row))
    print()

if __name__ == "__main__":
    import sys
    
    rtsp_url = "rtsp://admin:Password@192.168.1.122:554/Streaming/Channels/102"
    
    if len(sys.argv) > 1 and sys.argv[1] == "--batch":
        receiver = BboxReceiver()
        frames = receiver.receive_batch(timeout_ms=10000)
        
        for frame in frames[-5:]:
            draw_ascii_bbox(frame)
        
        receiver.cleanup()
    elif len(sys.argv) > 1 and sys.argv[1] == "--video":
        receiver = BboxReceiver(rtsp_url=rtsp_url)
        receiver.receive_and_display_with_video()
    else:
        receiver = BboxReceiver()
        receiver.receive_and_display()
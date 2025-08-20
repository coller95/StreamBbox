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
                
                print(f"Successfully opened RTSP stream: {rtsp_url}")
                print(f"Stream settings: {actual_width}x{actual_height} @ {actual_fps:.1f}fps")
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
    
    def receive_and_display_with_video(self):
        print("Optimized bbox receiver with video started...")
        print(f"Hardware: Intel i9-13900H, OpenCV {cv2.__version__}")
        print(f"Bbox timeout: {self.bbox_timeout}s")
        print("Press 'q' to quit\n")
        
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
                                frame_with_bboxes = self.draw_bboxes_on_frame(frame, self.latest_bboxes)
                                
                                status_text = f"Objects: {len(self.latest_bboxes)}"
                                if self.last_bbox_time > 0:
                                    time_since_last = current_time - self.last_bbox_time
                                    status_text += f" | Last: {time_since_last:.1f}s"
                                else:
                                    status_text += " | No data"
                                
                                fps_text = f"FPS: {1.0/(current_time - last_frame_time):.1f}" if last_frame_time > 0 else "FPS: --"
                                
                                cv2.putText(frame_with_bboxes, status_text, (10, 30), 
                                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
                                cv2.putText(frame_with_bboxes, fps_text, (10, 60), 
                                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
                                
                                cv2.imshow('RTSP Stream with Bboxes', frame_with_bboxes)
                                last_frame_time = current_time
                            
                            frame_skip = (frame_skip + 1) % 2
                
                try:
                    message = self.socket.recv_string(zmq.NOBLOCK)
                    frame_data = json.loads(message)
                    
                    frame_num = frame_data['frame']
                    timestamp = frame_data['timestamp']
                    bboxes = frame_data['bboxes']
                    
                    self.latest_bboxes = bboxes
                    self.last_bbox_time = current_time
                    
                    if frame_num % 10 == 0:
                        print(f"Frame {frame_num}: {len(bboxes)} objects")
                    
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
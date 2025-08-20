#!/usr/bin/env python3
import random
import time
import json
import socket
import signal
import sys
from typing import List, Dict, Tuple
import numpy as np
import zmq

class BoundingBox:
    def __init__(self, x: float, y: float, width: float, height: float, confidence: float = 1.0):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.confidence = confidence
    
    def to_dict(self) -> Dict:
        return {
            'x': self.x,
            'y': self.y,
            'width': self.width,
            'height': self.height,
            'confidence': self.confidence
        }

class DummyInference:
    def __init__(self, image_width: int = 1920, image_height: int = 1080):
        self.image_width = image_width
        self.image_height = image_height
        
    def generate_random_bbox(self) -> BoundingBox:
        max_width = self.image_width * 0.3
        max_height = self.image_height * 0.3
        min_width = 20
        min_height = 20
        
        width = random.uniform(min_width, max_width)
        height = random.uniform(min_height, max_height)
        
        x = random.uniform(0, self.image_width - width)
        y = random.uniform(0, self.image_height - height)
        
        confidence = random.uniform(0.5, 1.0)
        
        return BoundingBox(x, y, width, height, confidence)
    
    def generate_trajectory(self, num_frames: int = 50, num_objects: int = 3) -> List[List[BoundingBox]]:
        trajectory = []
        
        objects = []
        for _ in range(num_objects):
            initial_bbox = self.generate_random_bbox()
            velocity_x = random.uniform(-5, 5)
            velocity_y = random.uniform(-5, 5)
            objects.append({
                'bbox': initial_bbox,
                'velocity': (velocity_x, velocity_y)
            })
        
        for frame_idx in range(num_frames):
            frame_bboxes = []
            
            for obj in objects:
                bbox = obj['bbox']
                vx, vy = obj['velocity']
                
                new_x = bbox.x + vx
                new_y = bbox.y + vy
                
                if new_x < 0 or new_x + bbox.width > self.image_width:
                    vx = -vx
                    new_x = max(0, min(new_x, self.image_width - bbox.width))
                
                if new_y < 0 or new_y + bbox.height > self.image_height:
                    vy = -vy
                    new_y = max(0, min(new_y, self.image_height - bbox.height))
                
                obj['velocity'] = (vx, vy)
                
                bbox.x = new_x
                bbox.y = new_y
                bbox.confidence = random.uniform(0.5, 1.0)
                
                noise_x = random.uniform(-2, 2)
                noise_y = random.uniform(-2, 2)
                bbox.x += noise_x
                bbox.y += noise_y
                
                frame_bboxes.append(BoundingBox(bbox.x, bbox.y, bbox.width, bbox.height, bbox.confidence))
            
            trajectory.append(frame_bboxes)
        
        return trajectory

def check_port_available(port: int) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(('', port))
            return True
    except OSError:
        return False

def signal_handler(signum, frame):
    print("\nReceived interrupt signal, shutting down gracefully...")
    sys.exit(0)

def run_dummy_inference(infinite: bool = False, port: int = 5555):
    print(f"Starting dummy inference... (infinite={infinite})")
    
    if not check_port_available(port):
        print(f"Error: Port {port} is already in use!")
        print(f"Kill existing process with: lsof -ti :{port} | xargs kill")
        return False
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    context = zmq.Context()
    zmq_socket = None
    
    try:
        zmq_socket = context.socket(zmq.PUB)
        zmq_socket.setsockopt(zmq.LINGER, 1000)
        zmq_socket.bind(f"tcp://*:{port}")
        print(f"Successfully bound to port {port}")
        
        time.sleep(1)
        
        inference = DummyInference()
        
        if infinite:
            print("Running infinite inference - Press Ctrl+C to stop")
            frame_counter = 0
            
            try:
                while True:
                    trajectory = inference.generate_trajectory(num_frames=30, num_objects=2)
                    
                    for frame_idx, frame_bboxes in enumerate(trajectory):
                        global_frame_idx = frame_counter * 30 + frame_idx
                        
                        frame_data = {
                            'frame': global_frame_idx,
                            'timestamp': time.time(),
                            'bboxes': [bbox.to_dict() for bbox in frame_bboxes]
                        }
                        
                        message = json.dumps(frame_data)
                        zmq_socket.send_string(message)
                        
                        print(f"Frame {global_frame_idx}: {len(frame_bboxes)} objects detected (sent via ZeroMQ)")
                        for i, bbox in enumerate(frame_bboxes):
                            print(f"  Object {i}: x={bbox.x:.1f}, y={bbox.y:.1f}, w={bbox.width:.1f}, h={bbox.height:.1f}, conf={bbox.confidence:.3f}")
                        
                        time.sleep(0.1)
                    
                    frame_counter += 1
                    
                    if frame_counter % 10 == 0:
                        print(f"\nCompleted {frame_counter * 30} frames...")
                            
            except KeyboardInterrupt:
                print(f"\nInference stopped by user after {frame_counter * 30 + frame_idx + 1} frames.")
            except Exception as e:
                print(f"\nError during inference: {e}")
        else:
            trajectory = inference.generate_trajectory(num_frames=30, num_objects=2)
            
            results = []
            for frame_idx, frame_bboxes in enumerate(trajectory):
                frame_data = {
                    'frame': frame_idx,
                    'timestamp': time.time(),
                    'bboxes': [bbox.to_dict() for bbox in frame_bboxes]
                }
                results.append(frame_data)
                
                message = json.dumps(frame_data)
                zmq_socket.send_string(message)
                
                print(f"Frame {frame_idx}: {len(frame_bboxes)} objects detected (sent via ZeroMQ)")
                for i, bbox in enumerate(frame_bboxes):
                    print(f"  Object {i}: x={bbox.x:.1f}, y={bbox.y:.1f}, w={bbox.width:.1f}, h={bbox.height:.1f}, conf={bbox.confidence:.3f}")
                
                time.sleep(0.1)
            
            with open('trajectory_results.json', 'w') as f:
                json.dump(results, f, indent=2)
            
            print(f"\nInference complete! Generated trajectory with {len(trajectory)} frames.")
            print("Results saved to 'trajectory_results.json' and sent via ZeroMQ")
    
    except zmq.error.ZMQError as e:
        print(f"ZeroMQ error: {e}")
        return False
    except Exception as e:
        print(f"Unexpected error: {e}")
        return False
    finally:
        if zmq_socket:
            zmq_socket.close()
        context.term()
        print("ZeroMQ resources cleaned up")
    
    return True

if __name__ == "__main__":
    import sys
    
    infinite = len(sys.argv) > 1 and sys.argv[1] == "--infinite"
    port = 5555
    
    if len(sys.argv) > 2 and sys.argv[2].startswith("--port="):
        try:
            port = int(sys.argv[2].split("=")[1])
        except ValueError:
            print("Invalid port number, using default 5555")
            port = 5555
    
    success = run_dummy_inference(infinite=infinite, port=port)
    sys.exit(0 if success else 1)
#include <iostream>
#include <fstream>
#include <iomanip>
#include <vector>
#include <random>
#include <chrono>
#include <thread>
#include <csignal>
#include <cstring>
#include <sys/socket.h>
#include <netinet/in.h>
#include <unistd.h>
#include <zmq.hpp>
#include <sstream>
#include <string>

// Helper to format doubles as JSON numbers
static std::string dbl_to_str(double v, int precision = 3) {
    std::ostringstream oss;
    oss << std::fixed << std::setprecision(precision) << v;
    return oss.str();
}

class BoundingBox {
public:
    double x, y, width, height, confidence;
    
    BoundingBox(double x = 0.0, double y = 0.0, double width = 0.0, double height = 0.0, double confidence = 1.0)
        : x(x), y(y), width(width), height(height), confidence(confidence) {}
    
    // Return a compact JSON string representation of this bounding box
    std::string to_json_string() const {
        return std::string("{") 
            + "\"x\":" + dbl_to_str(x, 3)
            + ",\"y\":" + dbl_to_str(y, 3)
            + ",\"width\":" + dbl_to_str(width, 3)
            + ",\"height\":" + dbl_to_str(height, 3)
            + ",\"confidence\":" + dbl_to_str(confidence, 3)
            + "}";
    }
};

class DummyInference {
private:
    int image_width, image_height;
    std::mt19937 rng;
    std::uniform_real_distribution<double> uniform_dist;
    
public:
    DummyInference(int width = 1920, int height = 1080) 
        : image_width(width), image_height(height), rng(std::chrono::steady_clock::now().time_since_epoch().count()) {}
    
    BoundingBox generate_random_bbox() {
        double max_width = image_width * 0.3;
        double max_height = image_height * 0.3;
        double min_width = 20.0;
        double min_height = 20.0;
        
        std::uniform_real_distribution<double> width_dist(min_width, max_width);
        std::uniform_real_distribution<double> height_dist(min_height, max_height);
        std::uniform_real_distribution<double> conf_dist(0.5, 1.0);
        
        double width = width_dist(rng);
        double height = height_dist(rng);
        
        std::uniform_real_distribution<double> x_dist(0.0, image_width - width);
        std::uniform_real_distribution<double> y_dist(0.0, image_height - height);
        
        double x = x_dist(rng);
        double y = y_dist(rng);
        double confidence = conf_dist(rng);
        
        return BoundingBox(x, y, width, height, confidence);
    }
    
    std::vector<std::vector<BoundingBox>> generate_trajectory(int num_frames = 50, int num_objects = 3) {
        std::vector<std::vector<BoundingBox>> trajectory;
        
        // Initialize objects with bboxes and velocities
        struct MovingObject {
            BoundingBox bbox;
            double velocity_x, velocity_y;
        };
        
        std::vector<MovingObject> objects;
        std::uniform_real_distribution<double> vel_dist(-5.0, 5.0);
        std::uniform_real_distribution<double> noise_dist(-2.0, 2.0);
        std::uniform_real_distribution<double> conf_dist(0.5, 1.0);
        
        // Initialize objects
        for (int i = 0; i < num_objects; i++) {
            MovingObject obj;
            obj.bbox = generate_random_bbox();
            obj.velocity_x = vel_dist(rng);
            obj.velocity_y = vel_dist(rng);
            objects.push_back(obj);
        }
        
        // Generate trajectory frames
        for (int frame_idx = 0; frame_idx < num_frames; frame_idx++) {
            std::vector<BoundingBox> frame_bboxes;
            
            for (auto& obj : objects) {
                // Update position
                double new_x = obj.bbox.x + obj.velocity_x;
                double new_y = obj.bbox.y + obj.velocity_y;
                
                // Boundary collision detection
                if (new_x < 0 || new_x + obj.bbox.width > image_width) {
                    obj.velocity_x = -obj.velocity_x;
                    new_x = std::max(0.0, std::min(new_x, (double)(image_width) - obj.bbox.width));
                }
                
                if (new_y < 0 || new_y + obj.bbox.height > image_height) {
                    obj.velocity_y = -obj.velocity_y;
                    new_y = std::max(0.0, std::min(new_y, (double)(image_height) - obj.bbox.height));
                }
                
                // Update position with noise
                obj.bbox.x = new_x + noise_dist(rng);
                obj.bbox.y = new_y + noise_dist(rng);
                obj.bbox.confidence = conf_dist(rng);
                
                // Add to frame
                frame_bboxes.push_back(obj.bbox);
            }
            
            trajectory.push_back(frame_bboxes);
        }
        
        return trajectory;
    }
};

// Global flag for signal handling
volatile sig_atomic_t should_stop = 0;

void signal_handler(int) {
    std::cout << "\nReceived interrupt signal, shutting down gracefully..." << std::endl;
    should_stop = 1;
}

bool check_port_available(int port) {
    int sock = socket(AF_INET, SOCK_STREAM, 0);
    if (sock < 0) {
        return false;
    }
    
    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = INADDR_ANY;
    addr.sin_port = htons(port);
    
    int result = bind(sock, (struct sockaddr*)&addr, sizeof(addr));
    close(sock);
    
    return result == 0;
}

double get_current_timestamp() {
    auto now = std::chrono::system_clock::now();
    auto duration = now.time_since_epoch();
    auto seconds = std::chrono::duration_cast<std::chrono::duration<double>>(duration);
    return seconds.count();
}

bool run_dummy_inference(bool infinite = false, int port = 5555) {
    std::cout << "Starting C++ dummy inference... (infinite=" << (infinite ? "true" : "false") << ")" << std::endl;
    
    if (!check_port_available(port)) {
        std::cout << "Error: Port " << port << " is already in use!" << std::endl;
        std::cout << "Kill existing process with: lsof -ti :" << port << " | xargs kill" << std::endl;
        return false;
    }

    // Set up signal handlers
    signal(SIGINT, signal_handler);
    signal(SIGTERM, signal_handler);
    
    try {
        // Initialize ZeroMQ
        zmq::context_t context(1);
        zmq::socket_t socket(context, zmq::socket_type::pub);
        
        socket.set(zmq::sockopt::linger, 1000);
        
        std::string address = "tcp://*:" + std::to_string(port);
        socket.bind(address);
        std::cout << "Successfully bound to port " << port << std::endl;
        
        // Allow subscribers to connect
        std::this_thread::sleep_for(std::chrono::milliseconds(1000));
        
        DummyInference inference;
        
        if (infinite) {
            std::cout << "Running infinite C++ inference - Press Ctrl+C to stop" << std::endl;
            int frame_counter = 0;
            
            while (!should_stop) {
                auto trajectory = inference.generate_trajectory(30, 2);
                
                for (size_t frame_idx = 0; frame_idx < trajectory.size() && !should_stop; frame_idx++) {
                    int global_frame_idx = frame_counter * 30 + frame_idx;
                    
                    // Build JSON message manually as a string
                    std::string bboxes_array = "[";
                    for (size_t bi = 0; bi < trajectory[frame_idx].size(); ++bi) {
                        if (bi) bboxes_array += ",";
                        bboxes_array += trajectory[frame_idx][bi].to_json_string();
                    }
                    bboxes_array += "]";
                    
                    std::string message = std::string("{\"frame\":") + std::to_string(global_frame_idx)
                        + ",\"timestamp\":" + dbl_to_str(get_current_timestamp(), 6)
                        + ",\"bboxes\":" + bboxes_array
                        + "}";
                    
                    // Send via ZeroMQ
                    zmq::message_t zmq_msg(message.size());
                    memcpy(zmq_msg.data(), message.c_str(), message.size());
                    socket.send(zmq_msg, zmq::send_flags::dontwait);
                    
                    std::cout << "Frame " << global_frame_idx << ": " << trajectory[frame_idx].size() 
                              << " objects detected (sent via ZeroMQ)" << std::endl;
                    
                    for (size_t i = 0; i < trajectory[frame_idx].size(); i++) {
                        const auto& bbox = trajectory[frame_idx][i];
                        std::cout << "  Object " << i << ": x=" << std::fixed << std::setprecision(1) 
                                  << bbox.x << ", y=" << bbox.y << ", w=" << bbox.width 
                                  << ", h=" << bbox.height << ", conf=" << std::setprecision(3) 
                                  << bbox.confidence << std::endl;
                    }
                    
                    std::this_thread::sleep_for(std::chrono::milliseconds(100));
                }
                
                frame_counter++;
                
                if (frame_counter % 10 == 0) {
                    std::cout << "\nCompleted " << frame_counter * 30 << " frames..." << std::endl;
                }
            }
            
            std::cout << "\nC++ Inference stopped by user after " 
                      << frame_counter * 30 << " frames." << std::endl;
        } else {
            // Single trajectory mode
            auto trajectory = inference.generate_trajectory(30, 2);
            std::vector<std::string> results;
            
            for (size_t frame_idx = 0; frame_idx < trajectory.size(); frame_idx++) {
                // Build JSON message manually as a string
                std::string bboxes_array = "[";
                for (size_t bi = 0; bi < trajectory[frame_idx].size(); ++bi) {
                    if (bi) bboxes_array += ",";
                    bboxes_array += trajectory[frame_idx][bi].to_json_string();
                }
                bboxes_array += "]";
                
                std::string message = std::string("{\"frame\":") + std::to_string(frame_idx)
                    + ",\"timestamp\":" + dbl_to_str(get_current_timestamp(), 6)
                    + ",\"bboxes\":" + bboxes_array
                    + "}";
                
                results.push_back(message);
                
                // Send via ZeroMQ
                zmq::message_t zmq_msg(message.size());
                memcpy(zmq_msg.data(), message.c_str(), message.size());
                socket.send(zmq_msg, zmq::send_flags::dontwait);
                
                std::cout << "Frame " << frame_idx << ": " << trajectory[frame_idx].size() 
                          << " objects detected (sent via ZeroMQ)" << std::endl;
                
                for (size_t i = 0; i < trajectory[frame_idx].size(); i++) {
                    const auto& bbox = trajectory[frame_idx][i];
                    std::cout << "  Object " << i << ": x=" << std::fixed << std::setprecision(1) 
                              << bbox.x << ", y=" << bbox.y << ", w=" << bbox.width 
                              << ", h=" << bbox.height << ", conf=" << std::setprecision(3) 
                              << bbox.confidence << std::endl;
                }
                
                std::this_thread::sleep_for(std::chrono::milliseconds(100));
            }
            
            // Save results to file as a JSON array of objects (compact)
            std::ofstream file("trajectory_results_cpp.json");
            if (file.is_open()) {
                file << "[\n";
                for (size_t i = 0; i < results.size(); ++i) {
                    file << "  " << results[i];
                    if (i + 1 < results.size()) file << ",\n";
                    else file << "\n";
                }
                file << "]";
                file.close();
            }
            
            std::cout << "\nC++ Inference complete! Generated trajectory with " 
                      << trajectory.size() << " frames." << std::endl;
            std::cout << "Results saved to 'trajectory_results_cpp.json' and sent via ZeroMQ" << std::endl;
        }
        
    } catch (const std::exception& e) {
        std::cout << "Error: " << e.what() << std::endl;
        return false;
    }
    
    std::cout << "ZeroMQ resources cleaned up" << std::endl;
    return true;
}

int main(int argc, char* argv[]) {
    bool infinite = false;
    int port = 5555;
    
    // Parse command line arguments
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--infinite") == 0) {
            infinite = true;
        } else if (strncmp(argv[i], "--port=", 7) == 0) {
            port = std::stoi(argv[i] + 7);
        }
    }
    
    bool success = run_dummy_inference(infinite, port);
    return success ? 0 : 1;
}
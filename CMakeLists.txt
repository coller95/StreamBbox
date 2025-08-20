cmake_minimum_required(VERSION 3.12)
project(StreamBbox)

# Set C++ standard
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Set build type
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()

# Compiler flags
set(CMAKE_CXX_FLAGS_RELEASE "-O3 -DNDEBUG")
set(CMAKE_CXX_FLAGS_DEBUG "-g -O0")
set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -Wall -Wextra")

# Add third-party dependencies as subdirectories
message(STATUS "Adding third-party dependencies...")

# Add nlohmann/json (header-only)
add_subdirectory(third_party/json)

# Add libzmq
set(BUILD_SHARED OFF CACHE BOOL "Build shared libraries")
set(BUILD_STATIC ON CACHE BOOL "Build static libraries") 
set(BUILD_TESTS OFF CACHE BOOL "Build tests")
set(ENABLE_DRAFTS OFF CACHE BOOL "Enable draft APIs")
set(ENABLE_CURVE OFF CACHE BOOL "Enable CURVE security")
add_subdirectory(third_party/libzmq)

# Add cppzmq (header-only wrapper for libzmq)
set(CPPZMQ_BUILD_TESTS OFF CACHE BOOL "Build tests")
add_subdirectory(third_party/cppzmq)

# Include directories
include_directories(third_party/libzmq/include)
include_directories(third_party/cppzmq)
include_directories(third_party/json/include)

# Add executable
add_executable(dummy_inference dummy_inference.cpp)

# Link libraries
target_link_libraries(dummy_inference 
    libzmq-static
    nlohmann_json::nlohmann_json
    pthread
)

# Set target properties
set_target_properties(dummy_inference PROPERTIES
    OUTPUT_NAME "dummy_inference_cpp"
)

# Install target
install(TARGETS dummy_inference DESTINATION bin)

# Print configuration info
message(STATUS "Configuration Summary:")
message(STATUS "  Project: ${PROJECT_NAME}")
message(STATUS "  Build Type: ${CMAKE_BUILD_TYPE}")
message(STATUS "  C++ Standard: ${CMAKE_CXX_STANDARD}")
message(STATUS "  Compiler: ${CMAKE_CXX_COMPILER_ID}")
message(STATUS "  ZeroMQ: Built from source (static)")
message(STATUS "  nlohmann/json: Built from source (header-only)")
message(STATUS "  Output: dummy_inference_cpp")

# Custom target for cleaning submodules
add_custom_target(clean-submodules
    COMMAND git submodule foreach --recursive git clean -xfd
    COMMAND git submodule foreach --recursive git reset --hard
    WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
    COMMENT "Cleaning all submodules"
)
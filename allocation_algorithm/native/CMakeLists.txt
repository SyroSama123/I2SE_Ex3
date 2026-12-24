cmake_minimum_required(VERSION 3.16)
project(elevator_allocator LANGUAGES CXX)
add_executable(elevator_allocator main.cpp)
target_compile_features(elevator_allocator PRIVATE cxx_std_17)

# The optional offline teacher is not part of ESP32 firmware.
add_executable(generate_training_data EXCLUDE_FROM_ALL ../../research/generate_training_data.cpp)
target_compile_features(generate_training_data PRIVATE cxx_std_17)

# Offline trace-based teacher for the traffic-aware selector.
add_executable(traffic_teacher EXCLUDE_FROM_ALL ../../research/traffic_teacher.cpp)
target_compile_features(traffic_teacher PRIVATE cxx_std_17)

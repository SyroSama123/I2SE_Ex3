cmake_minimum_required(VERSION 3.16)
project(elevator_allocator LANGUAGES CXX)
add_executable(elevator_allocator main.cpp)
target_compile_features(elevator_allocator PRIVATE cxx_std_17)

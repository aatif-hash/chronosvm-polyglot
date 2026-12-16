CC := gcc
CXX := g++
CFLAGS := -std=c11 -O3 -Wall -Wextra -Wpedantic -fPIC
CXXFLAGS := -std=c++20 -O3 -Wall -Wextra -Wpedantic -fPIC -pthread -Icore_alloc -Ivm_cpp20

BUILD_DIR := build
LIB_TARGET := $(BUILD_DIR)/libchronos_vm.so

.PHONY: all clean test

all: $(LIB_TARGET)

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

$(BUILD_DIR)/arena.o: core_alloc/arena.c core_alloc/arena.h | $(BUILD_DIR)
	$(CC) $(CFLAGS) -c core_alloc/arena.c -o $(BUILD_DIR)/arena.o

$(LIB_TARGET): $(BUILD_DIR)/arena.o vm_cpp20/vm_engine.cpp vm_cpp20/bytecode.hpp
	$(CXX) $(CXXFLAGS) -shared vm_cpp20/vm_engine.cpp $(BUILD_DIR)/arena.o -o $(LIB_TARGET)

test: all
	PYTHONPATH=. python3 -m unittest discover -s tests -v
	node --check inspector_node/inspector.mjs

clean:
	rm -rf $(BUILD_DIR)

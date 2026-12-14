QXX ?= q++
HOST_CXX ?= g++
QNX_VARIANT ?=
QNX_VARIANT_OPTION ?=
QNX_CXXFLAGS ?=
QNX_GATEWAY_LDFLAGS ?=
BUILD_DIR ?= build
COMMON = common
SAFETY = safetyd
GATEWAY = gateway
SIMULATOR = simulator
CORE_SOURCES = $(SAFETY)/validator.cpp $(SAFETY)/state_machine.cpp \
		$(SAFETY)/watchdog.cpp $(SAFETY)/fault_manager.cpp \
		$(SAFETY)/supervisor.cpp
PORTABLE_SOURCES = $(CORE_SOURCES) $(GATEWAY)/protocol_parser.cpp \
		$(SIMULATOR)/robot_model.cpp

.PHONY: all qnx check-qnx-config host-test host-test-sanitized host-simulator host-benchmark clean

all: qnx

qnx: $(BUILD_DIR)/sentinel-safetyd $(BUILD_DIR)/sentinel-gateway \
		$(BUILD_DIR)/sentinel-simulator

check-qnx-config:
	@test -n "$(QNX_VARIANT)" && \
		test -n "$(QNX_VARIANT_OPTION)" && \
		test -n "$(QNX_CXXFLAGS)" || { \
		echo "Set QNX_VARIANT, QNX_VARIANT_OPTION, and QNX_CXXFLAGS from the installed SDP documentation."; \
		exit 1; \
	}

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

$(BUILD_DIR)/sentinel-safetyd: $(SAFETY)/main.cpp $(SAFETY)/ipc_server.cpp \
		$(SAFETY)/supervisor.cpp $(SAFETY)/fault_manager.cpp \
		$(SAFETY)/validator.cpp $(SAFETY)/state_machine.cpp \
		$(SAFETY)/watchdog.cpp | $(BUILD_DIR) check-qnx-config
	$(QXX) $(QNX_VARIANT_OPTION)$(QNX_VARIANT) $(QNX_CXXFLAGS) \
		-I$(COMMON) -I$(SAFETY) \
		-o $@ $^

$(BUILD_DIR)/sentinel-gateway: $(GATEWAY)/main.cpp $(GATEWAY)/tcp_server.cpp \
		$(GATEWAY)/ipc_client.cpp $(GATEWAY)/protocol_parser.cpp \
		$(SAFETY)/validator.cpp | $(BUILD_DIR) check-qnx-config
	$(QXX) $(QNX_VARIANT_OPTION)$(QNX_VARIANT) $(QNX_CXXFLAGS) \
		-I$(COMMON) -I$(SAFETY) -I$(GATEWAY) -o $@ $^ \
		$(QNX_GATEWAY_LDFLAGS)

$(BUILD_DIR)/sentinel-simulator: $(SIMULATOR)/main.cpp \
		$(SIMULATOR)/robot_model.cpp $(CORE_SOURCES) | $(BUILD_DIR) \
		check-qnx-config
	$(QXX) $(QNX_VARIANT_OPTION)$(QNX_VARIANT) $(QNX_CXXFLAGS) \
		-I$(COMMON) -I$(SAFETY) -I$(SIMULATOR) -o $@ $^

host-test: | $(BUILD_DIR)
	$(HOST_CXX) -std=c++17 -Wall -Wextra -Wpedantic -I$(COMMON) \
		-I$(SAFETY) -I$(GATEWAY) -I$(SIMULATOR) \
		$(PORTABLE_SOURCES) tests/test_safety_core.cpp \
		-o $(BUILD_DIR)/test_safety_core
	$(BUILD_DIR)/test_safety_core

host-test-sanitized: | $(BUILD_DIR)
	$(HOST_CXX) -std=c++17 -g -O1 -fsanitize=address,undefined \
		-Wall -Wextra -Wpedantic -I$(COMMON) \
		-I$(SAFETY) -I$(GATEWAY) -I$(SIMULATOR) \
		$(PORTABLE_SOURCES) tests/test_safety_core.cpp \
		-o $(BUILD_DIR)/test_safety_core_sanitized
	$(BUILD_DIR)/test_safety_core_sanitized

host-simulator: | $(BUILD_DIR)
	$(HOST_CXX) -std=c++17 -Wall -Wextra -Wpedantic -I$(COMMON) \
		-I$(SAFETY) -I$(SIMULATOR) $(SIMULATOR)/main.cpp \
		$(SIMULATOR)/robot_model.cpp $(CORE_SOURCES) \
		-o $(BUILD_DIR)/sentinel-simulator
	$(BUILD_DIR)/sentinel-simulator

$(BUILD_DIR)/benchmark_safety_core: $(CORE_SOURCES) \
		$(GATEWAY)/protocol_parser.cpp tests/benchmark_safety_core.cpp | \
		$(BUILD_DIR)
	$(HOST_CXX) -std=c++17 -O2 -Wall -Wextra -Wpedantic -I$(COMMON) \
		-I$(SAFETY) -I$(GATEWAY) -I$(SIMULATOR) $^ -o $@

host-benchmark: $(BUILD_DIR)/benchmark_safety_core
	$(BUILD_DIR)/benchmark_safety_core

clean:
	rm -rf $(BUILD_DIR)

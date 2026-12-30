cmake_minimum_required(VERSION 3.16)
set(PROJECT_VER "1.0.0")
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(irk_pair)
# ESP-IDF 5.1.2 sleep code needs a UART timing constant even for USB builds.
if(CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG AND NOT DEFINED CONFIG_ESP_CONSOLE_UART_BAUDRATE)
    idf_component_get_property(hw esp_hw_support COMPONENT_LIB)
    target_compile_definitions(${hw} PRIVATE CONFIG_ESP_CONSOLE_UART_BAUDRATE=115200)
endif()

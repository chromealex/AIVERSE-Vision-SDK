cmake_minimum_required(VERSION 3.20)
project(vision_camera_registry_test LANGUAGES CXX)
enable_testing()
find_package(Threads REQUIRED)
set(AIVERSE_ROOT "" CACHE PATH "AIVERSE engine checkout")
set(AIVERSE_BUILD "" CACHE PATH "Engine build containing aiverse_engine and aiverse_lua")
find_library(engine_library NAMES aiverse_engine PATHS "${AIVERSE_BUILD}" NO_DEFAULT_PATH REQUIRED)
find_library(lua_library NAMES aiverse_lua PATHS "${AIVERSE_BUILD}" NO_DEFAULT_PATH REQUIRED)
set(engine_sources
    apps/client/ClientServices.cpp
    engine/data/Json.cpp
    engine/platform/PluginJson.cpp
    engine/platform/Plugins.cpp
    engine/services/Ads.cpp
    engine/services/Analytics.cpp
    engine/services/Consent.cpp
    engine/services/Links.cpp
    engine/services/Privacy.cpp
    engine/services/Push.cpp
    engine/services/Social.cpp
    engine/ui/UiLua.cpp)
list(TRANSFORM engine_sources PREPEND "${AIVERSE_ROOT}/")
add_executable(camera_registry camera_registry.cpp ../../plugins/vision-sdk/src/VisionPlugin.cpp
    ../../plugins/vision-sdk/src/ParcelCall.cpp ../../plugins/vision-sdk/src/ParcelSegmentation.cpp ${engine_sources})
target_compile_features(camera_registry PRIVATE cxx_std_20)
target_compile_definitions(camera_registry PRIVATE AIVERSE_VISION_WORKER_TEST)
target_include_directories(camera_registry PRIVATE "${AIVERSE_ROOT}" "${AIVERSE_ROOT}/third_party/lua")
target_link_libraries(camera_registry PRIVATE "${engine_library}" "${lua_library}" Threads::Threads)
if(APPLE)
    target_link_options(camera_registry PRIVATE -Wl,-dead_strip)
endif()
add_test(NAME camera_registry COMMAND camera_registry)
add_test(NAME exit_with_frame COMMAND camera_registry --exit-with-frame)
set_tests_properties(camera_registry exit_with_frame PROPERTIES TIMEOUT 20)
add_executable(parcel_rasters parcel_rasters.cpp ../../plugins/vision-sdk/src/ParcelSegmentation.cpp)
target_compile_features(parcel_rasters PRIVATE cxx_std_17)
target_link_libraries(parcel_rasters PRIVATE Threads::Threads)
add_executable(parcel_proposal_trace EXCLUDE_FROM_ALL parcel_proposal_trace.cpp)
target_compile_features(parcel_proposal_trace PRIVATE cxx_std_17)
add_executable(texture_change_bins texture_change_bins.cpp)
target_compile_features(texture_change_bins PRIVATE cxx_std_17)
add_test(NAME texture_change_bins COMMAND texture_change_bins)
add_executable(reference_box_masks EXCLUDE_FROM_ALL reference_box_masks.cpp)
target_compile_features(reference_box_masks PRIVATE cxx_std_17)

// Standalone diagnostic translation unit. Inspect the shipped detector's internal
// stages without adding debug methods or bypass switches to the plugin API.
#include "../../plugins/vision-sdk/src/ParcelSegmentation.cpp"
#include <cstdio>

void printBoxes(const std::vector<aiverse::vision::ParcelBox>& boxes) {
    bool comma = false;
    for (const auto& b : boxes) {
        std::printf("%s[%d,%d,%d,%d]", comma ? "," : "", b.x,b.y,b.w,b.h);
        comma = true;
    }
}

int main() {
    using namespace aiverse::vision;
    std::vector<uint8_t> rgb(parcelSide * parcelSide * 3);
    while (const size_t bytes = std::fread(rgb.data(), 1, rgb.size(), stdin)) {
        if (bytes != rgb.size()) return 1;
        const bool passes = passesTextureGate(rgb.data(), 3);
        std::printf("{\"acceptedFrame\":%s,\"proposals\":[", passes ? "true" : "false");
        const auto candidates = denseCandidates(rgb.data(), 3);
        printBoxes(suppressOverlaps(candidates, .4));
        std::printf("],\"beforeSuppression\":[");
        printBoxes(candidates);
        std::puts("]}");
    }
    return std::ferror(stdin) ? 1 : 0;
}

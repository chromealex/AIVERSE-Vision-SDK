#pragma once

#include <cstddef>
#include <cstdint>
#include <vector>

namespace aiverse::vision {
constexpr int parcelSide = 304;
struct ParcelBox {
    int x, y, w, h;
    float score;
};
struct ParcelFrame {
    std::vector<ParcelBox> boxes;
    // Row-major raster: zero for background, otherwise one-based index in boxes.
    std::vector<uint16_t> owners;
};
// A single, complete interleaved RGB or RGBA raster resized to parcelSide square.
// Invalid shape or buffer throws std::invalid_argument.
ParcelFrame segmentParcels(const uint8_t* pixels, size_t byteCount, int channels);
ParcelFrame segmentParcels(const uint8_t* pixels, size_t byteCount, int channels, bool printedCartons);
}

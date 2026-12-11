// Offline diagnostic for nearby printed cartons. Build as a single translation unit.
#include "../../plugins/vision-sdk/src/ParcelSegmentation.cpp"

namespace aiverse::vision {
namespace {
// Other view boxes use original-frame coordinates, including the mirrored view.
bool supportsShape(const std::vector<ParcelBox>& candidates, const ParcelBox& box,
                   const uint8_t* pixels, int channels, bool mirrored,
                   const std::vector<int>& available, const std::vector<uint16_t>& owners) {
    for (auto other : candidates) {
        if (overlap(box, other) < .55) continue;
        if (mirrored) other.x = side - other.x - other.w;
        size_t count = 0, shared = 0;
        visitMask(maskCrop(pixels, channels, other), [&](int position, float) {
            if (mirrored) position = (position / side)*side + side-1-position%side;
            if (owners[position]) return;
            ++count;
            shared += std::binary_search(available.begin(), available.end(), position);
        });
        if (shared >= .75*(available.size() + count - shared)) return true;
    }
    return false;
}
}

ParcelFrame printedPeerFrame(const uint8_t* pixels, size_t byteCount, int channels, bool printed) {
    auto result = segmentParcels(pixels, byteCount, channels, printed);
    if (!printed || result.boxes.empty()) return result;
    const auto firstPrinted = segmentParcels(pixels, byteCount, channels).boxes.size();
    const auto anchors = result.boxes;
    if (anchors.size() == firstPrinted) return result;
    int ink = 0;
    for (int p = 0; p < area && ink < 44; ++p) ink += printedInk(pixels + p*channels);
    if (ink < 44) return result;

    const auto direct = suppressOverlaps(denseCandidates(pixels, channels, sortingModel(), 224, false, -1.2), .4);
    const auto mirror = denseCandidates(pixels, channels, sortingModel(), 224, true, -1.2);
    const auto fine = denseCandidates(pixels, channels, sortingModel(), 256, false, -1.2);
    std::vector<uint8_t> reflected;
    for (const auto& box : direct) {
        const auto peer = [&](const ParcelBox& other) {
            const int w = std::max(other.w, box.w), h = std::max(other.h, box.h);
            return std::min(other.w, box.w) >= .65*w && std::min(other.h, box.h) >= .65*h &&
                std::abs((other.x + .5*other.w) - (box.x + .5*box.w)) <= 3*w &&
                std::abs((other.y + .5*other.h) - (box.y + .5*box.h)) <= 3*h;
        };
        const auto supports = [&](const ParcelBox& other) { return overlap(box, other) >= .55; };
        if (std::none_of(anchors.begin()+firstPrinted, anchors.end(), peer) ||
            !printedColors(pixels, channels, box) ||
            std::any_of(result.boxes.begin(), result.boxes.end(), [&](const auto& other) { return overlap(other, box) > .35; }) ||
            std::none_of(mirror.begin(), mirror.end(), supports) || std::none_of(fine.begin(), fine.end(), supports)) continue;
        size_t total = 0;
        std::vector<int> available;
        visitMask(maskCrop(pixels, channels, box), [&](int position, float) {
            ++total;
            if (!result.owners[position]) available.push_back(position);
        });
        if (available.size() < 40 || available.size() < .85*total) continue;
        if (!supportsShape(fine, box, pixels, channels, false, available, result.owners)) continue;
        if (reflected.empty()) {
            reflected.resize(byteCount);
            for (int y = 0; y < side; ++y) for (int x = 0; x < side; ++x) {
                std::copy_n(pixels + (y*side+x)*channels, channels, reflected.data() + (y*side+side-1-x)*channels);
            }
        }
        if (!supportsShape(mirror, box, reflected.data(), channels, true, available, result.owners)) continue;
        result.boxes.push_back(box);
        for (int position : available) result.owners[position] = static_cast<uint16_t>(result.boxes.size());
    }
    return result;
}
}

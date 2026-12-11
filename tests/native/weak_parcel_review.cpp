// Standalone replay experiment. Built in place of ParcelSegmentation.cpp.
#include "../../plugins/vision-sdk/src/ParcelSegmentation.cpp"

namespace aiverse::vision {
ParcelFrame segmentWeakParcels(const uint8_t* pixels, size_t byteCount, int channels, bool printed) {
    auto result = segmentParcels(pixels,byteCount,channels,printed);
    if (!passesTextureGate(pixels,channels)) return result;
    const auto proposals = suppressOverlaps(denseCandidates(pixels,channels,denseModel(),224,false,-1.5),.4);
    std::vector<ParcelBox> mirrored, fine;
    bool prepared = false;
    for (const auto& box : proposals) {
        if (box.score >= -.25 || std::any_of(result.boxes.begin(),result.boxes.end(),
            [&](const auto& existing){return overlap(existing,box)>.4;})) continue;
        auto crop = maskCrop(pixels,channels,box);
        const int core = std::count_if(crop.logits.begin(),crop.logits.end(),[](float v){return v>2;});
        if (core + 45*box.score < 140) continue;
        if (!prepared) {
            mirrored=denseCandidates(pixels,channels,denseModel(),224,true,-1.5);
            fine=denseCandidates(pixels,channels,denseModel(),256,false,-.25);
            prepared=true;
        }
        if (std::none_of(mirrored.begin(),mirrored.end(),[&](const auto& b){return overlap(b,box)>=.75;})) continue;
        if (std::none_of(fine.begin(),fine.end(),[&](const auto& b){return overlap(b,box)>=.75;})) continue;
        std::vector<int> mask;
        visitMask(crop,[&](int p,float){mask.push_back(p);});
        if (mask.empty() || std::any_of(mask.begin(),mask.end(),[&](int p){return result.owners[p]!=0;})) continue;
        result.boxes.push_back(box);
        for (int p : mask) result.owners[p]=static_cast<uint16_t>(result.boxes.size());
    }
    return result;
}
}

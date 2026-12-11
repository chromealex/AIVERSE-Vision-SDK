#include "ParcelSegmentation.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <stdexcept>
#include <utility>

namespace aiverse::vision {
namespace {
constexpr int side = parcelSide;
constexpr int area = side * side;
struct PackedLayer {
    int step, kernel, outputs;
    const float* scales;
    const float* biases;
    const int8_t* weights;
};
#include "ParcelWeights.inc"
static_assert(sizeof(gate)/sizeof(gate[0]) == 1 + 2 + 2*5*12 + 3*64, "Unexpected texture gate dimensions");

constexpr int outputGroup = 8;

struct Layer {
    int stride, dilation, kernel, outputs, inputs;
    // Eight independent output channels share each input sample.
    std::vector<std::array<float, outputGroup>> weights;
    const float* biases;
};

template<size_t N>
std::vector<Layer> unpack(const PackedLayer (&packed)[N], int inputs, bool dilated) {
    std::vector<Layer> result;
    for (const auto& p : packed) {
        Layer layer{dilated ? 1 : p.step, dilated ? p.step : 1, p.kernel, p.outputs, inputs, {}, p.biases};
        const int width = inputs * p.kernel * p.kernel;
        layer.weights.resize(((p.outputs + outputGroup - 1) / outputGroup) * width);
        for (int n = 0; n < p.outputs; ++n)
            for (int i = 0; i < width; ++i)
                layer.weights[(n / outputGroup) * width + i][n % outputGroup] = p.weights[n * width + i] * p.scales[n];
        result.push_back(std::move(layer));
        inputs = p.outputs;
    }
    return result;
}

const std::vector<Layer>& denseModel() {
    static const auto layers = unpack(denseLayers, 3, false);
    return layers;
}

const std::vector<Layer>& sortingModel() {
    static const auto layers = unpack(sortingLayers, 3, false);
    return layers;
}

const std::vector<Layer>& printedPatchModel() {
    static const auto layers = unpack(printedPatchLayers, 3, false);
    return layers;
}

const std::vector<Layer>& maskModel() {
    static const auto layers = unpack(maskLayers, 5, true);
    return layers;
}

std::vector<float> convolve(std::vector<float> input, int size, const std::vector<Layer>& layers) {
    for (const auto& layer : layers) {
        const int outSize = size / layer.stride, plane = outSize * outSize;
        const int width = layer.inputs * layer.kernel * layer.kernel;
        std::vector<float> output(plane * layer.outputs), patch(width);
        for (int y = 0; y < outSize; ++y) for (int x = 0; x < outSize; ++x) {
            int k = 0;
            const int originY = y * layer.stride - (layer.kernel / 2) * layer.dilation;
            const int originX = x * layer.stride - (layer.kernel / 2) * layer.dilation;
            for (int z = 0; z < layer.inputs; ++z) {
                for (int j = 0; j < layer.kernel; ++j) {
                    const int sy = originY + j * layer.dilation;
                    if (layer.kernel == 3 && sy >= 0 && sy < size &&
                        originX >= 0 && originX + 2 * layer.dilation < size) {
                        const auto* row = input.data() + (z * size + sy) * size + originX;
                        patch[k++] = row[0];
                        patch[k++] = row[layer.dilation];
                        patch[k++] = row[2 * layer.dilation];
                    } else {
                        for (int i = 0; i < layer.kernel; ++i) {
                            const int sx = originX + i * layer.dilation;
                            patch[k++] = sx < 0 || sx >= size || sy < 0 || sy >= size ? 0 : input[(z * size + sy) * size + sx];
                        }
                    }
                }
            }
            for (int n = 0; n < layer.outputs; n += outputGroup) {
                std::array<double, outputGroup> sums{};
                const int channels = std::min(outputGroup, layer.outputs - n);
                for (int c = 0; c < channels; ++c) sums[c] = layer.biases[n + c];
                const auto* weights = layer.weights.data() + (n / outputGroup) * width;
                for (int i = 0; i < width; ++i)
                    for (int c = 0; c < outputGroup; ++c)
                        sums[c] += double(patch[i]) * weights[i][c];
                for (int c = 0; c < channels; ++c)
                    output[(n + c) * plane + y * outSize + x] = layer.kernel == 1 ? sums[c] : std::max(0., sums[c]);
            }
        }
        size = outSize;
        input = std::move(output);
    }
    return input;
}

// Gray and chroma are in [0,255] and exact multiples of 1/4. The absolute
// four-neighbour Laplacian therefore has exactly 4081 possible magnitudes.
std::array<uint8_t, 4*4*255+1> textureChangeBins(double scale) {
    std::array<uint8_t, 4*4*255+1> bins{};
    int first = 0;
    for (int bin = 1; bin <= 7; ++bin) {
        int lo = first, hi = static_cast<int>(bins.size());
        while (lo < hi) {
            const int mid = lo + (hi-lo)/2;
            const double change = (mid * .25) / scale;
            if (std::log2(1 + 24*change) < bin) lo = mid + 1;
            else hi = mid;
        }
        std::fill(bins.begin()+first, bins.begin()+lo, bin-1);
        first = lo;
    }
    std::fill(bins.begin()+first, bins.end(), 7);
    return bins;
}

bool passesTextureGate(const uint8_t* data, int channels) {
    std::vector<double> gray(area), chroma(area);
    double sum = 0, squares = 0;
    for (int i = 0; i < area; ++i) {
        const auto* p = data + channels * i;
        gray[i] = (p[0] + 2 * p[1] + p[2]) / 4.;
        chroma[i] = std::max({p[0],p[1],p[2]}) - std::min({p[0],p[1],p[2]});
        sum += gray[i];
        squares += gray[i] * gray[i];
    }
    const double mean = sum / area, sd = std::sqrt(std::max(0., squares / area - mean * mean));
    if (sd < 4) return false;
    const double scale = std::max(12., sd);
    const auto changeBins = textureChangeBins(scale);
    int index = 0;
    double evidence = gate[index++];
    auto add = [&](double value) { evidence += value * gate[index++]; };
    add(mean);
    add(sd);
    for (const auto* field : {&gray, &chroma}) for (int step : {1,3,7,15,29}) {
        int count = 0;
        double total = 0, sq = 0, corners = 0, edges = 0;
        std::array<int,8> bins{};
        for (int y = step; y < side-step; y += 3) for (int x = step; x < side-step; x += 3) {
            const int i = y * side + x, d = step * side;
            const auto& f = *field;
            const double dx = std::abs(f[i+step]-f[i-step]), dy = std::abs(f[i+d]-f[i-d]);
            const double v = (dx+dy)/scale;
            const double change = std::abs(4*f[i]-f[i-step]-f[i+step]-f[i-d]-f[i+d]);
            ++bins[changeBins[static_cast<int>(4*change)]];
            total += v; sq += v*v; corners += std::min(dx,dy)/scale; edges += std::max(dx,dy)/scale;
            ++count;
        }
        for (double s : {total,sq,corners,edges}) add(s/count);
        for (int bin : bins) add(double(bin)/count);
    }
    // All block origins and extents align to four pixels. Sum each 4x4 cell
    // once, then use an integral image of these cells for the overlapping blocks.
    // Gray levels are multiples of 1/4. Even full-frame squared sums are
    // exactly representable in double, so regrouping does not move histogram bins.
    static_assert(side % 4 == 0);
    struct TileStats {
        double gray, square, chroma;
        int light, ink;
    };
    constexpr int grid = side/4 + 1;
    std::vector<TileStats> prefix(grid*grid);
    const double bright = mean+sd, dark = mean-.6*sd;
    for (int ty = 1; ty < grid; ++ty) {
        TileStats row{};
        for (int tx = 1; tx < grid; ++tx) {
            for (int j = 0; j < 4; ++j) for (int i = 0; i < 4; ++i) {
                const int p = ((ty-1)*4+j)*side + (tx-1)*4+i;
                const double value = gray[p];
                row.gray += value;
                row.square += value*value;
                row.chroma += chroma[p];
                row.light += value > bright;
                row.ink += value < dark;
            }
            const auto& above = prefix[(ty-1)*grid+tx];
            prefix[ty*grid+tx] = {above.gray+row.gray, above.square+row.square,
                                  above.chroma+row.chroma, above.light+row.light, above.ink+row.ink};
        }
    }
    for (int span : {8,16,32}) {
        std::array<int,64> hist{};
        int count = 0;
        for (int y = 0; y <= side-span; y += span/2) for (int x = 0; x <= side-span; x += span/2) {
            const int start = y/4*grid + x/4, extent = span/4;
            const auto& tl = prefix[start];
            const auto& tr = prefix[start+extent];
            const auto& bl = prefix[start+extent*grid];
            const auto& br = prefix[start+extent*grid+extent];
            auto sumBlock = [&](auto field) {
                return (br.*field) - (bl.*field) - (tr.*field) + (tl.*field);
            };
            const double total = sumBlock(&TileStats::gray), sq = sumBlock(&TileStats::square);
            const double colour = sumBlock(&TileStats::chroma);
            const int light = sumBlock(&TileStats::light), ink = sumBlock(&TileStats::ink);
            const int n = span*span;
            const double avg = total/n, sdBlock = std::sqrt(std::max(0., sq/n-avg*avg))/scale;
            const int tone = std::clamp(int(std::floor(2+(avg-mean)/scale)),0,3);
            ++hist[16*tone + 4*std::min(3,int(sdBlock*3)) + 2*(colour/n < scale*.4) + (light > n*.08 && ink > n*.04)];
            ++count;
        }
        for (int bin : hist) add(double(bin)/count);
    }
    return evidence >= 0;
}

double overlap(const ParcelBox& a, const ParcelBox& b) {
    const int intersection = std::max(0,std::min(a.x+a.w,b.x+b.w)-std::max(a.x,b.x)) *
                             std::max(0,std::min(a.y+a.h,b.y+b.h)-std::max(a.y,b.y));
    return double(intersection)/(a.w*a.h + b.w*b.h - intersection);
}

std::vector<ParcelBox> denseCandidates(const uint8_t* data, int channels, const std::vector<Layer>& model = denseModel(),
                                       int size = 224, bool mirror = false, double minimum = -.25) {
    const int grid = size/8, plane = grid*grid;
    std::vector<float> input(3*size*size);
    for (int y = 0; y < size; ++y) for (int x = 0; x < size; ++x) {
        const double sx = (x+.5)*side/size-.5, sy = (y+.5)*side/size-.5;
        const int left = int(sx), top = int(sy), pos = (top*side+left)*channels;
        const double tx = sx-left, ty = sy-top;
        for (int z = 0; z < 3; ++z) {
            const auto* p = data+pos+z;
            const double upper = (1-tx)*p[0]+tx*p[channels];
            const double lower = (1-tx)*p[side*channels]+tx*p[(side+1)*channels];
            input[(z*size+y)*size+(mirror ? size-1-x : x)] = ((1-ty)*upper + ty*lower - 128)/96;
        }
    }
    const auto logits = convolve(std::move(input), size, model);
    std::vector<ParcelBox> candidates;
    const double unit = double(side)/grid;
    for (int i = 0; i < plane; ++i) {
        if (logits[i] < minimum) continue;
        const double cx = (i%grid+.5+logits[plane+i])*unit, cy = (i/grid+.5+logits[2*plane+i])*unit;
        const double dx = 1.5*unit*std::exp(double(logits[3*plane+i])), dy = 2.5*unit*std::exp(double(logits[4*plane+i]));
        auto edge = [](double n) { return int(std::clamp(std::floor(n+.5),0.,double(side))); };
        ParcelBox b{edge(cx-dx),edge(cy-dy),0,0,logits[i]};
        b.w = edge(cx+dx)-b.x; b.h = edge(cy+dy)-b.y;
        if (mirror) b.x = side-b.x-b.w;
        if (b.w >= 5 && b.h >= 5) candidates.push_back(b);
    }
    std::stable_sort(candidates.begin(), candidates.end(), [](const auto& a, const auto& b){ return a.score > b.score; });
    return candidates;
}

std::vector<ParcelBox> suppressOverlaps(const std::vector<ParcelBox>& candidates, double threshold) {
    std::vector<ParcelBox> selected;
    for (const auto& b : candidates)
        if (std::none_of(selected.begin(),selected.end(),[&](const auto& a){return overlap(a,b)>threshold;})) selected.push_back(b);
    return selected;
}

struct MaskCrop {
    double left, top, dx, dy;
    std::vector<float> logits;
};
// A 24x24 mask samples a crop from origin - span/5 to origin + 6*span/5.
// Keep integer pixel boundaries exact when an architecture fuses multiply-add.
constexpr int maskSourcePixel(int origin, int span, int cell) {
    constexpr int grid = 24;
    const int numerator = 10*grid*origin + span*(7*(2*cell+1)-2*grid);
    return std::clamp(numerator/(10*grid), 0, side-1);
}
static_assert(maskSourcePixel(98, 32, 19) == 128);
static_assert(maskSourcePixel(0, 100, 0) == 0);
MaskCrop maskCrop(const uint8_t* data, int channels, const ParcelBox& b) {
    constexpr int size = 24, plane = size*size;
    MaskCrop crop{b.x-.2*b.w,b.y-.2*b.h,1.4*b.w/size,1.4*b.h/size,{}};
    std::vector<float> input(5*plane);
    for (int i = 0; i < plane; ++i) {
        const double u = i%size+.5, v = i/size+.5;
        const int x = maskSourcePixel(b.x,b.w,i%size);
        const int y = maskSourcePixel(b.y,b.h,i/size);
        for (int z = 0; z < 3; ++z) input[z*plane+i] = data[(y*side+x)*channels+z];
        input[3*plane+i] = std::abs(u/12-1);
        input[4*plane+i] = std::abs(v/12-1);
    }
    for (int z = 0; z < 3; ++z) {
        float* channel = input.data()+z*plane;
        double sum = 0, sq = 0;
        for (int i = 0; i < plane; ++i) {sum += channel[i]; sq += channel[i]*channel[i];}
        const double mean = sum/plane, stddev = std::sqrt(std::max(576.,sq/plane-mean*mean));
        for (int i = 0; i < plane; ++i) channel[i] = (channel[i]-mean)/stddev;
    }
    crop.logits = convolve(std::move(input),size,maskModel());
    return crop;
}
bool printedInk(const uint8_t* p) {
    return p[1]-p[0] > 12 && p[2]-p[0] > 20 && p[1] > 140 && p[2] > 165;
}

bool printedColors(const uint8_t* pixels, int channels, const ParcelBox& box) {
    int blue = 0, white = 0;
    for (int y = box.y; y < box.y+box.h; ++y) {
        for (int x = box.x; x < box.x+box.w; ++x) {
            const auto* p = pixels + (y*side+x)*channels;
            blue += printedInk(p);
            white += std::min({p[0],p[1],p[2]}) > 185;
        }
    }
    return blue > .1*box.w*box.h && white > .4*box.w*box.h;
}

bool printedPatchAgrees(const uint8_t* pixels, int channels, const ParcelBox& b, double minimum = 3, double minimumSum = 20) {
    constexpr int size = 32, plane = size*size;
    double sum = 0;
    for (int flip = 0; flip < 4; ++flip) {
        std::vector<float> input(3*plane);
        for (int j = 0; j < size; ++j) {
            const int y = std::clamp(int(std::floor(b.y+((j+.5)/20-.3)*b.h)),0,side-1);
            for (int i = 0; i < size; ++i) {
                const int x = std::clamp(int(std::floor(b.x+((i+.5)/20-.3)*b.w)),0,side-1);
                const int pos = ((flip&2) ? size-1-j : j)*size + ((flip&1) ? size-1-i : i);
                for (int c = 0; c < 3; ++c) input[c*plane+pos] = (pixels[(y*side+x)*channels+c]-128)/96.f;
            }
        }
        const auto scores = convolve(std::move(input),size,printedPatchModel());
        double total = 0;
        for (float v : scores) total += v;
        const double mean = total/scores.size();
        if (mean < minimum) return false;
        sum += mean;
    }
    return sum >= minimumSum;
}

template<class Emit>
void visitMask(const MaskCrop& crop, Emit emit) {
    for (int y = std::max(0,int(std::floor(crop.top))); y < std::min(side,int(std::ceil(crop.top+24*crop.dy))); ++y)
        for (int x = std::max(0,int(std::floor(crop.left))); x < std::min(side,int(std::ceil(crop.left+24*crop.dx))); ++x) {
            const double u = (x+.5-crop.left)/crop.dx-.5, v = (y+.5-crop.top)/crop.dy-.5;
            if (u<0 || v<0 || u>=23 || v>=23) continue;
            const int i = int(u), j = int(v), base = j*24+i;
            const double a = u-i, t = v-j;
            const auto& logits = crop.logits;
            const float score = (1-t)*((1-a)*logits[base]+a*logits[base+1]) + t*((1-a)*logits[base+24]+a*logits[base+25]);
            const int pos = y*side+x;
            if (score > 0) emit(pos, score);
        }
}

ParcelFrame segmentPass(const uint8_t* pixels, int channels, bool printed,
                        const std::vector<ParcelBox>* prepared = nullptr) {
    ParcelFrame result{{},std::vector<uint16_t>(area)};
    if (!printed && !passesTextureGate(pixels,channels)) return result;
    std::vector<float> strength(area);
    std::vector<ParcelBox> local;
    if (!prepared) local = suppressOverlaps(denseCandidates(pixels,channels,printed ? sortingModel() : denseModel()), .4);
    for (const auto& b : prepared ? *prepared : local) {
        if (b.score < -.25) break;
        if (printed && !printedColors(pixels, channels, b)) continue;
        const auto crop = maskCrop(pixels,channels,b);
        const auto core = std::count_if(crop.logits.begin(),crop.logits.end(),[](float v){return v>2;});
        if (printed ? core < 90 : core + 45*b.score < 140) continue;
        result.boxes.push_back(b);
        const auto id = static_cast<uint16_t>(result.boxes.size());
        visitMask(crop, [&](int pos, float score) {
            if (score > strength[pos]) { strength[pos] = score; result.owners[pos] = id; }
        });
    }
    return result;
}
void appendPrinted(ParcelFrame& base, const uint8_t* pixels, int channels, const std::vector<ParcelBox>& direct) {
    const auto extra = segmentPass(pixels,channels,true,&direct);
    if (extra.boxes.empty()) return;
    struct Extent { int left=side, top=side, right=0, bottom=0; bool overlaps=false; };
    std::vector<Extent> extents(extra.boxes.size()+1);
    for (int p = 0; p < area; ++p) {
        const auto owner = extra.owners[p];
        if (!owner) continue;
        auto& e = extents[owner];
        e.overlaps |= base.owners[p] != 0;
        e.left = std::min(e.left,p%side); e.right = std::max(e.right,p%side+1);
        e.top = std::min(e.top,p/side); e.bottom = std::max(e.bottom,p/side+1);
    }
    std::vector<uint16_t> ids(extents.size());
    for (size_t i = 1; i < extents.size(); ++i) {
        const auto& e = extents[i];
        if (e.overlaps || e.right <= e.left) continue;
        ParcelBox box{e.left,e.top,e.right-e.left,e.bottom-e.top,extra.boxes[i-1].score};
        if (!printedPatchAgrees(pixels,channels,box)) continue;
        base.boxes.push_back(box);
        ids[i] = static_cast<uint16_t>(base.boxes.size());
    }
    for (int p = 0; p < area; ++p)
        if (auto id = ids[extra.owners[p]]) base.owners[p] = id;
}

// Compare repeated printed cartons using two detector sizes and four patch orientations.
void appendPrintGroups(ParcelFrame& base, const uint8_t* pixels, int channels, const std::vector<ParcelBox>& direct) {
    struct GroupMember { ParcelBox box; MaskCrop crop; };
    std::vector<ParcelBox> colored, fine;
    bool fineReady = false;
    for (const auto& b : direct) {
        if (std::min(b.w,b.h)<14 || std::max(b.w,b.h)>64 ||
            std::min({b.x,b.y,side-b.x-b.w,side-b.y-b.h})<3) continue;
        int blue=0, bright=0, joint=0;
        for (int y=b.y; y<b.y+b.h; ++y) for (int x=b.x; x<b.x+b.w; ++x) {
            const auto* p = pixels+(y*side+x)*channels;
            const bool marked=printedInk(p), light=std::min({p[0],p[1],p[2]})>185;
            blue+=marked; bright+=light; joint+=marked && light;
        }
        const int surface=b.w*b.h;
        if (blue<.22*surface || bright<.36*surface || joint<.08*surface) continue;
        colored.push_back(b);
    }
    if (colored.size() < 2) return;
    const auto mirrored = denseCandidates(pixels,channels,sortingModel(),224,true,-1.2);
    std::vector<GroupMember> group;
    for (const auto& b : colored) {
        if (std::none_of(mirrored.begin(),mirrored.end(),[&](const auto& m){return overlap(b,m)>=.55;})) continue;
        auto crop=maskCrop(pixels,channels,b);
        if (std::count_if(crop.logits.begin(),crop.logits.end(),[](float v){return v>2;})>=40)
            group.push_back({b,std::move(crop)});
    }
    for (const auto& member : group) {
        const auto& b = member.box;
        if (std::any_of(base.boxes.begin(),base.boxes.end(),[&](const auto& a){return overlap(a,b)>=.25;})) continue;
        if (std::none_of(group.begin(),group.end(),[&](const auto& peer){
            const auto& a = peer.box;
            return overlap(a,b)<.2 && std::min(a.w*a.h,b.w*b.h)>.4*std::max(a.w*a.h,b.w*b.h);
        }) || !printedPatchAgrees(pixels,channels,b,0,0)) continue;
        if (!fineReady) {
            fine=suppressOverlaps(denseCandidates(pixels,channels,sortingModel(),256,false,-1.2),.4);
            fineReady=true;
        }
        std::vector<ParcelBox> nearby;
        for (const auto& f : fine) if (overlap(b,f)>=.25) nearby.push_back(f);
        if (std::none_of(nearby.begin(),nearby.end(),[&](const auto& f){return overlap(b,f)>=.6;})) continue;
        bool ambiguous=false;
        for (const auto& f : nearby) for (const auto& g : nearby) if (overlap(f,g)<.2) ambiguous=true;
        if (ambiguous) continue;
        std::vector<int> mask;
        visitMask(member.crop,[&](int pos,float){mask.push_back(pos);});
        if (mask.empty() || std::any_of(mask.begin(),mask.end(),[&](int p){return base.owners[p]!=0;})) continue;
        bool stable=true;
        for (double scale : {.8,1.25}) {
            ParcelBox scaled=b;
            scaled.w=std::lround(b.w*scale); scaled.h=std::lround(b.h*scale);
            scaled.x=std::lround(b.x+(b.w-scaled.w)*.5); scaled.y=std::lround(b.y+(b.h-scaled.h)*.5);
            int shared=0, total=0;
            auto original = mask.begin();
            visitMask(maskCrop(pixels,channels,scaled),[&](int pos,float){
                ++total;
                while (original != mask.end() && *original < pos) ++original;
                shared += original != mask.end() && *original == pos;
            });
            if (shared<.6*(total+mask.size()-shared)) { stable=false; break; }
        }
        if (!stable) continue;
        base.boxes.push_back(b);
        for (int p : mask) base.owners[p]=static_cast<uint16_t>(base.boxes.size());
    }
}
} // namespace

// Construct caches before the process-owned worker so teardown joins it first.
void prepareParcelWorkerModels() {
    (void)denseModel();
    (void)maskModel();
    (void)sortingModel();
    (void)printedPatchModel();
}

ParcelFrame segmentParcels(const uint8_t* pixels, size_t byteCount, int channels) {
    return segmentParcels(pixels, byteCount, channels, false);
}

ParcelFrame segmentParcels(const uint8_t* pixels, size_t byteCount, int channels, bool printedCartons) {
    if (!pixels || (channels != 3 && channels != 4) || byteCount != size_t(channels)*area)
        throw std::invalid_argument("Expected one 304 by 304 interleaved RGB or RGBA raster");
    auto result = segmentPass(pixels,channels,false);
    if (printedCartons) {
        // The small-box pass needs three ink pixels; a repeated 14x14 print needs at least 44.
        int ink = 0;
        for (int p = 0; p < area && ink < 44; ++p) ink += printedInk(pixels+p*channels);
        if (ink >= 3) {
            const auto direct = suppressOverlaps(denseCandidates(pixels,channels,sortingModel(),224,false,-1.2),.4);
            appendPrinted(result,pixels,channels,direct);
            if (ink >= 44) appendPrintGroups(result,pixels,channels,direct);
        }
    }
    return result;
}
}

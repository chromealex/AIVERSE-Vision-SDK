# Passenger vehicle attributes · offline preview

These Python tools consume cropped vehicle photos or previously detected boxes. The Studio 0.7.1 ZIP is independent and does not run these models. No persistent IDs are assigned. Model scores are not proof of vehicle identity.

## Models

| Stage | Network | Scope |
| --- | --- | --- |
| Vehicle type | Torchvision SSDLite320 MobileNetV3 Large, COCO | Require a passenger car and reject ambiguous truck, bus or motorcycle predictions |
| Make, model, body and year | [ZEDEDA ResNet-50](https://huggingface.co/zededa/resnet50-cars) | 196 Stanford Cars categories. The training split aligns the output order, with no test labels used for alignment. |
| Paint | MobileNetV3 Small, fine-tuned locally | Black, blue, brown, green, grey, orange, pink, purple, red, white and yellow |

The runtime processes original boxes in order. A dimension below 48 pixels, an out-of-frame box or a failed type check returns Unknown for both attributes. After that, the model and color decisions are independent. Class scores below 0.77 and 0.60 respectively return Unknown. Neither cutoff guarantees rejection of unseen makes. No ground truth for make or color was available on the road videos.

## Running

Use Python 3.10 with the pinned Torch and torchvision versions in requirements.txt. Other versions of torchvision may change the SSD internals. The standalone local bundle includes the classifier heads and the car model. Set TORCH_HOME to the bundle's torch directory for offline use. The public source branch does not distribute test images or locally trained checkpoints.

    python3 -m pip install -r requirements.txt
    export TORCH_HOME="$PWD/torch"
    python3 fast.py photo.jpg --weights .
    python3 fast.py frame.png --weights . --boxes boxes.json
    python3 -m unittest -v test_vehicle

Use a tightly framed passenger car for the first command. For the second, boxes.json is an array of pixel coordinates such as [[12,40,340,270]]. The JSON output contains index, model and color. The confidence field is score. A null score means that classification was skipped.

## Evaluation and training

- The baseline fits two linear classifiers to frozen EfficientNet-B0 features. Exact duplicates after RGB resizing are removed, with training images taking precedence. The color holdout is stratified by photo. The source does not identify individual vehicles, so different views of the same vehicle may overlap.
- Download the three Parquet files in order for each [Stanford Cars train](https://huggingface.co/datasets/Multimodal-Fatima/StanfordCars_train) and [test](https://huggingface.co/datasets/Multimodal-Fatima/StanfordCars_test) mirror. Name them train0.parquet to train2.parquet and test0.parquet to test2.parquet. The dataset API response for the training mirror supplies train.meta. Extract the [color dataset](https://huggingface.co/datasets/WandererGuy/vehicle-color-classification-dataset) images under inputs/dataset by class. Confirm data usage terms before distribution.
- Run vehicle_features.py on the six Parquet paths and inputs/dataset, then train_attributes.py model color. Run mobile.py for color fine-tuning. Place the [reference ONNX](https://huggingface.co/zededa/resnet50-cars/resolve/f9c0525ba686311fc344038eece4c65b2069cf21/resnet50_cars_enhanced.onnx) at car.onnx. Run car_net.py to check numerical agreement and evaluate_car.py to map labels and evaluate. The hash is checked before conversion.
- Run bench_video.py VIDEO BOXES --start 0 --frames 120 with FFmpeg on PATH. Supply detector JSON with width, height, fps and frames, each frame an array of xyxy boxes. The benchmark predecodes frames and warms up on eight frames. It measures the attribute stage only, including the car filter. The measured FPS excludes initial detection, video decoding, drawing and file I/O. IDs are per-frame indices.
- The evaluation uses a public benchmark, not an independent road accuracy guarantee. On small or distant vehicles the model often abstains. Keep these experimental attributes out of automatic decisions.

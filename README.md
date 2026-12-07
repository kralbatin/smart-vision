# SMART VISION

### GPU-Accelerated Real-Time Object Recognition System

SMART VISION is an educational computer vision project developed by an Electrical and Electronics Engineering student in Türkiye.

The project aims to combine artificial intelligence, real-time image processing, GPU acceleration, and accessible engineering education.

## Features

- Real-time object recognition
- 76 everyday object categories
- NVIDIA CUDA acceleration
- CPU and GPU execution modes
- Three configurable performance profiles
- Live camera monitoring
- Automatic camera reconnection
- CPU, GPU, RAM and VRAM monitoring
- Real-time performance statistics
- CSV session logging
- Historical session analysis
- Turkish desktop interface
- Automated software testing

## Technologies

- Python 3.10
- PyTorch
- Ultralytics YOLO
- OpenCV
- NVIDIA CUDA
- Tkinter
- NumPy
- Pillow

## Development Status

The application is currently an academic prototype under active development.

The local development test suite recorded 40 passing tests and one documented expected failure in a preserved legacy version.

## Performance Benchmark

Synthetic image benchmarks were performed using an NVIDIA GeForce RTX 3050 Laptop GPU with 4 GB VRAM.

| Profile | CPU | GPU |
|---|---:|---:|
| Low | 18.65 ms | 10.74 ms |
| Balanced | 27.86 ms | 11.44 ms |
| High | 40.19 ms | 10.48 ms |

These measurements represent model inference on synthetic images, not end-to-end application latency or recognition accuracy.

## Project Goals

- Make practical computer vision education more accessible.
- Develop affordable AI-powered engineering applications.
- Provide reproducible performance measurements.
- Create maintainable and testable software.
- Help engineering students develop practical artificial intelligence skills.

## Roadmap

- [x] Real-time object recognition
- [x] GPU acceleration
- [x] Modular software architecture
- [x] Automated testing
- [x] Performance monitoring
- [x] Desktop application
- [ ] Real-world recognition accuracy evaluation
- [ ] External camera validation
- [ ] Complete installation documentation
- [ ] Public source code release

## Installation

### System Requirements

- Python 3.10
- Windows 10 or Windows 11
- USB or built-in camera
- NVIDIA CUDA-compatible GPU (optional)

### Download and Install

git clone https://github.com/kralbatin/smart-vision.git

cd smart-vision

pip install -r requirements.txt

### Model Requirements

The application requires official Ultralytics YOLO11n model weights. Model placement instructions are currently under validation.

### Run the Application

python run_daily.py

Windows users can also double-click SMART VISION.cmd.

For GPU acceleration, install CUDA-compatible PyTorch from https://pytorch.org/.

Installation on clean environments has not yet been verified.


## License

GNU Affero General Public License v3.0

## Developer

Batın Aclan

Electrical and Electronics Engineering Student — Türkiye

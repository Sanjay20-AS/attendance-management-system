# Facenet Model

This directory contains the Facenet model files for face recognition. The model used is the 20180402-114759 version, which produces 128-dimensional embeddings.

## Model Details
- Model Version: 20180402-114759
- Input Size: 160x160 pixels
- Output Size: 128-dimensional embedding
- Distance Metric: Cosine similarity

## Files
- `facenet_weights.h5`: The model weights file
- `facenet_weights_metadata.json`: Model metadata

## Usage
The model is used through the `deepface` library in the face recognition system. It works in conjunction with YOLOv8 for face detection.

Example usage in Python:
```python
from deepface import DeepFace

# Get face embedding
embedding = DeepFace.represent(
    img_path="path/to/image.jpg",
    model_name="Facenet",
    detector_backend="yolov8"
)
```

## Model Source
The model is based on the original Facenet implementation by David Sandberg:
https://github.com/davidsandberg/facenet 
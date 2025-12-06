from deepface import DeepFace
import cv2

img_path = "temp_images/sample-1.jpg"  # Use a real face image path here

img = cv2.imread(img_path)
print("Image shape:", img.shape)

try:
    embedding = DeepFace.represent(
        img_path=img_path,
        model_name="ArcFace",
        detector_backend="opencv",  # Try 'opencv' for test
        enforce_detection=False,
        align=True,
        normalization='base'
    )[0]['embedding']
    print("Embedding (first 10):", embedding[:10])
    print("Norm:", sum([x**2 for x in embedding])**0.5)
except Exception as e:
    print("DeepFace error:", e)

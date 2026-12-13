from functools import lru_cache
from io import BytesIO
import base64

from PIL import Image
from ultralytics import YOLO


@lru_cache(maxsize=1)
def load_model():
    return YOLO("yolov8n.pt")


def detect_objects(image_bytes, confidence=0.25):

    model = load_model()

    image = Image.open(
        BytesIO(image_bytes)
    ).convert("RGB")

    result = model.predict(
        source=image,
        conf=confidence,
        device="cpu",
        verbose=False
    )[0]

    detections = []

    for box in result.boxes:

        class_id = int(box.cls.item())

        detections.append({
            "object": result.names[class_id],
            "confidence": round(
                float(box.conf.item()) * 100, 2
            ),
            "bounding_box": box.xyxy[0].tolist()
        })

    annotated = result.plot(pil=True)

    if not isinstance(annotated, Image.Image):
        annotated = Image.fromarray(annotated)

    buffer = BytesIO()
    annotated.save(buffer, format="PNG")

    encoded = base64.b64encode(
        buffer.getvalue()
    ).decode("utf-8")

    return {
        "model": "YOLOv8 Nano",
        "object_count": len(detections),
        "detections": detections,
        "annotated_image": encoded
    }
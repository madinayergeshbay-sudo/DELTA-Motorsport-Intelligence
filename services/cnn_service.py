from functools import lru_cache
from io import BytesIO

import torch
from PIL import Image
from torchvision.models import (
    resnet18,
    ResNet18_Weights
)


@lru_cache(maxsize=1)
def load_model():
    weights = ResNet18_Weights.DEFAULT

    model = resnet18(weights=weights)
    model.eval()

    return model, weights


def classify_image(image_bytes):

    model, weights = load_model()

    image = Image.open(
        BytesIO(image_bytes)
    ).convert("RGB")

    preprocess = weights.transforms()

    batch = preprocess(image).unsqueeze(0)

    with torch.inference_mode():
        output = model(batch)
        probabilities = output.softmax(dim=1)[0]

    categories = weights.meta["categories"]

    dog_probability = float(
        probabilities[151:269].sum()
    )

    cat_probability = float(
        probabilities[281:286].sum()
    )

    values, indices = torch.topk(
        probabilities, k=5
    )

    predictions = []

    for value, index in zip(values, indices):
        predictions.append({
            "class": categories[int(index)],
            "confidence": round(float(value) * 100, 2)
        })

    if max(dog_probability, cat_probability) < 0.5:
        animal = "Uncertain / Other"
    elif dog_probability > cat_probability:
        animal = "Dog"
    else:
        animal = "Cat"

    return {
        "model": "ResNet-18",
        "animal": animal,
        "dog_probability": round(
            dog_probability * 100, 2
        ),
        "cat_probability": round(
            cat_probability * 100, 2
        ),
        "top_predictions": predictions
    }
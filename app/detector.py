import torch

from PIL import Image
from transformers import (
    AutoProcessor,
    AutoModelForZeroShotObjectDetection
)

from app.config import (
    MODEL_ID,
    DEVICE,
    BOX_THRESHOLD,
    TEXT_THRESHOLD
)


# Model components are loaded only once
processor = None
model = None


def load_model():
    """Load Grounding DINO when it is first needed."""

    global processor, model

    if processor is None or model is None:

        print("Loading Grounding DINO Tiny...")

        torch.set_num_threads(4)

        processor = AutoProcessor.from_pretrained(MODEL_ID)

        model = AutoModelForZeroShotObjectDetection.from_pretrained(
            MODEL_ID
        )

        model.to(DEVICE)
        model.eval()

        print("Grounding DINO loaded successfully!")

    return processor, model


def calculate_iou(box_a, box_b):
    """Calculate Intersection over Union between two boxes."""

    x1 = max(box_a[0], box_b[0])
    y1 = max(box_a[1], box_b[1])

    x2 = min(box_a[2], box_b[2])
    y2 = min(box_a[3], box_b[3])

    intersection_width = max(0, x2 - x1)
    intersection_height = max(0, y2 - y1)

    intersection = intersection_width * intersection_height

    area_a = (
        max(0, box_a[2] - box_a[0]) *
        max(0, box_a[3] - box_a[1])
    )

    area_b = (
        max(0, box_b[2] - box_b[0]) *
        max(0, box_b[3] - box_b[1])
    )

    union = area_a + area_b - intersection

    if union <= 0:
        return 0.0

    return intersection / union


def apply_nms(detections, iou_threshold=0.4):
    """
    Apply class-aware Non-Maximum Suppression.

    Higher-confidence detections are retained.
    Overlapping detections with the same label are suppressed.
    """

    if not 0 <= iou_threshold <= 1:
        raise ValueError(
            "NMS IoU threshold must be between 0 and 1."
        )

    if not detections:
        return []

    # Process each label independently
    labels = set(item["label"] for item in detections)

    retained = []

    for label in labels:

        label_detections = [
            item for item in detections
            if item["label"] == label
        ]

        label_detections.sort(
            key=lambda item: item["confidence"],
            reverse=True
        )

        kept = []

        while label_detections:

            best = label_detections.pop(0)

            kept.append(best)

            remaining = []

            for candidate in label_detections:

                overlap = calculate_iou(
                    best["box"],
                    candidate["box"]
                )

                if overlap <= iou_threshold:
                    remaining.append(candidate)

            label_detections = remaining

        retained.extend(kept)

    # Preserve confidence ordering
    retained.sort(
        key=lambda item: item["confidence"],
        reverse=True
    )

    return retained


def detect_objects(
    image: Image.Image,
    prompt: str,
    box_threshold: float = BOX_THRESHOLD,
    text_threshold: float = TEXT_THRESHOLD,
    apply_nms_filter: bool = False,
    nms_iou_threshold: float = 0.4
):
    """Detect objects matching a user-provided text description."""

    if not prompt or not prompt.strip():
        raise ValueError("Please enter an object description.")

    if not 0 <= box_threshold <= 1:
        raise ValueError("Box threshold must be between 0 and 1.")

    if not 0 <= text_threshold <= 1:
        raise ValueError("Text threshold must be between 0 and 1.")

    if not 0 <= nms_iou_threshold <= 1:
        raise ValueError("NMS threshold must be between 0 and 1.")

    processor, model = load_model()

    image = image.convert("RGB")

    prompt = prompt.strip()

    if not prompt.endswith("."):
        prompt += "."

    inputs = processor(
        images=image,
        text=prompt,
        return_tensors="pt"
    )

    with torch.inference_mode():

        outputs = model(**inputs)

    results = processor.post_process_grounded_object_detection(
        outputs,
        inputs.input_ids,
        threshold=box_threshold,
        text_threshold=text_threshold,
        target_sizes=[image.size[::-1]]
    )[0]

    detections = []

    for box, score, label in zip(
        results["boxes"],
        results["scores"],
        results["labels"]
    ):

        x1, y1, x2, y2 = box.tolist()

        detections.append({
            "label": str(label),
            "confidence": round(float(score), 4),
            "box": [
                round(x1, 2),
                round(y1, 2),
                round(x2, 2),
                round(y2, 2)
            ]
        })

    original_count = len(detections)

    # NMS is optional and disabled by default
    if apply_nms_filter:

        detections = apply_nms(
            detections,
            iou_threshold=nms_iou_threshold
        )

    return {
        "prompt": prompt,
        "image_width": image.width,
        "image_height": image.height,
        "count": len(detections),
        "detections": detections,
        "original_count": original_count,
        "nms_applied": apply_nms_filter,
        "nms_iou_threshold": (
            nms_iou_threshold if apply_nms_filter else None
        )
    }
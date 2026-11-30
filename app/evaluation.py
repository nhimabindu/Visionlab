def calculate_iou(box_a, box_b):
    """
    Calculate Intersection over Union (IoU).

    Box format: [x_min, y_min, x_max, y_max]
    """

    x_left = max(box_a[0], box_b[0])
    y_top = max(box_a[1], box_b[1])

    x_right = min(box_a[2], box_b[2])
    y_bottom = min(box_a[3], box_b[3])

    intersection_width = max(0, x_right - x_left)
    intersection_height = max(0, y_bottom - y_top)

    intersection_area = intersection_width * intersection_height

    area_a = (
        (box_a[2] - box_a[0])
        * (box_a[3] - box_a[1])
    )

    area_b = (
        (box_b[2] - box_b[0])
        * (box_b[3] - box_b[1])
    )

    union_area = area_a + area_b - intersection_area

    if union_area <= 0:
        return 0.0

    return intersection_area / union_area


def evaluate_detections(
    predictions,
    ground_truth,
    iou_threshold=0.5
):
    """
    Evaluate predicted boxes against ground-truth boxes.

    Each box must contain:
    {
        "label": "person",
        "box": [x_min, y_min, x_max, y_max]
    }
    """

    matched_ground_truth = set()

    true_positives = 0
    false_positives = 0

    for prediction in predictions:

        best_iou = 0
        best_match = None

        for index, actual in enumerate(ground_truth):

            if index in matched_ground_truth:
                continue

            if prediction["label"] != actual["label"]:
                continue

            iou = calculate_iou(
                prediction["box"],
                actual["box"]
            )

            if iou > best_iou:
                best_iou = iou
                best_match = index

        if best_match is not None and best_iou >= iou_threshold:

            true_positives += 1
            matched_ground_truth.add(best_match)

        else:
            false_positives += 1

    false_negatives = len(ground_truth) - true_positives

    precision = (
        true_positives / (true_positives + false_positives)
        if true_positives + false_positives > 0
        else 0.0
    )

    recall = (
        true_positives / (true_positives + false_negatives)
        if true_positives + false_negatives > 0
        else 0.0
    )

    return {
        "true_positives": true_positives,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "iou_threshold": iou_threshold
    }
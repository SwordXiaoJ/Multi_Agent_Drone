#!/usr/bin/env python3
"""Test YOLO on specific frames to debug detection."""

import cv2
from ultralytics import YOLO
import numpy as np

# Load model
model = YOLO("/home/jian/multi_drone/Multi_Agent_Drone/yolov8l-visdrone.pt")

# VisDrone class mapping
visdrone_classes = {
    0: 'pedestrian', 1: 'people', 2: 'bicycle', 3: 'car',
    4: 'van', 5: 'truck', 6: 'tricycle', 7: 'awning-tricycle',
    8: 'bus', 9: 'motor'
}

# Test specific frames
test_frames = [
    "/home/jian/multi_drone/Multi_Agent_Drone/captured_frames/20260304_143958_alpha/frame_0027.jpg",
    "/home/jian/multi_drone/Multi_Agent_Drone/captured_frames/20260304_143958_alpha/frame_0028.jpg",
    "/home/jian/multi_drone/Multi_Agent_Drone/captured_frames/20260304_143958_alpha/frame_0029.jpg",
    "/home/jian/multi_drone/Multi_Agent_Drone/captured_frames/20260304_143958_alpha/frame_0030.jpg",
]

for frame_path in test_frames:
    print(f"\nTesting: {frame_path.split('/')[-1]}")
    img = cv2.imread(frame_path)

    # Test with different confidence thresholds
    for conf_threshold in [0.1, 0.15, 0.2, 0.25, 0.3]:
        results = model(img, conf=conf_threshold, verbose=False)

        detections = []
        for r in results:
            if r.boxes is not None and len(r.boxes) > 0:
                for box in r.boxes:
                    conf = box.conf[0].cpu().numpy()
                    cls = int(box.cls[0].cpu().numpy())
                    if cls in visdrone_classes:
                        x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                        detections.append({
                            'class': visdrone_classes[cls],
                            'conf': float(conf),
                            'bbox': [int(x1), int(y1), int(x2), int(y2)]
                        })

        if detections:
            print(f"  conf={conf_threshold}: {len(detections)} detections")
            for det in detections:
                print(f"    - {det['class']}: {det['conf']:.3f} @ {det['bbox']}")
        else:
            print(f"  conf={conf_threshold}: No detections")

    # Also save annotated version for frame_0028
    if "frame_0028" in frame_path:
        print("\nCreating detailed annotation for frame_0028...")
        results = model(img, conf=0.1, verbose=False)
        annotated = img.copy()

        for r in results:
            if r.boxes is not None and len(r.boxes) > 0:
                for box in r.boxes:
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                    conf = box.conf[0].cpu().numpy()
                    cls = int(box.cls[0].cpu().numpy())

                    if cls in visdrone_classes:
                        # Draw box
                        cv2.rectangle(annotated, (int(x1), int(y1)), (int(x2), int(y2)), (0, 255, 0), 2)
                        # Draw label
                        label = f"{visdrone_classes[cls]}: {conf:.3f}"
                        cv2.putText(annotated, label, (int(x1), int(y1)-5),
                                  cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)

        cv2.imwrite("/tmp/frame_0028_annotated.jpg", annotated)
        print("Saved to /tmp/frame_0028_annotated.jpg")
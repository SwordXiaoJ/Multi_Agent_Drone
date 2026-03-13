#!/usr/bin/env python3
"""Test YOLO detection on captured frames with annotation for person and car."""

import os
import cv2
from ultralytics import YOLO
from pathlib import Path
import numpy as np

def run_yolo_detection_with_annotation():
    # Input and output paths
    input_dir = "/home/jian/multi_drone/Multi_Agent_Drone/captured_frames/20260304_143958_alpha"
    output_dir = "/home/jian/multi_drone/Multi_Agent_Drone/captured_frames/20260304_143958_alpha_yolo_annotated"

    # Create output directory
    os.makedirs(output_dir, exist_ok=True)

    # Load YOLO model
    model_path = "/home/jian/multi_drone/Multi_Agent_Drone/yolov8l-visdrone.pt"
    model = YOLO(model_path)

    # VisDrone class mapping
    visdrone_classes = {
        0: 'pedestrian',
        1: 'people',
        2: 'bicycle',
        3: 'car',
        4: 'van',
        5: 'truck',
        6: 'tricycle',
        7: 'awning-tricycle',
        8: 'bus',
        9: 'motor'
    }

    # Colors for different classes (BGR format)
    colors = {
        'pedestrian': (0, 255, 0),  # Green
        'people': (0, 255, 0),       # Green
        'car': (255, 0, 0),          # Blue
        'van': (255, 0, 0),          # Blue
        'truck': (255, 0, 0),        # Blue
        'bus': (255, 0, 0),          # Blue
        'motor': (128, 128, 0),      # Dark cyan
        'bicycle': (0, 255, 255),    # Yellow
        'tricycle': (0, 255, 255),   # Yellow
        'awning-tricycle': (0, 255, 255)  # Yellow
    }

    # Process all frames
    frame_files = sorted([f for f in os.listdir(input_dir) if f.endswith('.jpg')])

    all_detections = []
    annotated_count = 0

    print(f"Processing {len(frame_files)} frames...")

    for frame_file in frame_files:
        frame_path = os.path.join(input_dir, frame_file)
        img = cv2.imread(frame_path)

        if img is None:
            continue

        # Run detection
        results = model(img, conf=0.15, verbose=False)

        # Process detections
        frame_detections = []
        annotated_img = img.copy()

        for r in results:
            if r.boxes is not None and len(r.boxes) > 0:
                for box in r.boxes:
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                    conf = box.conf[0].cpu().numpy()
                    cls = int(box.cls[0].cpu().numpy())

                    if cls in visdrone_classes:
                        class_name = visdrone_classes[cls]

                        # Focus on person and car detections
                        if class_name in ['pedestrian', 'people', 'car', 'van', 'truck', 'bus']:
                            detection = {
                                'frame': frame_file,
                                'class': class_name,
                                'confidence': float(conf),
                                'bbox': [int(x1), int(y1), int(x2), int(y2)]
                            }
                            frame_detections.append(detection)

                            # Draw bounding box
                            color = colors.get(class_name, (255, 255, 255))
                            cv2.rectangle(annotated_img, (int(x1), int(y1)), (int(x2), int(y2)), color, 2)

                            # Draw label
                            label = f"{class_name}: {conf:.2f}"
                            label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)[0]

                            # Background for text
                            cv2.rectangle(annotated_img,
                                        (int(x1), int(y1) - label_size[1] - 10),
                                        (int(x1) + label_size[0], int(y1)),
                                        color, -1)

                            # Text
                            cv2.putText(annotated_img, label,
                                      (int(x1), int(y1) - 5),
                                      cv2.FONT_HERSHEY_SIMPLEX,
                                      0.5, (255, 255, 255), 2)

        # Save annotated image if there are detections
        if frame_detections:
            output_path = os.path.join(output_dir, frame_file)
            cv2.imwrite(output_path, annotated_img)
            annotated_count += 1
            all_detections.extend(frame_detections)

            # Print detections for this frame
            print(f"\n{frame_file}:")
            for det in frame_detections:
                print(f"  - {det['class']}: conf={det['confidence']:.3f}, bbox={det['bbox']}")

    # Summary
    print(f"\n{'='*60}")
    print(f"SUMMARY:")
    print(f"Total frames processed: {len(frame_files)}")
    print(f"Frames with detections: {annotated_count}")
    print(f"Total detections: {len(all_detections)}")

    # Count by class
    class_counts = {}
    for det in all_detections:
        class_name = det['class']
        class_counts[class_name] = class_counts.get(class_name, 0) + 1

    print(f"\nDetections by class:")
    for class_name, count in sorted(class_counts.items()):
        print(f"  - {class_name}: {count}")

    # Find frames with most detections
    frame_detection_counts = {}
    for det in all_detections:
        frame = det['frame']
        frame_detection_counts[frame] = frame_detection_counts.get(frame, 0) + 1

    if frame_detection_counts:
        top_frames = sorted(frame_detection_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        print(f"\nTop frames with most detections:")
        for frame, count in top_frames:
            print(f"  - {frame}: {count} detections")

    print(f"\nAnnotated images saved to: {output_dir}")

    return all_detections

if __name__ == "__main__":
    detections = run_yolo_detection_with_annotation()
#!/usr/bin/env python3
"""Test YOLO detection on all frames from 20260304_152454_alpha."""

import os
import cv2
from ultralytics import YOLO
from pathlib import Path

def test_all_frames():
    # Load YOLO model
    model_path = "/home/jian/multi_drone/Multi_Agent_Drone/yolov8l-visdrone.pt"
    model = YOLO(model_path)
    print(f"Loaded model: {model_path}")

    # Input directory
    input_dir = "/home/jian/multi_drone/Multi_Agent_Drone/captured_frames/20260304_152454_alpha"
    output_dir = "/home/jian/multi_drone/Multi_Agent_Drone/captured_frames/20260304_152454_alpha_annotated"

    # Create output directory
    os.makedirs(output_dir, exist_ok=True)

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

    # Get all frames
    frame_files = sorted([f for f in os.listdir(input_dir) if f.endswith('.jpg')])
    print(f"Testing {len(frame_files)} frames from {input_dir}")
    print("-" * 60)

    # Statistics
    all_detections = []
    frames_with_detections = []

    # Test different confidence thresholds
    confidence_thresholds = [0.1, 0.15, 0.2]

    for conf_threshold in confidence_thresholds:
        print(f"\n{'='*60}")
        print(f"Testing with confidence threshold: {conf_threshold}")
        print(f"{'='*60}")

        detection_count = 0
        frames_detected = 0

        for frame_file in frame_files:
            frame_path = os.path.join(input_dir, frame_file)
            img = cv2.imread(frame_path)

            if img is None:
                continue

            # Run detection
            results = model(img, conf=conf_threshold, verbose=False)

            # Process detections
            frame_detections = []

            for r in results:
                if r.boxes is not None and len(r.boxes) > 0:
                    for box in r.boxes:
                        x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                        conf = box.conf[0].cpu().numpy()
                        cls = int(box.cls[0].cpu().numpy())

                        if cls in visdrone_classes:
                            class_name = visdrone_classes[cls]
                            # Focus on people and car-related classes
                            if class_name in ['pedestrian', 'people', 'car', 'van', 'truck', 'bus']:
                                detection = {
                                    'class': class_name,
                                    'confidence': float(conf),
                                    'bbox': [int(x1), int(y1), int(x2), int(y2)]
                                }
                                frame_detections.append(detection)
                                detection_count += 1

            # Report if detections found
            if frame_detections:
                frames_detected += 1
                print(f"\n{frame_file}:")
                for det in frame_detections:
                    print(f"  - {det['class']}: conf={det['confidence']:.3f}, bbox={det['bbox']}")

                # Save annotated image for lowest threshold
                if conf_threshold == 0.1:
                    annotated_img = img.copy()
                    for det in frame_detections:
                        x1, y1, x2, y2 = det['bbox']
                        # Draw bounding box
                        color = (0, 255, 0) if 'pe' in det['class'] else (255, 0, 0)
                        cv2.rectangle(annotated_img, (x1, y1), (x2, y2), color, 2)
                        # Draw label
                        label = f"{det['class']}: {det['confidence']:.2f}"
                        cv2.putText(annotated_img, label, (x1, y1-5),
                                  cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

                    output_path = os.path.join(output_dir, frame_file)
                    cv2.imwrite(output_path, annotated_img)

        # Summary for this threshold
        print(f"\n{'-'*40}")
        print(f"Summary for conf={conf_threshold}:")
        print(f"  Total detections: {detection_count}")
        print(f"  Frames with detections: {frames_detected}/{len(frame_files)}")
        if frames_detected > 0:
            print(f"  Detection rate: {frames_detected/len(frame_files)*100:.1f}%")

    print(f"\n{'='*60}")
    print("TESTING COMPLETE")
    print(f"Annotated images saved to: {output_dir}")

if __name__ == "__main__":
    test_all_frames()
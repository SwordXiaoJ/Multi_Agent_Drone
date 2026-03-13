# Camera Angle Optimization Results

## Problem
- Drone landing gear visible in camera frame causing false YOLO detections (misidentified as vehicles)
- Need to find optimal camera angle that excludes landing gear while maintaining ground coverage

## Camera Angle Tests

| Angle | Pitch (radians) | Forward Tilt | Result | Issues |
|-------|----------------|--------------|---------|---------|
| 90° | 1.5708 | 0° (straight down) | Landing gear visible | False positives from landing gear |
| 80° | 1.3963 | 10° | Landing gear visible | Still shows landing gear |
| 75° | 1.3090 | 15° | Landing gear slightly visible | User reports: "会漏出来底部支架" (shows landing gear) |
| 70° | 1.2217 | 20° | No landing gear | User reports: "太倾斜了" (too tilted), cuts off targets |
| ~~78°~~ | ~~1.3614~~ | ~~12°~~ | ~~Wrong direction!~~ | ~~Should be between 70-75°, not above 75°~~ |
| **72°** | **1.2566** | **18°** | **Current setting** | **Optimal balance between 70° and 75°** |

## Configuration Location
File: `/home/jian/multi_drone/PX4-Autopilot/Tools/simulation/gz/models/x500_depth/model.sdf`

```xml
<!-- Current 72° configuration -->
<pose>.12 .03 .242 0 1.2566 0</pose>
```

## Cropping Settings
File: `/home/jian/multi_drone/Multi_Agent_Drone/agents/common/mission_executor.py`

- With 90°-75°: Used cropping (15-30%) to remove landing gear
- With 70°-72°: No cropping needed (FRAME_CROP_BOTTOM_PCT = 0.0)

## Recommendation
The 72° angle (18° forward tilt) provides the best balance:
- Should exclude landing gear from frame (more tilted than 75°)
- Should maintain better ground coverage than 70°
- No cropping needed (preserves full resolution)

## Logic
- 75° shows landing gear → need more forward tilt
- 70° is too tilted → need less forward tilt
- 72° is the midpoint: (70° + 75°) / 2 = 72.5° ≈ 72°

## Next Steps
1. Test the 72° configuration with actual YOLO detection
2. If landing gear still visible, try 71° (closer to 70°)
3. If too tilted, try 73° or 74° (closer to 75°)
3. Verify detection accuracy on ground targets
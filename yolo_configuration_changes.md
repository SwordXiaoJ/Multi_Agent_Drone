# YOLO配置更新总结

## 问题诊断
前端显示"Detections: 0"的原因：
1. **模型不匹配**: 系统使用`yolov8n.pt`（通用模型），而测试时使用`yolov8l-visdrone.pt`（航拍专用）
2. **置信度过高**: 默认0.5的阈值对72°相机角度下的小目标过于严格

## 配置更改

### 1. YOLO模型更新
将所有位置的默认模型从 `yolov8n.pt` 更新为 `yolov8l-visdrone.pt`：

| 文件 | 行号 | 更改内容 |
|------|------|----------|
| agents/common/detector.py | 36 | 默认model_path: yolov8n.pt → yolov8l-visdrone.pt |
| agents/common/mission_executor.py | 107 | 默认yolo_model: yolov8n.pt → yolov8l-visdrone.pt |
| agents/drone_alpha/agent.py | 62 | 环境变量默认: yolov8n.pt → yolov8l-visdrone.pt |
| agents/drone_bravo/agent.py | 62 | 环境变量默认: yolov8n.pt → yolov8l-visdrone.pt |
| agents/drone_charlie/agent.py | 62 | 环境变量默认: yolov8l-visdrone.pt |

### 2. 置信度阈值更新
将所有位置的置信度从 `0.5` 降低到 `0.15`：

| 文件 | 行号 | 更改内容 |
|------|------|----------|
| agents/common/detector.py | 36 | 默认confidence: 0.5 → 0.15 |
| agents/common/mission_executor.py | 108 | 默认yolo_confidence: 0.5 → 0.15 |
| agents/drone_alpha/agent.py | 63 | 环境变量默认: 0.5 → 0.15 |
| agents/drone_bravo/agent.py | 63 | 环境变量默认: 0.5 → 0.15 |
| agents/drone_charlie/agent.py | 63 | 环境变量默认: 0.15 |
| frontend/dashboard.py | 243 | 滑块默认值: 0.5 → 0.15 |

## VisDrone模型优势
- **专为航拍设计**: 训练数据来自无人机视角
- **小目标优化**: 对远距离小目标检测更好
- **类别匹配**: 包含pedestrian, people, car, van, truck等适合场景的类别

## 预期效果
1. **检测率提升**: 使用专用模型+低阈值，应能检测到更多目标
2. **与测试一致**: 现在运行环境与单独测试环境配置相同
3. **减少漏检**: 72°相机角度下的车辆和行人应能被正确识别

## 注意事项
- 降低阈值到0.15可能增加误检，但配合多帧验证(min_hits=2)可减少误报
- yolov8l-visdrone.pt模型较大，首次加载可能较慢
- 确保模型文件存在于: `/home/jian/multi_drone/Multi_Agent_Drone/yolov8l-visdrone.pt`

## 重启指令
更改生效需要重启整个系统：
```bash
# 停止所有服务
./stop_all.sh

# 重新启动
./launch_3_drones.sh
```
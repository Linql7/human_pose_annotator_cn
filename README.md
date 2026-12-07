# 视频 2D 人体姿态标注工具 (Video Pose Annotation Tool)

这是一个轻量级、注重隐私保护的本地桌面工具，专为标注视频或图像序列中**单目标的 2D 姿态关键点**而设计。本工具非常适合行为学研究与姿态估计数据集制作，支持直接读取视频按需抽帧标注，并具备跨视频来源追踪与重复帧检测机制。默认配置采用 **COCO-17 人体骨架**，也可轻松扩展为其他自定义人体或动物骨架结构。

![工具界面概览](images/gui.png)
*主界面展示：左侧关键点与骨架可视化画布，右侧控制面板（现已全面汉化为中文界面）*

## 为什么选择本工具？

- **直接面向视频**：直接加载视频文件，仅在保存标注时自动抽取对应帧，无需预先将整段视频拆分为海量图片
- **支持图片序列**：支持将按数字编号命名的图片文件夹作为连续帧序列加载
- **智能项目管理**：
  - 支持在同一个标注项目中合并管理多个视频的标注
  - 自动检测同一视频的重复帧，避免重复打标
  - 清晰追踪每一帧标注对应的源视频与帧号
- **隐私安全优先**：完全在本地离线运行，非常适合敏感实验或行为学研究数据
- **面向科研与训练**：
  - 导出的标注文件遵循标准 **COCO Keypoint JSON** 格式，可直接用于主流姿态估计模型（如 YOLO-Pose、MMPose 等）训练
  - 虽然界面与画布显示中文关键点名称（如“鼻子”、“左肩”），底层导出的 JSON 仍保持标准 COCO 英文标识（如 `nose`、`left_shoulder`），兼顾易用性与框架兼容性
- **高度可定制**：可在 `pose_config.py` 中自定义骨架结构、关键点名称、中文显示名及配色
- **轻量易部署**：依赖极少，普通电脑即可流畅运行，并支持中文文件路径读写

## 功能特性

- 交互式姿态关键点标注与可视化回看
- 支持标准 COCO 格式 JSON 标注文件的读取与更新
- 可配置的关键点与骨骼连线定义
- 实时可视化渲染：
  - 区分可见性状态的关键点及中文名称标签
  - 骨骼拓扑连线
  - 根据关键点自动计算的外接边界框（Bounding Box）
  - 当前帧元数据与标注进度统计
- 支持鼠标滚轮以光标为中心缩放画布
- 深色画布背景，便于观察关键点与骨架
- 支持加载形如 `000000000000.jpg` 的数字编号图片文件夹

## 环境依赖

```text
python >= 3.6
PyQt5
opencv-python-headless
numpy
```

## 项目目录结构

```text
human_pose_annotator/
├── pose_config.py        # 姿态配置管理（关键点定义、中文名称映射、骨架连线、颜色）
├── annotator.py          # 主图形界面程序（中文界面）
├── requirements.txt      # Python 依赖列表
├── README.md             # 项目中文说明文档
└── demo/                 # 示例视频、抽帧图片与 COCO 标注样例
    ├── demo.mp4
    ├── annotations.json
    └── frames/
```

## 安装步骤

1. 克隆本仓库：
```bash
git clone https://github.com/Sooophy/human_pose_annotator.git
```

2. 安装依赖包：
```bash
pip install -r requirements.txt
```

如果你之前安装过非 headless 版的 `opencv-python`，建议替换为 `opencv-python-headless`，以避免与 PyQt5 的 Qt 平台插件发生冲突：
```bash
pip uninstall opencv-python
pip install opencv-python-headless
```

## 使用指南

### 快速开始

1. 启动程序：
```bash
python annotator.py
```

2. 设置输出目录与加载数据：
   - 点击 **“设置输出目录”** 选择结果保存文件夹（程序会自动在其中创建 `frames/` 子目录；若该目录下已有 `annotations.json`，会自动加载现有标注）
   - 点击 **“加载视频”** 选择待标注的视频文件（支持 `.mp4`、`.avi`、`.mov`）
   - 或点击 **“加载图片文件夹”**，选中目标文件夹中的任意一张数字编号图片
     - 图片文件夹模式下，文件夹名称将作为数据来源名称（`video_file`）记录
     - 图片文件名应为纯数字编号（建议从 0 开始），例如 `000000000000.jpg`、`000000000001.jpg`、`000000000002.jpg`
   - 也可以点击 **“加载已有标注 (JSON)”** 直接打开已有的 `annotations.json`（例如 `demo/annotations.json`）进行查看或修改

3. 多视频项目管理：
   - 同一个输出目录下可以先后加载多个不同视频进行标注
   - 所有标注统一保存在同一个 COCO 格式的 `annotations.json` 文件中
   - 每张导出图片通过 `video_file` 和 `frame_number` 追踪来源，防止同一视频同一帧被重复创建

### 界面布局说明

1. **顶部文件控制按钮**：
   - **加载视频**：选择需要标注的视频文件
   - **加载图片文件夹**：选择包含数字编号图片的文件夹
   - **加载已有标注 (JSON)**：导入已有的 COCO 标注文件并自动定位输出目录
   - **设置输出目录**：指定 `annotations.json` 和 `frames/` 帧图片的保存位置

2. **已标注帧列表 / 帧导航**：
   - **下拉选择框**：快速跳转到已保存标注的历史帧
   - **横向滑块与帧号输入框**：在当前加载的视频或图片序列中逐帧/跳帧浏览

3. **关键点列表**：
   - 按人体从头到脚解剖学顺序排列，左右对称部位成对分组
   - 点击列表项即可选中当前要打点的部位

4. **底部操作按钮**：
   - **重置当前选中关键点**：清除当前选中部位的标注点
   - **保存当前帧标注**：导出当前帧图片并将关键点写入 `annotations.json`
   - **清空当前帧所有关键点**：清除当前画面上的全部关键点
   - **退出程序**：弹窗确认后安全退出

### 关键点标注操作

1. **基本鼠标操作**：
   - 先在右侧 **关键点列表** 中点击选择要标注的关键点
   - **鼠标左键点击画布**：放置或移动 **可见关键点**（COCO 可见性 `v = 2`）
   - **鼠标右键点击画布**：放置或移动 **遮挡/估计关键点**（COCO 可见性 `v = 1`）
   - **鼠标滚轮滚动**：放大或缩小画布以便精细打点

2. **关键点列表颜色状态反馈**：
   - **白色背景**：尚未标注（`v = 0`）
   - **浅绿色背景**：已标注为可见关键点（左键，`v = 2`，画布上实心显示）
   - **黄色背景**：已标注为遮挡/估计关键点（右键，`v = 1`，画布上半透明显示）

3. **默认 17 个关键点中英文对照（COCO-17）**：
   - 鼻子 (`nose`)
   - 左眼 (`left_eye`)、右眼 (`right_eye`)
   - 左耳 (`left_ear`)、右耳 (`right_ear`)
   - 左肩 (`left_shoulder`)、右肩 (`right_shoulder`)
   - 左肘 (`left_elbow`)、右肘 (`right_elbow`)
   - 左手腕 (`left_wrist`)、右手腕 (`right_wrist`)
   - 左髋 (`left_hip`)、右髋 (`right_hip`)
   - 左膝 (`left_knee`)、右膝 (`right_knee`)
   - 左脚踝 (`left_ankle`)、右脚踝 (`right_ankle`)

4. **右侧元数据状态面板**：
   ```text
   数据状态：仅当前数据源（未标注） / 仅已有标注 / 已有标注 + 当前数据源
   视频/来源：[文件名].mp4
   当前帧号：[帧编号]
   图像 ID：[未分配（新帧） 或 已有 ID]
   边界框 (BBox)：x=0.0, y=0.0, 宽=0.0, 高=0.0
   可见关键点（左键）：[数量]
   遮挡/估计关键点（右键）：[数量]
   未标注关键点：[剩余数量]
   ```

### 保存工作成果

**重要提示：程序不会自动保存帧标注！**

1. **显式保存机制**：
   - 完成一帧打点后，必须手动点击 **“保存当前帧标注”** 才会写入磁盘
   - 以下操作**不会**自动保存当前未保存的修改：
     * 拖动滑块或切换帧号
     * 切换加载另一个视频
     * 直接关闭或退出程序
   - 请务必在切帧、休息或退出程序前点击保存

2. **输出文件说明**：
   - 标注数据保存在输出目录下的 `annotations.json`
   - 对应的帧图像自动按 12 位编号保存在 `frames/` 子目录下（例如 `000000000001.jpg`）
   - 若当前视频的同一帧已保存过，再次点击保存时会弹窗询问是否覆盖更新原标注

## 自定义骨架配置

你可以通过修改 `pose_config.py` 自定义关键点体系：
- `self.keypoint_names`：写入 COCO JSON 的内部关键点标识列表
- `self.keypoint_display_names`：界面列表与画布上显示的中文名称映射字典
- `self.skeleton`：骨骼连接关系（从 1 开始的关键点序号对）
- `self.keypoint_colors`：每个关键点的显示颜色

示例配置（COCO-17）：

```python
self.keypoint_names = [
    "nose", "left_eye", "right_eye", "left_ear", "right_ear",
    "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
    "left_wrist", "right_wrist", "left_hip", "right_hip",
    "left_knee", "right_knee", "left_ankle", "right_ankle"
]

self.keypoint_display_names = {
    "nose": "鼻子",
    "left_eye": "左眼",
    "right_eye": "右眼",
    # ... 其余部位中文映射
}
```

## 实现细节说明

### 自动边界框 (Bounding Box) 计算
- 默认在所有已标注关键点的最外围四周各扩展 `30` 像素（padding）以生成边界框
- 如需调整外扩边距，可修改 `annotator.py` 中 `KeypointScene.calculate_bbox` 方法内的 `padding = 30` 参数

### 导出 JSON 数据结构
- **图像信息 (`images`)**：
  ```json
  {
    "id": 1,
    "file_name": "000000000001.jpg",
    "video_file": "demo.mp4",
    "frame_number": 110,
    "width": 1920,
    "height": 1080,
    "fps": 24.0,
    "date_captured": "2025-02-28 21:08:42"
  }
  ```
- **标注信息 (`annotations`)**：
  ```json
  {
    "id": 1,
    "image_id": 1,
    "category_id": 1,
    "bbox": [x, y, width, height],
    "keypoints": [x1, y1, v1, x2, y2, v2, "..."],
    "num_keypoints": 17
  }
  ```

## 开源许可 (License)

本项目基于 MIT 许可证开源（The MIT License）。

## 致谢

本工具采用标准 COCO Keypoint 数据格式规范，服务于人体与动物姿态估计研究。

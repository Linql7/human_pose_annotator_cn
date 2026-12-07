import sys
import json
import os
import cv2
import numpy as np
from datetime import datetime
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                           QHBoxLayout, QLabel, QPushButton, QFileDialog, 
                           QListWidget, QListWidgetItem, QGraphicsView, QGraphicsScene, QSlider,
                           QSpinBox, QMessageBox, QComboBox, QTextEdit)
from PyQt5.QtGui import QImage, QPixmap, QPainter, QPen, QColor, QTextCursor
from PyQt5.QtCore import Qt, QRectF, QTranslator, QLocale, QLibraryInfo

from pose_config import*


def imread_unicode(image_path):
    """支持中文路径的图片读取"""
    try:
        data = np.fromfile(image_path, dtype=np.uint8)
        if data.size == 0:
            return None
        return cv2.imdecode(data, cv2.IMREAD_COLOR)
    except Exception:
        return None


def imwrite_unicode(output_path, frame):
    """支持中文路径的图片保存"""
    try:
        ext = os.path.splitext(output_path)[1] or ".jpg"
        success, encoded = cv2.imencode(ext, frame)
        if not success:
            return False
        encoded.tofile(output_path)
        return True
    except Exception:
        return False


def prefer_pyqt_qt_plugins():
    """Avoid OpenCV's bundled Qt plugins shadowing PyQt's platform plugins."""
    for env_var in ("QT_QPA_PLATFORM_PLUGIN_PATH", "QT_PLUGIN_PATH"):
        plugin_path = os.environ.get(env_var, "")
        if not plugin_path:
            continue

        paths = [
            path for path in plugin_path.split(os.pathsep)
            if "cv2" not in path
        ]
        if paths:
            os.environ[env_var] = os.pathsep.join(paths)
        else:
            os.environ.pop(env_var, None)


class VideoProcessor:
    def __init__(self):
        self.video_path = None
        self.video_file = None
        self.cap = None
        self.total_frames = 0
        self.fps = 0
        self.frame_width = 0
        self.frame_height = 0
        
    def load_video(self, video_path):
        if self.cap is not None:
            self.cap.release()

        self.video_path = video_path
        self.video_file = os.path.basename(video_path)
        self.cap = cv2.VideoCapture(video_path)
        if not self.cap.isOpened():
            self.cap.release()
            self.cap = None
            self.total_frames = 0
            self.fps = 0
            self.frame_width = 0
            self.frame_height = 0
            return False

        self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.fps = self.cap.get(cv2.CAP_PROP_FPS)
        self.frame_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.frame_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if self.total_frames <= 0:
            self.cap.release()
            self.cap = None
            return False
        return True

    def frame_range(self):
        if self.total_frames <= 0:
            return None
        return 0, self.total_frames - 1
        
    def get_frame(self, frame_number):
        if self.cap is None:
            return None
        
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
        ret, frame = self.cap.read()
        if ret:
            # return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            return frame
        return None
    
    def save_frame(self, frame_number, output_dir, image_id):
        frame = self.get_frame(frame_number)
        if frame is not None:
            # 使用 12 位图像 ID 格式化文件名（COCO 标准格式）
            filename = f"{image_id:012d}.jpg"
            output_path = os.path.join(output_dir, filename)
            if imwrite_unicode(output_path, frame):
                return filename
        return None
    
    def close(self):
        if self.cap is not None:
            self.cap.release()


class ImageFolderProcessor:
    valid_extensions = {".jpg", ".jpeg", ".png"}

    def __init__(self):
        self.folder_path = None
        self.video_file = None
        self.frame_paths = {}
        self.frame_numbers = []
        self.frame_width = 0
        self.frame_height = 0
        self.fps = 0

    def load_folder(self, folder_path):
        self.folder_path = folder_path
        self.video_file = os.path.basename(os.path.normpath(folder_path))
        self.frame_paths = {}
        self.frame_numbers = []
        self.frame_width = 0
        self.frame_height = 0

        for filename in os.listdir(folder_path):
            stem, ext = os.path.splitext(filename)
            if ext.lower() not in self.valid_extensions or not stem.isdigit():
                continue
            frame_number = int(stem)
            self.frame_paths[frame_number] = os.path.join(folder_path, filename)

        self.frame_numbers = sorted(self.frame_paths)
        if not self.frame_numbers:
            return False

        first_frame = self.get_frame(self.frame_numbers[0])
        if first_frame is None:
            return False

        self.frame_height, self.frame_width = first_frame.shape[:2]
        return True

    def frame_range(self):
        if not self.frame_numbers:
            return None
        return self.frame_numbers[0], self.frame_numbers[-1]

    def get_frame(self, frame_number):
        image_path = self.frame_paths.get(frame_number)
        if image_path is None:
            return None
        return imread_unicode(image_path)

    def save_frame(self, frame_number, output_dir, image_id):
        frame = self.get_frame(frame_number)
        if frame is not None:
            filename = f"{image_id:012d}.jpg"
            output_path = os.path.join(output_dir, filename)
            if imwrite_unicode(output_path, frame):
                return filename
        return None

class ImageViewer(QGraphicsView):
    def __init__(self, pose_config, parent=None):
        super().__init__(parent)
        self.setScene(KeypointScene(pose_config))
        self.setRenderHint(QPainter.Antialiasing)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setBackgroundBrush(QColor(30, 30, 30))
        self.setFrameShape(QGraphicsView.NoFrame)
        
    def wheelEvent(self, event):
        zoom_in_factor = 1.25
        zoom_out_factor = 1 / zoom_in_factor
        zoom_factor = zoom_in_factor if event.angleDelta().y() > 0 else zoom_out_factor
        self.scale(zoom_factor, zoom_factor)
            
class KeypointScene(QGraphicsScene):
    def __init__(self, pose_config, parent=None):
        super().__init__(parent)
        self.pose_config = pose_config
        self.keypoints = {}
        self.current_keypoint = None
        self.keypoint_items = {}
        self.keypoint_updated = None
        self.bbox_item = None
        self.skeleton_lines = []  # Add this line to track skeleton lines
        self.editing_enabled = True
        
        # Colors for different states
        self.highlighted_color = QColor(255, 255, 0)  # Yellow for highlighted
        self.visible_color = QColor(0, 255, 0)       # Green for visible
        self.invisible_color = QColor(255, 165, 0)    # Orange for invisible but labeled

    def mousePressEvent(self, event):
        if not self.editing_enabled:
            return
            
        if self.current_keypoint:
            pos = event.scenePos()
            # Right click for visibility=1 (labeled but not visible)
            if event.button() == Qt.RightButton:
                self.keypoints[self.current_keypoint] = (pos.x(), pos.y(), 1)
            # Left click for visibility=2 (visible)
            elif event.button() == Qt.LeftButton:
                self.keypoints[self.current_keypoint] = (pos.x(), pos.y(), 2)
                
            self.update_keypoint_visuals()
            
            if self.keypoint_updated:
                self.keypoint_updated(self.current_keypoint, True)
            
            self.update_bounding_box()

    def update_keypoint_visuals(self):
        # Clear existing visualizations
        for items in self.keypoint_items.values():
            for item in items:
                self.removeItem(item)
        self.keypoint_items.clear()
        
        # Draw skeleton first
        self.draw_skeleton()
        
        # Draw keypoints
        for kp_name, (x, y, v) in self.keypoints.items():
            items = []
            
            # Use colors from pose_config instead of self.keypoint_colors
            base_color = self.pose_config.keypoint_colors.get(kp_name, QColor(0, 255, 0))
            if kp_name == self.current_keypoint:
                color = QColor(255, 255, 0)  # Highlight in yellow
            else:
                color = QColor(base_color)
            
            # Adjust opacity based on visibility
            if v == 1:  # Labeled but not visible
                color.setAlpha(128)
            
            # 绘制关键点与中文标签
            ellipse = self.addEllipse(x-3, y-3, 6, 6, QPen(color), color)
            text = self.addText(self.pose_config.get_keypoint_label(kp_name))
            text.setDefaultTextColor(color)
            text.setPos(x+5, y+5)
            
            items.extend([ellipse, text])
            self.keypoint_items[kp_name] = items
        
        self.update_bounding_box()
    
    def calculate_bbox(self):
        """Calculate bounding box from keypoints"""
        if not self.keypoints:
            return None
            
        valid_x = [x for x, y, v in self.keypoints.values()]
        valid_y = [y for x, y, v in self.keypoints.values()]
        
        if valid_x and valid_y:
            x_min, x_max = min(valid_x), max(valid_x)
            y_min, y_max = min(valid_y), max(valid_y)
            
            # Add padding to make box slightly larger than the keypoints
            padding = 30
            x_min -= padding
            y_min -= padding
            x_max += padding
            y_max += padding
            
            return [x_min, y_min, x_max - x_min, y_max - y_min]
        return None

    def set_current_keypoint(self, keypoint_name):
        """Set the currently selected keypoint and update visuals"""
        self.current_keypoint = keypoint_name
        # Highlight the currently selected keypoint
        self.update_keypoint_visuals()

    def reset_keypoint(self, keypoint_name):
        """Reset (remove) a specific keypoint"""
        if keypoint_name in self.keypoints:
            del self.keypoints[keypoint_name]
            self.update_keypoint_visuals()
            if hasattr(self, 'keypoint_updated'):
                self.keypoint_updated(keypoint_name, False)    
    
    
    # Add skeleton drawing functionality
    def draw_skeleton(self):
        # Clear existing skeleton lines
        for line in self.skeleton_lines:
            self.removeItem(line)
        self.skeleton_lines.clear()
        
        keypoints_list = []
        for kp_name in self.pose_config.keypoint_names:
            if kp_name in self.keypoints:
                x, y, v = self.keypoints[kp_name]
                keypoints_list.append((x, y, v))
            else:
                keypoints_list.append((0, 0, 0))
        
        for connection in self.pose_config.skeleton:
            start_idx = connection[0] - 1
            end_idx = connection[1] - 1
            
            if (start_idx < len(keypoints_list) and end_idx < len(keypoints_list)):
                start_x, start_y, start_v = keypoints_list[start_idx]
                end_x, end_y, end_v = keypoints_list[end_idx]
                
                if start_v > 0 and end_v > 0:
                    pen = QPen(self.pose_config.skeleton_color)
                    pen.setWidth(2)
                    line = self.addLine(start_x, start_y, end_x, end_y, pen)
                    self.skeleton_lines.append(line)  # Store the line

    
    def update_bounding_box(self):
        if self.bbox_item:
            self.removeItem(self.bbox_item)
            self.bbox_item = None
        
        bbox = self.calculate_bbox()
        if bbox:
            pen = QPen(QColor(255, 165, 0))  # Orange color
            pen.setStyle(Qt.DashLine)
            pen.setWidth(2)
            self.bbox_item = self.addRect(bbox[0], bbox[1], bbox[2], bbox[3], pen)


class IntegratedPoseTool(QMainWindow):
    def __init__(self, pose_config):
        super().__init__()
        self.pose_config = pose_config  # Store the pose config
        self.video_processor = VideoProcessor()
        self.image_folder_processor = ImageFolderProcessor()
        self.active_source = None
        self.current_frame_number = 0
        self.output_dir = None
        self.current_image_data = None
        self.current_annotation_data = None
        self.current_frame_bgr = None
        self.is_syncing_frame_controls = False
        self.annotations = self.create_empty_annotations()
        self.initUI()

    def create_empty_annotations(self):
        return {
            "info": {
                "description": "Pose Keypoint Dataset",
                "url": "",
                "version": "1.0",
                "year": datetime.now().year,
                "contributor": "",
                "date_created": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            },
            "licenses": [{"url": "", "id": 1, "name": ""}],
            "images": [],
            "annotations": [],
            "categories": [self.pose_config.get_category_config()]
        }
        
    def setOutputDirectory(self):
        self.output_dir = QFileDialog.getExistingDirectory(
            self, "选择输出保存目录")
        if self.output_dir:
            # 创建帧图片保存子目录
            os.makedirs(os.path.join(self.output_dir, "frames"), exist_ok=True)
            
            # 检查目录下是否已有标注文件
            annotation_file = os.path.join(self.output_dir, 'annotations.json')
            if os.path.exists(annotation_file):
                try:
                    with open(annotation_file, 'r', encoding='utf-8') as f:
                        self.annotations = json.load(f)
                    self.normalizeAnnotations()
                    # 使用现有标注更新已标注帧下拉列表
                    self.updateFrameDropdown()
                    QMessageBox.information(self, "已加载现有标注", 
                                        f"已从以下路径加载现有标注文件：\n{annotation_file}\n"
                                        f"共包含 {len(self.annotations.get('images', []))} 张图片和 "
                                        f"{len(self.annotations.get('annotations', []))} 条标注。")
                except Exception as e:
                    QMessageBox.warning(self, "错误", f"加载现有标注文件失败：{str(e)}")
            else:
                QMessageBox.information(self, "新建标注文件", 
                                    f"将在以下路径创建新的标注文件：\n{annotation_file}")
    
        
    def exitProgram(self):
        reply = QMessageBox.question(self, '退出程序',
                                   '确定要退出程序吗？\n（注意：未点击保存的当前帧修改将会丢失）',
                                   QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        
        if reply == QMessageBox.Yes:
            self.close()

    def initUI(self):
        self.setWindowTitle('2D 人体姿态标注与可视化工具')
        self.setGeometry(100, 100, 1400, 800)
        
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        layout = QHBoxLayout(main_widget)
        
        # 创建左侧图像画布
        self.viewer = ImageViewer(self.pose_config)
        layout.addWidget(self.viewer, stretch=2)
        
        # 创建右侧控制面板
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        layout.addWidget(right_panel, stretch=1)
        
        # 文件与数据源加载区
        file_group = QVBoxLayout()
        load_video_btn = QPushButton('加载视频')
        load_video_btn.clicked.connect(self.loadVideo)
        file_group.addWidget(load_video_btn)

        load_image_folder_btn = QPushButton('加载图片文件夹')
        load_image_folder_btn.clicked.connect(self.loadImageFolder)
        file_group.addWidget(load_image_folder_btn)
        
        load_annotations_btn = QPushButton('加载已有标注 (JSON)')
        load_annotations_btn.clicked.connect(self.loadAnnotations)
        file_group.addWidget(load_annotations_btn)
        
        set_output_btn = QPushButton('设置输出目录')
        set_output_btn.clicked.connect(self.setOutputDirectory)
        file_group.addWidget(set_output_btn)
        right_layout.addLayout(file_group)
        
        # 帧选择与导航区
        frame_group = QVBoxLayout()
        right_layout.addWidget(QLabel('已标注帧列表 / 帧导航：'))
        
        # 已标注帧下拉框
        self.frame_dropdown = QComboBox()
        self.frame_dropdown.currentIndexChanged.connect(self.loadSelectedFrame)
        frame_group.addWidget(self.frame_dropdown)
        
        # 视频帧进度滑块与数字输入框
        frame_control = QHBoxLayout()
        self.frame_slider = QSlider(Qt.Horizontal)
        self.frame_slider.valueChanged.connect(self.updateFrame)
        frame_control.addWidget(self.frame_slider)
        
        self.frame_spinbox = QSpinBox()
        self.frame_spinbox.valueChanged.connect(self.updateFrame)
        frame_control.addWidget(self.frame_spinbox)
        frame_group.addLayout(frame_control)
        right_layout.addLayout(frame_group)
        
        # 关键点列表区
        right_layout.addWidget(QLabel('关键点列表（左键=可见[绿] / 右键=遮挡[黄]）：'))
        self.keypoint_list = QListWidget()
        for kp_name in self.pose_config.keypoint_names:
            item = QListWidgetItem(self.pose_config.get_keypoint_label(kp_name))
            item.setData(Qt.UserRole, kp_name)
            self.keypoint_list.addItem(item)
        self.keypoint_list.setFixedHeight(
            self.keypoint_list.sizeHintForRow(0) * len(self.pose_config.keypoint_names) + 10)
        self.keypoint_list.currentItemChanged.connect(
            lambda current, _: self.viewer.scene().set_current_keypoint(
                current.data(Qt.UserRole) if current else None))
        self.keypoint_list.setCurrentRow(0)
        right_layout.addWidget(self.keypoint_list)
        
        # 标注操作按钮区
        buttons_layout = QVBoxLayout()
        reset_keypoint_btn = QPushButton('重置当前选中关键点')
        reset_keypoint_btn.clicked.connect(self.resetSelectedKeypoint)
        buttons_layout.addWidget(reset_keypoint_btn)

        save_btn = QPushButton('保存当前帧标注')
        save_btn.clicked.connect(self.saveBtnClicked)  
        buttons_layout.addWidget(save_btn)
        
        reset_btn = QPushButton('清空当前帧所有关键点')
        reset_btn.clicked.connect(self.resetCurrent)
        buttons_layout.addWidget(reset_btn)
        
        # 退出按钮
        exit_btn = QPushButton('退出程序')
        exit_btn.clicked.connect(self.exitProgram)
        buttons_layout.addWidget(exit_btn)
        
        right_layout.addLayout(buttons_layout)
        
        # 当前帧元数据信息面板
        self.info_label = QLabel("请先设置输出目录，并加载视频、图片文件夹或已有标注文件。")
        self.info_label.setWordWrap(True)
        right_layout.addWidget(self.info_label)
        
        # 绑定关键点状态更新回调
        self.viewer.scene().keypoint_updated = self.updateKeypointStatus
        
        # 底部操作日志区域
        right_layout.addWidget(QLabel('操作日志：'))
        self.message_prompt = QTextEdit()
        self.message_prompt.setReadOnly(True)
        self.message_prompt.setMaximumHeight(100)
        right_layout.addWidget(self.message_prompt)
    
    def saveBtnClicked(self):
        image_data = self.saveAnnotations()
        if not image_data:
            return

        current_video = image_data.get("video_file", "未知")
        current_frame = image_data.get("frame_number", "未知")
        current_id = image_data.get("id", "未知")
        
        # 添加保存记录到日志区
        message = f"已保存：第 {current_frame} 帧（图像 ID: {current_id}），来源：{current_video}"
        self.addStatusMessage(message, "red")
    
    
    def addStatusMessage(self, message, color="black"):
        # Get current time
        current_time = datetime.now().strftime("%H:%M:%S")
        
        # Format message with timestamp
        formatted_message = f"[{current_time}] {message}"
        
        # Create HTML with specified color
        html = f"<span style='color:{color};'>{formatted_message}</span><br>"
        
        # Add message to the prompt
        self.message_prompt.moveCursor(QTextCursor.End)
        self.message_prompt.insertHtml(html)
        self.message_prompt.ensureCursorVisible()       
        
    def findKeypointItem(self, keypoint_name):
        for i in range(self.keypoint_list.count()):
            item = self.keypoint_list.item(i)
            if item.data(Qt.UserRole) == keypoint_name:
                return item
        return None

    def updateKeypointStatus(self, keypoint_name, is_labeled):
        item = self.findKeypointItem(keypoint_name)
        if item is not None:
            # 从画布获取当前关键点的可见性状态 (v)
            visibility = 0  # 默认未标注
            if keypoint_name in self.viewer.scene().keypoints:
                _, _, v = self.viewer.scene().keypoints[keypoint_name]
                visibility = v
                
            if is_labeled:
                if visibility == 1:  # 已标注但遮挡
                    item.setBackground(QColor(255, 255, 0))  # 黄色：遮挡/估计
                else:  # visibility == 2，可见
                    item.setBackground(QColor(200, 255, 200))  # 浅绿：可见
            else:
                item.setBackground(QColor(255, 255, 255))  # 白色：未标注

    def find_image(self, image_id):
        return next((img for img in self.annotations.get('images', [])
                     if img.get('id') == image_id), None)

    def find_annotation(self, image_id):
        return next((ann for ann in self.annotations.get('annotations', [])
                     if ann.get('image_id') == image_id), None)

    def find_existing_frame(self, video_file, frame_number):
        for image in self.annotations.get("images", []):
            if (image.get("video_file") == video_file and
                    image.get("frame_number") == frame_number):
                return image, self.find_annotation(image.get("id"))
        return None, None

    def build_keypoints(self):
        keypoints = []
        for kp_name in self.pose_config.keypoint_names:
            if kp_name in self.viewer.scene().keypoints:
                x, y, v = self.viewer.scene().keypoints[kp_name]
                keypoints.extend([x, y, v])
            else:
                keypoints.extend([0, 0, 0])
        return keypoints

    def next_annotation_id(self):
        return max([ann.get("id", 0) for ann in self.annotations.get("annotations", [])],
                   default=0) + 1

    def setFrameControls(self, frame_number):
        self.is_syncing_frame_controls = True
        self.frame_slider.blockSignals(True)
        self.frame_spinbox.blockSignals(True)
        self.frame_slider.setValue(frame_number)
        self.frame_spinbox.setValue(frame_number)
        self.frame_slider.blockSignals(False)
        self.frame_spinbox.blockSignals(False)
        self.is_syncing_frame_controls = False

    def setFrameRange(self, minimum, maximum):
        self.is_syncing_frame_controls = True
        self.frame_slider.blockSignals(True)
        self.frame_spinbox.blockSignals(True)
        self.frame_slider.setMinimum(minimum)
        self.frame_spinbox.setMinimum(minimum)
        self.frame_slider.setMaximum(maximum)
        self.frame_spinbox.setMaximum(maximum)
        self.frame_slider.blockSignals(False)
        self.frame_spinbox.blockSignals(False)
        self.is_syncing_frame_controls = False

    def setCurrentFrameState(self, image_data, annotation_data, frame_bgr):
        self.current_image_data = image_data
        self.current_annotation_data = annotation_data
        self.current_frame_bgr = frame_bgr
        self.current_frame_number = image_data.get("frame_number", 0)

    def active_source_matches(self, image_data):
        return self.active_source is not None and self.active_source.video_file == image_data.get("video_file")

    def activateSource(self, source):
        self.active_source = source
        min_frame, max_frame = source.frame_range()
        self.setFrameRange(min_frame, max_frame)
        self.updateFrame(min_frame)

    def normalizeAnnotations(self):
        self.annotations.setdefault('images', [])
        self.annotations.setdefault('annotations', [])
        self.annotations.setdefault('categories', [self.pose_config.get_category_config()])

    def writeAnnotationsFile(self):
        with open(os.path.join(self.output_dir, 'annotations.json'), 'w', encoding='utf-8') as f:
            json.dump(self.annotations, f, indent=2, ensure_ascii=False)

    def selectFrameDropdownByImageId(self, image_id):
        for i in range(self.frame_dropdown.count()):
            if self.frame_dropdown.itemData(i) == image_id:
                self.frame_dropdown.blockSignals(True)
                self.frame_dropdown.setCurrentIndex(i)
                self.frame_dropdown.blockSignals(False)
                return i
        return -1

    def showFrameState(self, image_data, annotation_data, frame_bgr):
        self.setCurrentFrameState(image_data, annotation_data, frame_bgr)
        self.displayFrame(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB), annotation_data)
        self.updateMetadataDisplay(image_data, annotation_data)

    # 加载已有标注文件
    def loadAnnotations(self):
        annotations_file, _ = QFileDialog.getOpenFileName(
            self, "选择标注文件", "", "JSON 标注文件 (*.json)")
        
        if not annotations_file:
            return
            
        try:
            with open(annotations_file, 'r', encoding='utf-8') as f:
                self.annotations = json.load(f)
            self.normalizeAnnotations()
            
            # 将输出目录自动设为该标注文件所在目录
            self.output_dir = os.path.dirname(annotations_file)
            
            # 更新已标注帧下拉列表
            self.updateFrameDropdown()
            
            QMessageBox.information(self, "加载标注成功", 
                                  f"成功加载 {len(self.annotations.get('images', []))} "
                                  f"张图片和 {len(self.annotations.get('annotations', []))} 条标注。")
        except Exception as e:
            QMessageBox.warning(self, "错误", f"加载标注文件失败：{str(e)}")
            
    def updateFrameDropdown(self):
        self.frame_dropdown.blockSignals(True)
        self.frame_dropdown.clear()
        for image in self.annotations.get('images', []):
            if 'id' not in image or 'frame_number' not in image:
                continue
            video_name = image.get('video_file')
            source_suffix = f", {video_name}" if video_name else ""
            self.frame_dropdown.addItem(
                f"第 {image['frame_number']} 帧 (ID: {image['id']}{source_suffix})", 
                userData=image['id'])
        self.frame_dropdown.blockSignals(False)


    def displayFrame(self, frame, annotation_data=None):
        height, width, channel = frame.shape
        bytes_per_line = 3 * width
        q_image = QImage(frame.data, width, height, bytes_per_line, QImage.Format_RGB888)
        
        # Create new scene
        new_scene = KeypointScene(self.pose_config)
        self.viewer.setScene(new_scene)
        
        # Add image to scene
        pixmap = QPixmap.fromImage(q_image)
        new_scene.addPixmap(pixmap)
        self.viewer.setSceneRect(QRectF(pixmap.rect()))
        self.viewer.fitInView(self.viewer.sceneRect(), Qt.KeepAspectRatio)
        
        # Reset keypoint highlights
        for i in range(self.keypoint_list.count()):
            self.keypoint_list.item(i).setBackground(QColor(255, 255, 255))
        
        # Set up keypoint update callback
        new_scene.keypoint_updated = self.updateKeypointStatus
        
        # Load existing keypoints if provided
        if annotation_data:
            keypoints = annotation_data.get('keypoints', [])
            for i, kp_name in enumerate(self.pose_config.keypoint_names):
                if i * 3 + 2 >= len(keypoints):
                    break
                x = keypoints[i * 3]
                y = keypoints[i * 3 + 1]
                v = keypoints[i * 3 + 2]
                if v > 0:  # If keypoint exists
                    new_scene.keypoints[kp_name] = (x, y, v)
                    self.updateKeypointStatus(kp_name, True)
            
            new_scene.update_keypoint_visuals()
        
        # 保持当前选中的关键点
        current_item = self.keypoint_list.currentItem()
        if current_item:
            new_scene.set_current_keypoint(current_item.data(Qt.UserRole))

    def updateMetadataDisplay(self, image_data, annotation_data):
        bbox = annotation_data.get('bbox', [0, 0, 0, 0])
        
        # 判断当前帧的数据来源状态
        if image_data.get('id') is None:
            source = "仅当前数据源（未标注）"
        else:
            if self.active_source_matches(image_data):
                source = "已有标注 + 当前数据源"
            else:
                source = "仅已有标注"
        
        # 统计各可见性关键点数量
        keypoints = annotation_data.get('keypoints', [])
        visible_points = len([k for k in keypoints[2::3] if k == 2])
        estimated_points = len([k for k in keypoints[2::3] if k == 1])
        video_file = image_data.get('video_file')
        video_display = "无" if video_file in (None, "N/A") else video_file
        image_id = image_data.get('id')
        id_display = "未分配（新帧）" if image_id is None else image_id
        
        info_text = (
            f"数据状态：{source}\n"
            f"视频/来源：{video_display}\n"
            f"当前帧号：{image_data.get('frame_number', '无')}\n"
            f"图像 ID：{id_display}\n"
            f"边界框 (BBox)：x={bbox[0]:.1f}, y={bbox[1]:.1f}, "
            f"宽={bbox[2]:.1f}, 高={bbox[3]:.1f}\n"
            f"可见关键点（左键）：{visible_points}\n"
            f"遮挡/估计关键点（右键）：{estimated_points}\n"
            f"未标注关键点：{len(self.pose_config.keypoint_names) - visible_points - estimated_points}"
        )
        self.info_label.setText(info_text)
        
    def loadVideo(self):
        video_path, _ = QFileDialog.getOpenFileName(
            self, "选择视频文件", "", "视频文件 (*.mp4 *.avi *.mov)")
        if video_path:
            if not self.video_processor.load_video(video_path):
                QMessageBox.warning(self, "错误", f"无法加载视频或视频不包含有效帧：\n{video_path}")
                return

            self.activateSource(self.video_processor)
            self.addStatusMessage(
                f"已加载视频：{self.video_processor.video_file}（共 {self.video_processor.total_frames} 帧）",
                "green"
            )

    def loadImageFolder(self):
        image_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择目标文件夹中的任意一张图片",
            "",
            "图片文件 (*.jpg *.jpeg *.png)"
        )
        if not image_path:
            return

        folder_path = os.path.dirname(image_path)
        if not self.image_folder_processor.load_folder(folder_path):
            QMessageBox.warning(
                self,
                "错误",
                "所选文件夹中未找到可读取的数字编号图片。\n"
                "请使用纯数字文件名，例如：000000000000.jpg、000000000001.jpg ..."
            )
            return

        self.video_processor.close()
        self.activateSource(self.image_folder_processor)
        self.addStatusMessage(
            f"已加载图片文件夹：{self.image_folder_processor.video_file}（共 {len(self.image_folder_processor.frame_numbers)} 张）",
            "green"
        )

    def loadSelectedFrame(self, index):
        if index < 0:
            return
            
        image_id = self.frame_dropdown.currentData()
        image_data = self.find_image(image_id)
        if image_data is None:
            QMessageBox.warning(self, "错误", f"未找到对应的标注图像 ID：{image_id}")
            return
        
        # 加载对应的标注数据
        annotation_data = self.find_annotation(image_id)
        if annotation_data is None:
            QMessageBox.warning(self, "错误", f"未找到图像 ID 为 {image_id} 的标注数据")
            return
        
        # 如果当前激活的数据源与该标注一致，则同步帧进度条
        if self.active_source_matches(image_data):
            self.current_frame_number = image_data.get('frame_number', 0)
            self.setFrameControls(self.current_frame_number)
            frame = self.active_source.get_frame(self.current_frame_number)
        else:
            # 从已导出的 frames 目录读取图片
            file_name = image_data.get('file_name')
            if not file_name:
                QMessageBox.warning(self, "错误", f"图像 ID {image_id} 缺少文件名信息")
                return
            image_path = os.path.join(self.output_dir, "frames", file_name)
            if not os.path.exists(image_path):
                QMessageBox.warning(self, "错误", f"未找到帧图片文件：{image_path}")
                return
            frame = imread_unicode(image_path)
        
        if frame is None:
            QMessageBox.warning(self, "错误", "读取帧图片失败。")
            return

        self.showFrameState(image_data, annotation_data, frame)
    
    def updateFrame(self, frame_number):
        if self.is_syncing_frame_controls:
            return
        if self.active_source is None:
            return

        frame = self.active_source.get_frame(frame_number)
        if frame is None:
            if self.active_source is self.image_folder_processor:
                self.addStatusMessage(f"所选图片文件夹中缺少第 {frame_number} 帧。", "red")
            return

        self.current_frame_number = frame_number
        self.setFrameControls(frame_number)

        source_name = self.active_source.video_file
        existing_image, existing_annotation = self.find_existing_frame(source_name, frame_number)
        if existing_image and existing_annotation:
            self.showFrameState(existing_image, existing_annotation, frame)
        else:
            temp_image_data = {
                "video_file": source_name or 'N/A',
                "frame_number": frame_number,
                "id": None
            }
            temp_annotation_data = {
                "bbox": [0, 0, 0, 0],
                "keypoints": [0] * (len(self.pose_config.keypoint_names) * 3)
            }
            self.showFrameState(temp_image_data, temp_annotation_data, frame)
    
    def saveAnnotations(self):
        if not self.output_dir:
            QMessageBox.warning(self, "提示", "请先点击“设置输出目录”选择保存位置！")
            return False

        if self.current_image_data is None or self.current_frame_bgr is None:
            QMessageBox.warning(self, "提示", "请先加载视频帧、图片文件夹或已有标注帧！")
            return False
        
        current_video = self.current_image_data.get("video_file")
        current_frame = self.current_image_data.get("frame_number")
        if current_video in (None, "N/A") or current_frame is None:
            QMessageBox.warning(self, "提示", "当前帧缺少来源元数据，无法保存。")
            return False
        
        existing_annotation = None
        existing_image = None
        existing_image, existing_annotation = self.find_existing_frame(current_video, current_frame)
        if existing_image and not existing_annotation:
            QMessageBox.warning(
                self,
                "提示",
                f"来源“{current_video}”的第 {current_frame} 帧存在图像记录但缺少对应的标注数据，请先检查修复标注文件后再保存。"
            )
            return False
                    
        if existing_annotation:
            reply = QMessageBox.question(self, '重复帧确认',
                                       f'来源“{current_video}”的第 {current_frame} 帧已存在标注。\n'
                                       '是否要覆盖更新该帧的标注？',
                                       QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            
            if reply == QMessageBox.Yes:
                # 使用当前画布关键点更新已有标注
                image_id = existing_image["id"]
                
                # 构建关键点列表
                keypoints = self.build_keypoints()
                
                # 计算边界框
                bbox = self.viewer.scene().calculate_bbox() or [0, 0, 0, 0]
                area = bbox[2] * bbox[3] if bbox else 0
                
                # 更新已有标注字段
                existing_annotation.update({
                    "keypoints": keypoints,
                    "num_keypoints": len(self.viewer.scene().keypoints),
                    "bbox": bbox,
                    "area": area
                })
                
                # 更新图像记录时间戳
                existing_image["date_captured"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                
                self.writeAnnotationsFile()

                self.setCurrentFrameState(existing_image, existing_annotation, self.current_frame_bgr)
                self.updateFrameDropdown()
                self.selectFrameDropdownByImageId(image_id)
                self.updateMetadataDisplay(existing_image, existing_annotation)
                
                QMessageBox.information(self, "保存成功", 
                                      f"第 {current_frame} 帧标注更新成功！")
                return existing_image
            else:
                return False
        
        # 保存全新帧标注
        if self.active_source is None:
            QMessageBox.warning(self, "提示", "保存新帧标注前，请先加载视频或图片文件夹。")
            return False

        frames_dir = os.path.join(self.output_dir, "frames")
        os.makedirs(frames_dir, exist_ok=True)
        
        # 生成下一个可用的图像 ID
        image_id = max([img.get("id", 0) for img in self.annotations.get("images", [])],
                       default=0) + 1
        
        # 导出当前帧图像
        filename = self.active_source.save_frame(current_frame, frames_dir, image_id)
        
        if filename:
            # 创建图像记录
            image_info = {
                "id": image_id,
                "file_name": filename,
                "video_file": current_video,
                "frame_number": current_frame,
                "width": self.active_source.frame_width,
                "height": self.active_source.frame_height,
                "fps": self.active_source.fps,
                "date_captured": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            
            # 构建关键点列表
            keypoints = self.build_keypoints()
            
            # 计算边界框
            bbox = self.viewer.scene().calculate_bbox() or [0, 0, 0, 0]
            area = bbox[2] * bbox[3] if bbox else 0
            
            # 创建标注记录
            annotation = {
                "id": self.next_annotation_id(),
                "image_id": image_id,
                "category_id": 1,
                "keypoints": keypoints,
                "num_keypoints": len(self.viewer.scene().keypoints),
                "bbox": bbox,
                "area": area,
                "iscrowd": 0,
                "segmentation": [],
                "score": 1.0
            }
            
            # 写入内存标注结构与文件
            self.annotations["images"].append(image_info)
            self.annotations["annotations"].append(annotation)
            self.current_image_data = image_info
            self.current_annotation_data = annotation
            
            self.writeAnnotationsFile()
            
            
            # 刷新下拉框与界面显示
            self.updateFrameDropdown()
            
            selected_index = self.selectFrameDropdownByImageId(image_id)
            if selected_index >= 0:
                self.loadSelectedFrame(selected_index)
    
        
            QMessageBox.information(self, "保存成功", 
                                  f"第 {current_frame} 帧标注保存成功！")
            
            return image_info
        else:
            QMessageBox.warning(self, "错误", "保存当前帧图像文件失败。")
            return False
            

    def resetSelectedKeypoint(self):
        current_item = self.keypoint_list.currentItem()
        if current_item:
            self.viewer.scene().reset_keypoint(current_item.data(Qt.UserRole))
        
    def resetCurrent(self):
        self.viewer.scene().keypoints.clear()
        self.viewer.scene().update_keypoint_visuals()
        for i in range(self.keypoint_list.count()):
            self.keypoint_list.item(i).setBackground(QColor(255, 255, 255))
            
    def closeEvent(self, event):
        self.video_processor.close()
        super().closeEvent(event)

if __name__ == '__main__':
    prefer_pyqt_qt_plugins()
    app = QApplication(sys.argv)
    translator = QTranslator()
    translations_path = QLibraryInfo.location(QLibraryInfo.TranslationsPath)
    if translator.load(QLocale(QLocale.Chinese, QLocale.China), "qtbase", "_", translations_path):
        app.installTranslator(translator)
    pose_config = PoseConfig()
    tool = IntegratedPoseTool(pose_config)
    tool.show()
    sys.exit(app.exec_())

from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import QStandardPaths, QTimer, Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from yl_video_assistant.licensing import LicenseError, LicenseManager
from yl_video_assistant.processor import FaceDetectionProcessor


class ActivationDialog(QDialog):
    def __init__(self, manager: LicenseManager, license_path: Path) -> None:
        super().__init__()
        self.setWindowTitle("YL 视频助手授权")
        self.setModal(True)
        self._manager = manager
        self._license_path = license_path
        self._status = QLabel("请选择由发行方签名的许可证文件。")
        select_button = QPushButton("导入许可证")
        select_button.clicked.connect(self.select_license)

        layout = QVBoxLayout()
        layout.addWidget(QLabel("启动软件需要有效的许可证文件。"))
        layout.addWidget(self._status)
        layout.addWidget(select_button)
        self.setLayout(layout)

    def select_license(self) -> None:
        selected_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择许可证文件",
            "",
            "YL 许可证 (*.json);;所有文件 (*)",
        )
        if not selected_path:
            return
        try:
            remaining = self._manager.activate(Path(selected_path))
            self._license_path.parent.mkdir(parents=True, exist_ok=True)
            self._license_path.write_bytes(Path(selected_path).read_bytes())
        except (LicenseError, OSError) as error:
            self._status.setText(str(error))
            return

        self._status.setText(
            "试用授权已激活。" if remaining is not None else "永久授权已激活。"
        )
        self.accept()


class MainWindow(QMainWindow):
    def __init__(self, license_manager: LicenseManager) -> None:
        super().__init__()
        self.setWindowTitle("YL 视频助手")
        self.resize(1000, 720)
        self._license_manager = license_manager

        self._capture: cv2.VideoCapture | None = None
        self._virtual_camera = None
        self._reference_image: np.ndarray | None = None
        self._processor = FaceDetectionProcessor()

        self._source = QComboBox()
        self._source.addItem("摄像头 0", userData=0)
        self._preview = QLabel("选择视频输入并点击“开始”")
        self._preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview.setMinimumSize(640, 360)
        self._preview.setStyleSheet("background: #17191c; color: #e6e6e6;")
        self._status = QLabel("就绪")
        self._reference_status = QLabel("尚未导入参考照片")
        self._reference_preview = QLabel("未选择")
        self._reference_preview.setFixedSize(112, 112)
        self._reference_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._reference_preview.setStyleSheet("background: #17191c; color: #e6e6e6;")

        self._start_button = QPushButton("开始")
        self._stop_button = QPushButton("停止")
        self._stop_button.setEnabled(False)
        self._open_video_button = QPushButton("选择视频文件")
        self._reference_button = QPushButton("导入参考照片")
        self._virtual_button = QPushButton("启动虚拟摄像头")

        self._start_button.clicked.connect(self.start_input)
        self._stop_button.clicked.connect(self.stop_input)
        self._open_video_button.clicked.connect(self.choose_video)
        self._reference_button.clicked.connect(self.choose_reference)
        self._virtual_button.clicked.connect(self.toggle_virtual_camera)

        controls = QHBoxLayout()
        controls.addWidget(self._source)
        controls.addWidget(self._open_video_button)
        controls.addWidget(self._start_button)
        controls.addWidget(self._stop_button)
        controls.addWidget(self._virtual_button)

        reference_controls = QHBoxLayout()
        reference_controls.addWidget(self._reference_preview)
        reference_controls.addWidget(self._reference_button)
        reference_controls.addWidget(self._reference_status, 1)

        layout = QVBoxLayout()
        layout.addLayout(controls)
        layout.addWidget(self._preview, 1)
        layout.addLayout(reference_controls)
        layout.addWidget(self._status)
        layout.addWidget(
            QLabel(
                "当前版本仅检测并标注画面中的人脸；不进行身份识别或人脸替换。"
                "参考照片只在本机预览。"
            )
        )

        root = QWidget()
        root.setLayout(layout)
        self.setCentralWidget(root)

        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self.read_frame)
        self._license_timer = QTimer(self)
        self._license_timer.setInterval(1000)
        self._license_timer.timeout.connect(self.check_license)
        if self._license_manager.remaining_seconds() is not None:
            self._license_timer.start()

    def check_license(self) -> None:
        try:
            remaining = self._license_manager.remaining_seconds()
        except LicenseError as error:
            self._license_timer.stop()
            self.stop_input()
            QMessageBox.information(self, "授权已到期", str(error))
            self.close()
            return
        if remaining is not None:
            self._status.setText(f"试用授权 · 剩余 {remaining} 秒")

    def choose_video(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择视频文件",
            "",
            "视频文件 (*.mp4 *.mkv *.avi *.mov);;所有文件 (*)",
        )
        if path:
            index = self._source.findData(path)
            if index < 0:
                self._source.addItem(Path(path).name, userData=path)
                index = self._source.count() - 1
            self._source.setCurrentIndex(index)

    def choose_reference(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择参考照片",
            "",
            "图片文件 (*.png *.jpg *.jpeg *.bmp);;所有文件 (*)",
        )
        if not path:
            return
        image = cv2.imread(path)
        if image is None:
            QMessageBox.warning(self, "无法读取图片", "所选文件不是可读取的图片。")
            return
        self._reference_image = image
        self._reference_status.setText(f"已载入：{Path(path).name}（仅本机预览）")
        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        height, width, channels = rgb.shape
        preview = QImage(
            rgb.data,
            width,
            height,
            channels * width,
            QImage.Format.Format_RGB888,
        ).copy()
        self._reference_preview.setPixmap(
            QPixmap.fromImage(preview).scaled(
                self._reference_preview.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def start_input(self) -> None:
        if self._capture is not None:
            return
        source = self._source.currentData()
        capture = cv2.VideoCapture(source)
        if not capture.isOpened():
            capture.release()
            QMessageBox.critical(self, "无法打开输入", f"无法打开视频输入：{source}")
            return
        self._capture = capture
        self._source.setEnabled(False)
        self._open_video_button.setEnabled(False)
        self._start_button.setEnabled(False)
        self._stop_button.setEnabled(True)
        self._timer.start()

    def stop_input(self) -> None:
        self._timer.stop()
        self._stop_virtual_camera()
        if self._capture is not None:
            self._capture.release()
            self._capture = None
        self._source.setEnabled(True)
        self._open_video_button.setEnabled(True)
        self._start_button.setEnabled(True)
        self._stop_button.setEnabled(False)
        self._status.setText("已停止")

    def read_frame(self) -> None:
        if self._capture is None:
            return
        ok, frame = self._capture.read()
        if not ok:
            self.stop_input()
            self._status.setText("输入已结束或读取失败")
            return

        try:
            result = self._processor.process(frame)
        except (RuntimeError, ValueError, cv2.error) as error:
            self.stop_input()
            QMessageBox.critical(self, "视频处理失败", str(error))
            return

        output = result.image
        self._show_frame(output)
        self._status.setText(f"运行中 · 检测到 {result.face_count} 张人脸")
        if self._virtual_camera is not None:
            try:
                self._virtual_camera.send(cv2.cvtColor(output, cv2.COLOR_BGR2RGB))
            except (OSError, RuntimeError, ValueError) as error:
                self._stop_virtual_camera()
                QMessageBox.critical(self, "虚拟摄像头输出失败", str(error))

    def _show_frame(self, frame: np.ndarray) -> None:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        height, width, channels = rgb.shape
        image = QImage(
            rgb.data,
            width,
            height,
            channels * width,
            QImage.Format.Format_RGB888,
        ).copy()
        pixmap = QPixmap.fromImage(image).scaled(
            self._preview.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._preview.setPixmap(pixmap)

    def toggle_virtual_camera(self) -> None:
        if self._virtual_camera is not None:
            self._stop_virtual_camera()
            return
        if self._capture is None:
            QMessageBox.information(self, "需要视频输入", "请先启动摄像头或视频文件。")
            return
        try:
            import pyvirtualcam

            width = int(self._capture.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(self._capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
            if width <= 0 or height <= 0:
                raise RuntimeError("无法获取视频输入分辨率。")
            self._virtual_camera = pyvirtualcam.Camera(
                width=width,
                height=height,
                fps=30,
                fmt=pyvirtualcam.PixelFormat.RGB,
            )
        except ImportError:
            QMessageBox.critical(
                self,
                "缺少可选依赖",
                '请安装虚拟摄像头依赖：python -m pip install -e ".[virtual-camera]"',
            )
            return
        except (OSError, RuntimeError, ValueError) as error:
            QMessageBox.critical(self, "无法启动虚拟摄像头", str(error))
            return
        self._virtual_button.setText("停止虚拟摄像头")
        self._status.setText(f"虚拟摄像头已启动：{self._virtual_camera.device}")

    def _stop_virtual_camera(self) -> None:
        if self._virtual_camera is not None:
            self._virtual_camera.close()
            self._virtual_camera = None
        self._virtual_button.setText("启动虚拟摄像头")

    def closeEvent(self, event) -> None:
        self._license_timer.stop()
        self.stop_input()
        self._stop_virtual_camera()
        event.accept()


def main() -> None:
    app = QApplication(sys.argv)
    app.setOrganizationName("YL")
    app.setApplicationName("YL 视频助手")
    app_data = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation))
    license_path = app_data / "license.json"
    manager = LicenseManager(app_data / "trial-state.json")
    activated = False
    try:
        if license_path.is_file():
            manager.activate(license_path)
            activated = True
    except LicenseError:
        activated = False
    if not activated:
        dialog = ActivationDialog(manager, license_path)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
    window = MainWindow(manager)
    window.show()
    sys.exit(app.exec())

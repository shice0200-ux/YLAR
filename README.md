# YL 视频助手

YL 视频助手是一个面向 OBS Studio 的本地视频处理原型。当前版本提供摄像头/视频文件预览、人脸检测、参考照片导入，以及可选的虚拟摄像头输出；OBS 可将虚拟摄像头作为视频采集源，用于预览、录制和推流。

> 当前版本**不执行人脸识别匹配或人脸替换/融合**。参考照片仅在本地载入并预览，不会上传或参与视频处理。后续接入模型前，必须先核实模型、权重和依赖的分发许可，并确保取得被处理人物的授权。

## 开发环境

- Python 3.10 或更高版本（建议使用 Python 3.11）
- Windows 10/11、Linux；macOS 可运行预览，但虚拟摄像头输出需单独配置
- OBS Studio（用于 OBS 接入）
- 可选：虚拟摄像头后端。Windows 可安装 OBS Studio 并启用其虚拟摄像头；Linux 通常需要 `v4l2loopback`
- Linux 桌面运行还需要系统图形库 `libGL.so.1`（Debian/Ubuntu 软件包通常为 `libgl1`）

云端开发环境通常没有可用摄像头和桌面会话。可以在其中编辑、运行测试和打包；实时摄像头、GPU 性能、虚拟摄像头与 OBS 连接须在目标桌面设备上验证。

## 安装与运行

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

python -m pip install -e ".[virtual-camera]"
python -m yl_video_assistant
```

如只需开发预览，不安装可选虚拟摄像头依赖：

```bash
python -m pip install -e .
python -m yl_video_assistant
```

## 使用

1. 选择“摄像头”或“视频文件”作为输入并启动。
2. 可导入一张参考照片用于界面预览。照片保留在本地，不会被传输。
3. 需要接入 OBS 时，点击“启动虚拟摄像头”。OBS 中添加“视频采集设备”，选择 YL 视频助手对应的虚拟摄像头设备。
4. 点击“停止”释放输入设备和虚拟摄像头。

虚拟摄像头依赖本机驱动/后端。若后端缺失，应用会显示具体错误；这不会影响普通预览。

## 项目结构

```text
src/yl_video_assistant/
├── __main__.py       # 桌面应用入口
├── app.py            # PySide6 界面和视频采集生命周期
└── processor.py      # 本地人脸检测处理器
tests/
└── test_processor.py
```

## 当前限制与后续部署阶段

1. 接入具有合适商业/再分发许可的检测、特征匹配及融合模型，并记录模型来源、版本、校验值与许可。
2. 增加模型适配层和逐帧性能测试；验证 CPU/GPU 推理、多人脸、遮挡、光照变化与输入中断。
3. 在 Windows 目标机验证虚拟摄像头到 OBS 的完整链路，再评估是否开发原生 OBS 插件。
4. 设计授权服务/许可证文件和本地验证策略。不要将固定密码、密码明文或密钥提交到仓库；本地试用计时不能单独作为抗篡改授权机制。
5. 添加安装包、签名、卸载流程、隐私说明及摄像头/照片数据处理说明。

## 开发检查

```bash
python -m pytest
python -m compileall src
```

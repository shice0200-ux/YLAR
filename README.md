# YL 视频助手

YL 视频助手是 Windows 10/11 x64 上的 OBS 视频输入辅助程序。支持摄像头/视频文件预览、人脸检测、参考照片本地处理，以及通过虚拟摄像头向 OBS 输出。

融合功能使用 MediaPipe 人脸关键点，将参考照片的面部纹理做几何贴合并以 OpenCV seamless cloning 融合。它**不是身份识别系统，也不保证照片与视频中的人是同一人**；只在视频帧恰好检测到一张脸时融合，多人脸画面不替换。融合开启期间，预览和虚拟摄像头输出的每帧都会带可见 “AI FACE COMPOSITE” 标识。

## 功能及限制

- 摄像头和视频文件输入、实时预览、人脸框标注。
- 导入一张包含单张人脸的参考照；用户须确认本人或已获明确授权。融合不上传图片，输入流也只在本机处理。
- 基于关键点的实验性单人脸融合；不含 InSwapper/InsightFace 人脸识别权重。高运动、侧脸、遮挡或照明差异下效果可能不自然，需在目标硬件实测。
- 虚拟摄像头输出为可选功能；需要兼容的虚拟摄像头后端。Windows 上需安装 OBS Studio 并启用其虚拟摄像头，然后在 OBS 添加对应的视频采集设备。
- 首次启动需要导入发行方签名的许可证文件。试用许可证首次激活后有效 3 分钟；永久许可证不设期限。
- 离线许可证只能验证签名和本机保存的试用状态，不能可靠抵抗用户修改系统时间、删除本地状态或修补程序。需要抗篡改、撤销及设备管理时，应部署在线授权服务。
- 未在本云端环境验证 Windows 摄像头、虚拟摄像头驱动或 OBS 的真实设备链路；需在目标 Windows 设备验收。
- 当前许可证公钥文件是开发用占位公钥，发行版必须使用发行方自己的密钥对重建。
- 随包的 MediaPipe Face Landmarker 模型来自 Google 官方 MediaPipe 模型资源，Apache-2.0；模型 SHA-256：`64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff`。ZIP 随附 `NOTICE.md` 和 `APACHE-2.0.txt`。

## Windows 开发运行

安装 Python 3.11 x64、Git 和 OBS Studio。PowerShell 中运行：

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,virtual-camera,build]"
python -m yl_video_assistant
```

若 PowerShell 阻止激活脚本，可直接使用 `.\.venv\Scripts\python.exe -m pip ...` 和 `.\.venv\Scripts\python.exe -m yl_video_assistant`。

## 发行方许可证密钥

每个发行方生成一套 Ed25519 密钥对。**私钥只由发行方离线保管，不要提交 Git、上传 Actions 或放入 ZIP。** 公钥可以交给 Windows 构建工作流。

```powershell
python -m yl_video_assistant.license_tool keygen `
  --private-key D:\YL-issuer-private.pem `
  --public-key D:\YL-issuer-public.pem
```

从 GitHub 仓库的 **Actions → CI → Run workflow** 启动 Windows 打包，并将 `YL-issuer-public.pem` 的完整 PEM 内容填入 `license_public_key`。下载工作流生成的 `YL-Video-Assistant-windows-x64.zip`。也可以在 Windows 本地构建：

```powershell
.\scripts\build_windows.ps1 -LicensePublicKeyPath D:\YL-issuer-public.pem
```

许可证由发行方在安全设备上签发；不要把私钥或私钥密码交给用户：

```powershell
yl-license-tool issue --private-key D:\YL-issuer-private.pem `
  --tier trial --output trial-license.json

yl-license-tool issue --private-key D:\YL-issuer-private.pem `
  --tier perpetual --output customer-license.json
```

ZIP 不包含发行方私钥，也不包含客户许可证。用户首次运行 EXE 时导入获得的 `.json` 许可证。试用激活状态保存在 Windows 用户应用数据目录；试用到期后程序会停止处理并退出。

## GitHub CI 与 Windows ZIP

- 每次 push / pull request：Ubuntu 和 Windows、Python 3.10–3.12 运行测试。
- push 到 `main`：Windows runner 自动生成一个仅用于构建验证的 ZIP（使用占位公钥，不能激活）。
- 手动运行 CI workflow：提供发行方公钥后生成正式授权版本的 onedir EXE 和 ZIP，Artifacts 保留 30 天。
- EXE 目录包含依赖文件、OpenCV 数据、Qt 运行时及使用说明；运行时不要只复制单个 EXE，须保留 ZIP 内整个目录。
- Windows 安装程序签名需要发行方代码签名证书；项目不包含证书或签名密钥。

## 开发检查

```powershell
python -m pytest
python -m compileall src tests
```

# YL 视频助手

YL 视频助手是 Windows 10/11 x64 上的 OBS 视频输入辅助程序。当前版本支持摄像头/视频文件预览、实时人脸检测与画面标记、参考照片本地预览，以及通过虚拟摄像头向 OBS 输出。

**当前版本只检测画面中的人脸，不进行身份识别或人脸替换/融合。** 参考照片不会上传，也不会参与视频处理。OBS 负责后续预览、录制和推流。

## 功能及限制

- 摄像头和视频文件输入、实时预览、人脸框标注。
- 虚拟摄像头输出为可选功能；需要兼容的虚拟摄像头后端。Windows 上需安装 OBS Studio 并启用其虚拟摄像头，然后在 OBS 添加对应的视频采集设备。
- 首次启动需要导入发行方签名的许可证文件。试用许可证首次激活后有效 3 分钟；永久许可证不设期限。
- 离线许可证只能验证签名和本机保存的试用状态，不能可靠抵抗用户修改系统时间、删除本地状态或修补程序。需要抗篡改、撤销及设备管理时，应部署在线授权服务。
- 未在本云端环境验证 Windows 摄像头、虚拟摄像头驱动或 OBS 的真实设备链路；需在目标 Windows 设备验收。
- 当前许可证公钥文件是开发用占位公钥，发行版必须使用发行方自己的密钥对重建。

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
- 手动运行 CI workflow：在 Windows runner 上构建 onedir EXE 和 ZIP，Artifacts 保留 30 天。
- EXE 目录包含依赖文件、OpenCV 数据、Qt 运行时及使用说明；运行时不要只复制单个 EXE，须保留 ZIP 内整个目录。
- Windows 安装程序签名需要发行方代码签名证书；项目不包含证书或签名密钥。

## 开发检查

```powershell
python -m pytest
python -m compileall src tests
```

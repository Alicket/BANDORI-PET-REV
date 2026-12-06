[原仓库：HELPMEEADICE / BANDORI-PET-REV](https://github.com/HELPMEEADICE/BANDORI-PET-REV)

# BandoriPet 定制版

这是 [HELPMEEADICE/BANDORI-PET-REV](https://github.com/HELPMEEADICE/BANDORI-PET-REV)
的个人 fork，用于维护视线控制、快捷键等本地定制功能。

当前维护分支：

- 仓库：[Alicket/BANDORI-PET-REV](https://github.com/Alicket/BANDORI-PET-REV)
- 分支：`feature/live2d-gaze-tuning`

> **免责声明：本项目仅供学习交流使用。角色模型、贴图、动作等资源的版权归原作者及版权方所有，请勿用于商业用途。**
>
> 上游项目说明见 [DISCLAIMER.md](DISCLAIMER.md)。

## 定制功能

### 1. 可配置的视线过渡阻尼

鼠标移动后，角色视线会在多个渲染帧中平滑过渡到目标位置。

设置位置：

```text
设置 → 角色行为 → Live2D 行为 → 视线过渡平滑
```

可配置范围：

- `0–500 ms`
- 代码默认值：`120 ms`
- `0 ms`：只使用项目原有的内建平滑
- 数值越大：视线启动、减速和转向越柔和

实现使用指数阻尼，不产生来回过冲。该设置同时作用于鼠标视线和角色对视。

配置键：

```json
"live2d_gaze_smoothing_ms": 120
```

### 2. 水平线上方的非线性视线修正

针对鼠标与角色视觉视线在垂直方向上的偏差，增加不对称的非线性修正：

- 水平线以上使用完整修正。
- 水平线以下只使用约 20% 的修正强度。
- 越接近画面上方，修正量增长越明显。
- 仅修改纵向视线，不改变横向。

设置位置：

```text
设置 → 角色行为 → Live2D 行为 → 视线上方偏差修正
```

可配置范围：

- `0–50%`
- 默认值：`15%`

归一化视线目标 `y` 的修正逻辑：

```text
y > 0:
    y' = y - gain × y^1.6

y < 0:
    y' = y + 0.2 × gain × |y|^1.6

gain = vertical_correction_percent / 100
```

配置键：

```json
"live2d_gaze_vertical_correction_percent": 15
```

如果某个角色或服装仍有少量固定偏差，可以继续提高修正值，或后续增加按角色保存的校准值。

### 3. 可编辑的 Live2D 显示快捷键

新增了一个全局快捷键，用于快速隐藏或显示 Live2D 形象。

默认快捷键：

```text
依次按下 F1、H
```

配置中显示为：

```text
F1, H
```

设置位置：

```text
设置 → 右侧设置栏 → Live2D 显示快捷键
```

功能说明：

- 输入框可录入一到两步按键。
- 支持单组合键，例如 `Ctrl+Alt+H`。
- 支持两步序列，例如 `F1, H`。
- 可点击“恢复默认”恢复 `F1, H`。
- 清空输入框可禁用快捷键。
- Windows 下全局生效，不需要先点击 BandoriPet 窗口。

该快捷键只切换：

```json
"hide_live2d_model": false
```

它不会停止桌宠进程，也不会影响聊天、定时提醒、TTS、ASR、插件、网络服务或其他后台功能。

配置键：

```json
"live2d_visibility_shortcut": "F1, H"
```

空字符串表示禁用：

```json
"live2d_visibility_shortcut": ""
```

### 4. 管理员启动入口

项目根目录包含：

```text
启动BandoriPet-管理员.cmd
```

桌面快捷方式：

```text
启动 BandoriPet（管理员）
```

双击后：

1. Windows 弹出 UAC 管理员授权。
2. 使用项目虚拟环境中的 `pythonw.exe` 启动 `main.py`。
3. 授权完成后不保留后台 CMD 窗口。
4. 如果同一目录的 BandoriPet 已在运行，不会重复启动。

推荐使用该入口启动。管理员启动后，系统托盘图标通常可以直接右键选择“退出”。

## 快速开始

### 环境要求

- 64 位 Python 3.10+
- Git
- Rust stable，建议 1.87+
- Windows：Visual Studio 2022 Build Tools，并安装“使用 C++ 的桌面开发”
- macOS：Apple Command Line Tools
- Linux：GCC/Clang、`pkg-config` 及发行版开发包
- Windows 使用 DirectX 12；Linux 使用 Vulkan；macOS 使用 Metal

检查命令：

```powershell
python --version
git --version
cargo --version
rustc --version
```

如果安装 Rust 后当前终端仍找不到 `cargo`，重新打开终端。

### 初始化仓库

```powershell
cd D:\_DSH\BPModified\BANDORI-PET-REV
git switch feature/live2d-gaze-tuning
git submodule update --init --recursive
git submodule status --recursive
```

### 准备模型

模型不包含在 Git 仓库中，必须放在项目根目录的 `models/`。

推荐 `.zst` 格式：

```text
BANDORI-PET-REV/
└── models/
    ├── kasumi.zst
    ├── yukina.zst
    ├── anon.zst
    └── ...
```

传统 7z 包则为：

```text
BANDORI-PET-REV/
└── models/
    └── kasumi/
        └── live_default/
            ├── model.json
            └── ...
```

不要把模型放成 `models/models/`。

模型下载：

- [ModelScope models.zip](https://modelscope.cn/datasets/HELPMEEADICE/BanG-Dream-Live2D/resolve/master/models.zip)
- [ModelScope models.7z](https://modelscope.cn/datasets/HELPMEEADICE/BanG-Dream-Live2D/resolve/master/models.7z)

### 创建虚拟环境

Windows PowerShell：

```powershell
python -m venv venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Linux：

```bash
python3 -m venv venv
source venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

macOS 源码运行可执行：

```bash
python3 -m venv venv
source venv/bin/activate
bash installer/macos/install_source_dependencies.sh
```

### 构建原生组件

Windows PowerShell 和 Linux：

```powershell
cargo build --release --manifest-path native/pet_backend/Cargo.toml -p bandori-pet-native -p pet-assets --locked
python tools/build_ipc.py
python tools/build_db.py
python tools/build_audio.py
```

构建产物：

- `bandori-pet-native`：Rust/Neocari 桌宠渲染进程
- `pet-assets`：读取 `.zst` 模型归档
- `_pet_ipc`：主程序与桌宠通信
- `_pet_db`：SQLite 数据层
- `_pet_audio`：TTS 播放与口型同步

### 启动

推荐双击桌面上的：

```text
启动 BandoriPet（管理员）
```

或执行：

```powershell
.\启动BandoriPet-管理员.cmd
```

调试时也可以直接运行：

```powershell
python main.py
```

直接运行可能不会显示可供右键退出的系统托盘图标，因此日常使用推荐管理员启动入口。

## 主要配置项

| 配置键 | 默认值 | 作用 |
|---|---:|---|
| `live2d_gaze_smoothing_ms` | `120` | 额外的视线阻尼，`0–500 ms` |
| `live2d_gaze_vertical_correction_percent` | `15` | 水平线上方的非线性竖直修正，`0–50%` |
| `live2d_visibility_shortcut` | `"F1, H"` | L2D 显示/隐藏快捷键，空字符串表示禁用 |
| `hide_live2d_model` | `false` | 是否隐藏 Live2D 形象，不影响后台服务 |

这些值保存在项目根目录的 `config.json`。代码中的默认值可能与当前本地配置不同。

## 项目结构

| 目录 | 作用 |
|---|---|
| `main.py` | 主程序、托盘、进程协调、快捷键和配置热更新 |
| `chat_process.py` | 聊天窗口与 LLM 交互 |
| `settings_process.py` | 设置窗口进程 |
| `pet_process.py` | 兼容启动入口，实际运行 Rust 桌宠 |
| `native/pet_backend/` | Rust + Neocari/wgpu 桌宠后端 |
| `bandori_core/` | 配置、IPC、全局快捷键和通用服务 |
| `bandori_models/` | 模型发现、归档读取和服装管理 |
| `bandori_live2d/` | Live2D 参数、动作和显示质量 |
| `bandori_llm/` | LLM 请求、流式响应和工具调用 |
| `bandori_audio/` | TTS、ASR、音频播放和口型同步 |
| `plugin_system/` | Managed/Native 插件系统 |
| `settings_window/` | 设置 GUI |
| `models/` | 本地模型资源，已加入 `.gitignore` |

## 从上游更新

当前 `origin` 指向个人 fork。首次同步上游时添加：

```powershell
git remote add upstream https://github.com/HELPMEEADICE/BANDORI-PET-REV.git
```

更新流程：

```powershell
git fetch upstream --tags --prune

git switch main
git merge --ff-only upstream/main

git switch feature/live2d-gaze-tuning
git rebase main
```

解决冲突后：

```powershell
git add <冲突文件>
git rebase --continue
```

更新完成后重新构建：

```powershell
cargo build --release --manifest-path native/pet_backend/Cargo.toml -p bandori-pet-native -p pet-assets --locked
python tools/build_ipc.py
python tools/build_db.py
python tools/build_audio.py
```

由于定制分支包含本地提交，上游项目自带的一键 `git pull --ff-only` 更新不可直接使用，应手动执行上述 fetch/rebase。

## 验证

Rust：

```powershell
cargo test --manifest-path native/pet_backend/Cargo.toml -p pet-behavior -p pet-config --locked
```

Python：

```powershell
python -m pip install -r requirements-dev.txt
$env:QT_QPA_PLATFORM = "offscreen"
python -m pytest tests -q
```

GUI 与原生渲染快速验证：

```powershell
python tools/smoke_native_backend.py --character kasumi --model models/kasumi.zst::live_default/model.json
```

## 许可

项目代码基于 [GPLv3](LICENSE) 开源。

定制源码仍需遵守原仓库及其第三方组件的许可。角色模型与相关资源版权归原版权方及模型作者所有。

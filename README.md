# Tuanzi Guide · 团子带路

Shenzhen hackathon branch based on **Tuanzi Desk Pet 2.8.12** (branch `guide-0.4-2812`). [Run the demo, connect a model or build the Mac app](GUIDE.md).

团子可以识别窗口里的文字，帮你找按钮。试试打乱茶单，输入「大杯珍珠奶茶，无糖，少冰」，看看团子能不能跳到正确的位置。体验菜单不会真的下单。

Run `./build_guide.sh` to build this edition. The original project’s README follows.

---

# 团子桌宠（Tuanzi Desk Pet）· macOS 版

<img src="assets/icon_1024.png" alt="团子" width="140" align="right">

一只住在你 Mac 桌面上的猫猫桌宠。团子会饿、会困、会委屈，会自己在屏幕上溜达；你可以喂它、摸它、逗它，和它聊天（接 DeepSeek API）、找它心理辅导，还能局域网串门、跨城市拜访朋友的团子。

[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

当前版本：**v1.11.0**

## ⬇️ 直接下载（免编译）

打包好的 App 在 [GitHub Releases](https://github.com/davidchen312/tuanzi-desk-pet/releases/latest) 下载，双击 dmg 拖进 Applications 即可。

> 发布的 dmg 为 Apple Silicon（M 系列）版本 + 临时签名；首次打开如提示「无法验证开发者」，右键 → 打开即可。Intel Mac 请用下方源码运行或云端构建。

## 🪟 Windows 版

Windows 版（`pet.py` + MSIX/MSI 安装包 + 证书安装说明）在另一个仓库：
**[davidchen312/tuanzi-desktop-pet](https://github.com/davidchen312/tuanzi-desktop-pet)**
——支持 Windows 10/11 x64，提供 MSIX 一键安装、MSI 与绿色版三种方式。

## ✨ 功能特性

- **桌面宠物**：PIL 逐帧合成画面 + PyQt6 透明无边框窗口，支持 Retina 与多显示器，透明区域点击穿透
- **养成系统**：饱食度随时间下降，饿了整只猫变红；心情会随饱食度和互动切换（开心/平静/委屈/饿慌/困困）
- **互动**：点击弹跳（果冻挤压动效）、按住摸摸（爱心+呼噜）、拖拽移动/甩飞、喂食、逗一逗、每日签到领小鱼干
- **AI 聊天**：接 DeepSeek Chat Completions（OpenAI 兼容），按角色人设回复，头顶冒气泡；支持联网搜索、学习模式（讲题/出题）、社交模式（人情小军师）
- **菜单面板（v1.9）**：右键不再弹长菜单，改为打开菜单面板；皮肤预览按真实上色渲染，所见即所得
- **完全权限模式（v1.8）**：团子变身「电脑小助手」，可以用本地工具开 App、列目录、读文件（白名单 + 仅限你的用户目录，操作全程可见）
- **重叠模式（v1.9.3）**：可选两个聊天模式一起生效（如学习 + 联网搜索），气泡变紫色
- **本地模式（v2.0）**：接本机 Ollama，免 API Key、不联网、隐私最好，聊天气泡淡青色
- **心理辅导**：共情倾听者模式，五步结构 + 九种练习 + 情绪打分，倾诉自动记入本地心情日记，每周出心情报告
- **一百一十八种皮肤 + 改名**：含春节红、圣诞绿、万圣橙等十款节日限定毛色，森林绿、牛仔蓝等自然系，以及午夜蓝、琥珀、湖蓝等十五款新毛色，另扩展奶咖、薰衣草、海盐蓝、蓝莓、芋泥波波、牛油果、石榴红、珍珠粉、孔雀蓝、南瓜色、藏鸦蓝、桃夭粉、素瓷青等 58 款去重复色，叫什么都由你决定
- **表情包导出（v1.10.0）**：一键把当前状态存成带白边和台词的 PNG 表情包，发群里、发微博都方便
- **主动开口（v1.10.0）**：不用点它也会主动说话——早安问候、久坐催动、周五夜里的关心；睡觉和专注时不会打扰你
- **自制皮肤（v1.10.0）**：把任意图片导入就能变成团子的新皮肤，跨重启保留
- **月度陪伴报告（v1.10.0）**：一个月的陪伴数据画成一张可分享的卡片（对话次数、心情分、摸摸头次数…）
- **房间小游戏（v1.10.0）**：和暗号房间里的好友实时联机，玩赛跑或接鱼干，30 秒一局
- **伙伴（v1.11.0）**：召唤多只指定皮肤的团子一起玩——在「伙伴」页挑个皮肤就能叫出来，最多同时 8 只，每只伙伴有独立存档、独立名字（薄荷→小荷）、独立的小情绪，还能「一起玩」让它们和主团子同步起跳；右上角随时让它们回家
- **番茄钟 / 喝水提醒**：专注时团子不叫饿，完成后奖励小鱼干；白天定时提醒喝水
- **串门**：局域网自动发现邻居；用暗号跨城市拜访好友（可选 paho-mqtt）
- **礼物**：给团子画一幅画，本地识别形状并收进礼物舱
- **夜间打盹 / 省电**：23:00–08:00 自动入睡，慢呼吸、不叫饿
- **陪伴档案**：相遇天数、喂食/抚摸/逗玩次数、连续陪伴天数自动存档

## 🚀 快速开始（源码运行）

需要 macOS 与 Python 3.9+。

```bash
pip install pillow PyQt6 certifi
pip install paho-mqtt   # 可选：跨城市串门需要

python3 pet_mac.py               # 正常启动
python3 pet_mac.py --reset       # 重置饱食度（保留陪伴档案）
python3 pet_mac.py --quiet       # 本次启动静音
python3 pet_mac.py --selftest    # 渲染自检（不弹窗，输出测试图）
python3 pet_mac.py --uitest      # 界面自检（自动截图后退出）
```

## 📦 打包成 .app / .dmg

本机打包（macOS）：

```bash
bash build_mac.sh
```

脚本会自动完成：创建虚拟环境 → 生成 .icns 图标 → PyInstaller 打包 → codesign 签名 → 生成 DMG。默认使用临时签名（ad-hoc，免费），自己用没问题。

- 用开发者证书签名：`SIGN_IDENTITY="Developer ID Application: 你的名字 (TEAMID)" bash build_mac.sh`
- 公证：先 `xcrun notarytool store-credentials` 配好 `NOTARY_PROFILE`，再 `NOTARY_PROFILE=xxx SIGN_IDENTITY="..." bash build_mac.sh`
- 没有 Mac？仓库的 [云端构建工作流](.github/workflows/build-macos.yml) 用 GitHub Actions 的 macOS 构建机打包，在 Actions 页手动点 Run workflow 即可下载产物

详细说明见 [macOS打包说明.md](macOS打包说明.md)。

## 🤖 AI 聊天配置

1. 到 [platform.deepseek.com](https://platform.deepseek.com) 申请一个 API Key
2. 启动团子，右键（或点菜单栏猫爪）→ **聊天（AI）** → 设置里填入 Key 和模型
3. Key 只保存在本机 `~/Library/Application Support/DeskCatPet/ai.json`，不会上传任何服务器

### 本地模式（免 Key、不联网）

不想申请 Key、也不想联网？用本机 Ollama 跑本地模型即可：

1. 安装 Ollama：https://ollama.com/download （或用 `brew install ollama`）
2. 终端运行 `ollama serve`，再下载一个模型，例如 `ollama pull qwen2.5:0.5b`
3. 团子右键（或菜单栏猫爪）→ **本地模式（Ollama·免Key）**，气泡变淡青色即可聊天
4. 默认地址 `http://127.0.0.1:11434/v1`、模型 `qwen2.5:0.5b`；如需更换，在设置里的「本地模型地址 / 本地模型名」修改

> 本地模式完全在电脑上运行，聊天内容不离开本机；首次下载模型需要联网，之后可离线使用。

> 提示：如果气泡报 `certificate verify failed`，是这台 Mac 的 Python 没装 CA 根证书，运行
> `/Applications/Python 3.15/Install Certificates.command`（目录随 Python 版本变化）即可。

## 🔒 数据与隐私

- 所有数据（饱食度、心情、日记、笔记、AI 配置、小账本）都存本地：`~/Library/Application Support/DeskCatPet/`
- 除你主动开启的功能（联网 AI 聊天、串门）外，不进行任何网络通信；本地模式（Ollama）完全离线

## 📁 目录结构

```
.
├── pet_mac.py               # 主程序（PIL 渲染 + PyQt6 窗口 + 全部玩法）
├── pet_gift.py              # 礼物模块（画板 / 形状识别 / 礼物舱）
├── pet_net.py               # 串门模块（局域网发现 + MQTT 暗号房间）
├── build_mac.sh             # 一键打包 + 签名 + DMG 脚本
├── entitlements.plist       # PyInstaller 打包所需的签名授权
├── assets/                  # cat.png 皮肤图、icon_1024.png 图标
├── tools/make_mac_icon.py   # 图标生成工具
├── .github/workflows/       # GitHub Actions 云端构建
├── macOS打包说明.md          # 打包与签名详细文档
└── LICENSE                  # Apache-2.0
```

## 📄 许可证

[Apache License 2.0](LICENSE) © 2026 Tuanzi Desk Pet Authors

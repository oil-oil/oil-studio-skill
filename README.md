<p align="center">
  <img src="./assets/readme/hero.en.png" width="100%" alt="oil-studio: ask your agent once, and it uses Oil Studio to cut retakes, pauses, and slips from a screen recording, then leaves the changes for you to apply in the app">
</p>

<p align="center"><b>English</b> · <a href="#简体中文">简体中文</a></p>

# Oil Studio Agent Skill

Oil Studio is a native auto-zoom screen recorder and editor. With your permission, Claude Code or Codex can use the [Oil Studio CLI](https://studio.oiloil.org/en/docs/ai-agent-cli/) to record a window, cut retakes and pauses from the transcript, and export a demo. You review cuts and zooms by default. Caption corrections and chapters apply immediately and can be undone.

**Offline transcription and privacy.** After the first model download, Whisper transcribes audio on your computer. You can [blur or pixelate sensitive areas](https://studio.oiloil.org/en/docs/privacy-redaction-and-overlays/) before sharing a video. Cloud transcription sends audio to your chosen provider. What your AI agent sends to its model service depends on your configuration.

**Platforms and licensing.** [Oil Studio](https://studio.oiloil.org/en/) supports macOS 15+ on Apple silicon and [Windows 11 x64 Beta](https://studio.oiloil.org/en/auto-zoom-screen-recorder-windows/). A [$39 one-time website purchase](https://studio.oiloil.org/en/pricing/) covers two devices across Mac and Windows. Both use the same `.oilstudio` projects. Recording and editing are free. Export requires activation.

Screen Studio is macOS-only and sold by subscription; Oil Studio opens existing `.screenstudio` projects read-only (in the app or with `oilstudio import <path>`). Footage, cursor paths, clicks and zooms carry over, but privacy masks, background music and click effects do not ([comparison](https://studio.oiloil.org/en/compare/screen-studio-alternative/)).

> **中文简介：** 让 Claude Code、Codex 等 AI Agent 调用支持 **macOS（Apple 芯片）与 Windows 11（x64 Beta）** 的跨平台原生录屏与剪辑工具 [Oil Studio](https://studio.oiloil.org)（[Windows 专题页](https://studio.oiloil.org/auto-zoom-screen-recorder-windows/)）自动录制应用演示、按文字稿精剪重说与口误、收紧停顿、校对并翻译字幕、生成章节与 AI 配音，并导出 60 fps 成片。官网版 ¥199 一次买断，可激活 2 台设备（Mac 与 Windows 互通，共用 `.oilstudio` 工程格式）。详见下方[简体中文说明](#简体中文)。

## Try it

Once it’s installed, say this to Claude Code or Codex:

```text
Use oil-studio to cut the retakes and pauses from this recording
```

```text
Use oil-studio to record a walkthrough of this webpage and export it
```

```text
Proofread this project’s captions, translate them into English, and export an SRT file
```

## What it can do

[Skill 0.17.1](oil-studio/en/SKILL.en.md) requires Oil Studio 0.3.74 on Mac or 0.3.74-beta.1 on Windows. Ask for 3D tilt, a loupe or a spotlight. The Agent can also guide you through portrait layouts, recording B-roll and moving imported clips between tracks. Bold and 25° tilt require a later client release.

- **Voice-over editing:** remove retakes, slips, abandoned sentences, and extra pauses.
- **Captions & AI narration:** generate captions, fix misheard words, names, capitalization, and line breaks, translate them into English, synthesize AI voice-over narration aligned to captions, and add chapter progress to longer videos.
- **Demo recording:** the agent operates an app or webpage while Oil Studio records only the window you choose.
- **Idle time:** remove the waits between actions.
- **Zooms and chapters:** zoom in on what’s being explained, and divide the video into chapters.
- **Export:** MP4 or GIF videos, or SRT subtitle files.

## Use cases

Short guides with links to the full pages on the Oil Studio website ([all guides](docs/use-cases.md)):

- [Auto-zoom screen recording on Mac and Windows](docs/use-cases.md#auto-zoom-screen-recording-on-mac-and-windows)
- [Switching from Screen Studio](docs/use-cases.md#switching-from-screen-studio)
- [Recording YouTube tutorials](docs/use-cases.md#recording-youtube-tutorials)
- [Letting an AI agent record and edit](docs/use-cases.md#letting-an-ai-agent-record-and-edit)

## How it works

1. The agent reads the project’s transcript, audio, and frames through the `oilstudio` command-line tool. It never reads or writes project files directly.
2. It writes the cuts, caption edits, and zooms as a **proposal**, which Oil Studio validates before accepting.
3. Review and apply editing and zoom proposals in the app. Caption corrections and chapters apply immediately. Every applied change can be undone with ⌘Z (Ctrl+Z on Windows).

## Get started

**Requirements:** macOS (Apple silicon, macOS 15 or later) or Windows 11 (64-bit x64 Beta; Windows 10 and Windows ARM64 are not supported yet), and Oil Studio ([website](https://studio.oiloil.org/en/) · [macOS download](https://download.oiloil.org/studio/OilStudio.dmg) · [Windows Beta download](https://download.oiloil.org/studio/OilStudio-Windows-x64-setup.exe) · `brew install --cask oil-oil/tap/oil-studio`) at or above `metadata.minAppVersion` in [SKILL.en.md](oil-studio/en/SKILL.en.md).

**Recommended: install from the app (macOS website edition & Windows).** In Oil Studio, open Settings › AI Agent and click Install. The app installs the Skill and the `oilstudio` command-line tool (on Windows, to `%USERPROFILE%\.local\bin\oilstudio.exe`), and keeps both up to date with the app.

**Mac App Store edition:** run `curl -fsSL https://studio.oiloil.org/agent/install.sh | sh`. It installs the command-line tool and Skill that match your Oil Studio version. Run it again after Oil Studio updates. See [studio.oiloil.org/en/agent](https://studio.oiloil.org/en/agent/).

**Or install with the Skills CLI (`skills.sh`):**

```sh
npx skills add oil-oil/oil-studio-skill
```

**Or install from GitHub.** Clone the repository and link `oil-studio/` into your agents’ Skill folders (existing entries with the same name are left in place):

```sh
git clone https://github.com/oil-oil/oil-studio-skill.git
cd oil-studio-skill
for skill_parent in "$HOME/.agents/skills" "$HOME/.claude/skills" "$HOME/.codex/skills"; do
  mkdir -p "$skill_parent"
  [ -e "$skill_parent/oil-studio" ] || [ -L "$skill_parent/oil-studio" ] ||
    ln -s "$PWD/oil-studio" "$skill_parent/oil-studio"
done
```

Run `git pull --ff-only` in the cloned folder to update. The `oilstudio` command-line tool still comes from the app: click Install once in Settings › AI Agent, and the app lists your manual copy as External Installation and leaves it in place.

**Check it:** run `oilstudio status`. If you see `app.version`, the command-line tool is ready.

<details>
<summary>Optional dependencies: web playbooks, batch auditing, and filler-word checks</summary>

- Python 3 (`python3` on macOS, `py -3` on Windows): filler-word coverage check, web playbooks (`record_playbook.py`), multi-shot pipelines (`batch_record.py`), and layered auditing (`audit_project.py`).
- Node.js (22+ for `cdp` host and Windows managed stage windows): web playbook browser bridge.
- Default `stage-window` host: Xcode Command Line Tools (`swiftc`) on macOS, or Microsoft Edge / Google Chrome on Windows (launched as a managed `--app` CDP window).
- Pillow or `ffmpeg` (optional): tiles transition contact strips in `audit_project.py` (falls back to individual PNG frames when absent).

Editing, captions, presets, auditing, and export via `oilstudio` work without them. See [Web playbooks](oil-studio/en/references/recording.md#web-playbooks).

</details>

## Data and privacy

- The agent works with projects only through `oilstudio`. Projects from other recording apps are imported read-only; the originals are never changed.
- On-device transcription doesn’t upload audio. If you choose Alibaba Cloud Bailian, the project’s audio is uploaded to the region you select.
- API keys are set only in the app. The Skill never receives, stores, or displays them.
- Recording needs your permission (macOS Screen Recording / Accessibility, or the in-app Agent recording consent prompt on Windows); the agent can’t grant it for you.

For more detail, see [Data, permissions, and boundaries](oil-studio/README.md#data-permissions-and-boundaries).

## Versions and compatibility

The Skill version is `metadata.version` in the SKILL file, and the minimum app version is `metadata.minAppVersion`. Both language entries always match.

Before each task, the agent reports its Skill version to `oilstudio status` and follows the compatibility result to update the Skill or app. App-managed Skills update with the app; start a new agent session to load the update.

The agent follows the [English](oil-studio/en/SKILL.en.md) or [Chinese](oil-studio/SKILL.md) instructions based on your conversation language. Both handle Chinese and English voice-overs.

## Development

```sh
python3 -B -m unittest discover -s tests
```

Any change under `oil-studio/` requires a version bump in both `oil-studio/SKILL.md` and `oil-studio/en/SKILL.en.md`. Then run `python3 -B tests/test_skill_version.py --update` to refresh the version record.

## License

The Skill is open source under the [MIT License](LICENSE). The Oil Studio app is proprietary, paid software and isn’t covered by this license.

---

<a id="简体中文"></a>

# 简体中文

<p align="center">
  <img src="./assets/readme/hero.png" width="100%" alt="oil-studio：对 Agent 说一句话，它用 Oil Studio 删掉录屏里的重说、停顿和口误，交给你在 App 里应用">
</p>

授权后，Claude Code 或 Codex 可以通过 [Oil Studio 命令行](https://studio.oiloil.org/docs/ai-agent-cli/)录制应用窗口，按文字稿剪掉重说和停顿，再导出演示视频。剪辑和缩放方案默认由你确认，字幕校对和章节修改直接生效，可以撤销。

首次下载模型后，Whisper 可以在本机离线转录。分享视频前，你可以[给敏感区域加模糊或马赛克](https://studio.oiloil.org/docs/privacy-redaction-and-overlays/)。云端转录会把音频发给所选服务。AI Agent 是否将内容发给模型服务，取决于你的配置。

[Oil Studio](https://studio.oiloil.org/) 支持 macOS 15 及以上版本（Apple 芯片）和 [Windows 11 x64 公测版](https://studio.oiloil.org/auto-zoom-screen-recorder-windows/)。[官网版 ¥199 一次买断](https://studio.oiloil.org/pricing/)，可激活两台设备，Mac 和 Windows 互通，共用 `.oilstudio` 工程格式。录制和剪辑免费，导出需要激活。

Screen Studio 只支持 macOS、采用订阅制；Oil Studio 可以只读打开已有的 `.screenstudio` 工程（在应用里打开，或运行 `oilstudio import <路径>`），原片、光标轨迹、点击和缩放会迁移过来，隐私遮罩、背景音乐和点击特效不会迁移（[对比页](https://studio.oiloil.org/compare/screen-studio-alternative/)）。

## 试一句

装好之后，在 Claude Code 或 Codex 里直接说：

```text
用 oil-studio 剪掉这个录屏里的重说和停顿
```

```text
用 oil-studio 录一段这个网页的操作演示并导出
```

```text
校对这个工程的字幕，再生成英文字幕并导出 SRT
```

## 能做什么

[Skill 0.17.1](oil-studio/SKILL.md) 最低要求 Mac 客户端 0.3.74 或 Windows 客户端 0.3.74-beta.1。可以让 Agent 添加 3D 倾斜、放大镜和聚光灯，也可以跟随指引在编辑器里调整人像布局、录一段替换画面或跨轨移动导入的视频。强倾斜和 25° 上限需等后续客户端发布。

- **精剪口播**：删重说、口误、说到一半放弃的话和多余的停顿。
- **字幕与 AI 配音**：生成字幕，校对错词、专有名词、大小写和断行，翻译成英文，按字幕时间轴合成 AI 配音；长视频可顺便生成章节进度。
- **录制演示**：Agent 操作应用或网页，Oil Studio 只录你指定的那个窗口。
- **删空档**：去掉操作之间没有内容的等待。
- **缩放与章节**：推近正在讲解的细节，按内容划分章节。
- **导出**：MP4 / GIF 成片，或 SRT 字幕文件。

## 使用场景

几篇简短说明，附官网详细页面链接（[全部场景](docs/use-cases.zh.md)）：

- [Mac 与 Windows 自动缩放录屏](docs/use-cases.zh.md#mac-与-windows-自动缩放录屏)
- [从 Screen Studio 换过来](docs/use-cases.zh.md#从-screen-studio-换过来)
- [录 YouTube / B 站教程](docs/use-cases.zh.md#录-youtube--b-站教程)
- [让 AI Agent 帮你录和剪](docs/use-cases.zh.md#让-ai-agent-帮你录和剪)

## 开始使用

**需要：** macOS（Apple 芯片，macOS 15 及以上）或 Windows 11（64 位 x64 Beta 版，暂不支持 Windows 10 与 ARM64），以及 Oil Studio（[官网](https://studio.oiloil.org) · [macOS 下载](https://download.oiloil.org/studio/OilStudio.dmg) · [Windows Beta 下载](https://download.oiloil.org/studio/OilStudio-Windows-x64-setup.exe)），版本不低于 [SKILL.md](oil-studio/SKILL.md) 中的 `metadata.minAppVersion`。

**推荐：由 App 安装（macOS 官网版与 Windows 版）。** 打开 Oil Studio「设置 › AI Agent」，点“安装”。App 会安装 Skill 和命令行 `oilstudio`（Windows 安装到 `%USERPROFILE%\.local\bin\oilstudio.exe`），并随 App 一起更新。

**Mac App Store 版：** 运行 `curl -fsSL https://studio.oiloil.org/agent/install.sh | sh`，安装与 Oil Studio 同版本的命令行和 Skill；Oil Studio 更新后再运行一次。说明见 [studio.oiloil.org/agent](https://studio.oiloil.org/agent/)。

**或者用 Skills CLI 安装：**

```sh
npx skills add oil-oil/oil-studio-skill
```

**或者从 GitHub 克隆安装：**

```sh
git clone https://github.com/oil-oil/oil-studio-skill.git
cd oil-studio-skill
for skill_parent in "$HOME/.agents/skills" "$HOME/.claude/skills" "$HOME/.codex/skills"; do
  mkdir -p "$skill_parent"
  [ -e "$skill_parent/oil-studio" ] || [ -L "$skill_parent/oil-studio" ] ||
    ln -s "$PWD/oil-studio" "$skill_parent/oil-studio"
done
```

更多说明见[数据、权限与边界](oil-studio/README.md#数据权限与边界)。

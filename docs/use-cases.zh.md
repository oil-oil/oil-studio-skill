# Oil Studio 使用场景

<p><a href="use-cases.md">English</a> · <b>简体中文</b></p>

下面是 Oil Studio 最常见的四种用法：能做什么、不能做什么、去哪里看详细说明。内容核对于 2026 年 12 月 15 日。

**基本信息：** Oil Studio 是原生录屏与剪辑软件，支持 macOS 15+（Apple 芯片）和 Windows 11 x64（Beta 公测版，不支持 Windows 10 和 ARM64）。一次买断，¥199 / $39，每份授权可激活 2 台设备，Mac 与 Windows 互通。录制和剪辑免费，导出前需要激活授权。Mac 与 Windows 共用 `.oilstudio` 工程格式。

- [Mac 与 Windows 自动缩放录屏](#mac-与-windows-自动缩放录屏)
- [从 Screen Studio 换过来](#从-screen-studio-换过来)
- [录 YouTube / B 站教程](#录-youtube--b-站教程)
- [让 AI Agent 帮你录和剪](#让-ai-agent-帮你录和剪)

## Mac 与 Windows 自动缩放录屏

Oil Studio 录下屏幕、光标和点击，再在操作发生的位置自动推近。光标会重绘成平滑轨迹并带动态模糊，不用手动打关键帧也很好看。每一处缩放都能在时间轴上调整或删掉，最后导出 60 fps 的 MP4 或 GIF。

同一个工程两个平台都能打开：在 Windows 上录、在 Mac 上剪，反过来也行。

详细说明：[Mac 自动缩放录屏](https://studio.oiloil.org/auto-zoom-screen-recorder-mac/) · [Windows 11 自动缩放录屏](https://studio.oiloil.org/auto-zoom-screen-recorder-windows/)

## 从 Screen Studio 换过来

Screen Studio 只支持 macOS，采用订阅制。Oil Studio 支持 Mac 和 Windows 11，一次买断。

已有的 Screen Studio 工程可以直接只读打开：在应用里打开 `.screenstudio` 工程，或运行 `oilstudio import <路径>`。原片、光标轨迹、点击和缩放会迁移过来，隐私遮罩、背景音乐和点击特效不会迁移，原工程不会被改动。

Screen Studio 也有 Oil Studio 目前没有的东西，比如通过 USB 录 iPhone/iPad、分享链接、支持 Intel Mac 和较旧的 macOS。对比页把两边都列出来了。

详细说明：[Screen Studio 替代对比](https://studio.oiloil.org/compare/screen-studio-alternative/) · [工程导入与架构说明](https://studio.oiloil.org/docs/project-import-and-architecture/)

## 录 YouTube / B 站教程

在 Oil Studio 里做一期教程，一般是这样：

1. 录屏同时录声音，需要的话也录摄像头。
2. 按文字稿剪：删掉文字，就删掉了对应的重说、口误和长停顿。
3. 校对字幕，需要的话翻译成英文，长视频加上章节。
4. 导出 60 fps MP4；如果字幕要单独上传，再导出一份 SRT。

装上这个 Skill 后，第 2、3 步可以交给 Claude Code 或 Codex：Agent 给出剪辑方案，你在 App 里确认后再应用。

详细说明：[YouTube 教程录屏](https://studio.oiloil.org/screen-recorder-for-youtube/)

## 让 AI Agent 帮你录和剪

这个仓库就是 Agent Skill。它让 Claude Code、Codex 等 Agent 通过命令行工具 `oilstudio` 操作 Oil Studio：

- Agent 操作应用或网页，Oil Studio 只录你指定的窗口。
- 删掉口播里的重说、口误和停顿。
- 校对和翻译字幕，加章节、缩放和 AI 配音。
- 导出 MP4、GIF 或 SRT。

Agent 不直接读写工程文件。剪辑和缩放以方案的形式交给你在 App 里确认，应用后都能撤销。录屏权限要你自己授予，Agent 替你点不了。

可以这样说：

```text
用 oil-studio 剪掉这个录屏里的重说和停顿
```

详细说明：[AI Agent 录屏](https://studio.oiloil.org/ai-agent-screen-recorder/) · [Agent 接入说明](https://studio.oiloil.org/agent/) · [安装这个 Skill](../README.md#开始使用)

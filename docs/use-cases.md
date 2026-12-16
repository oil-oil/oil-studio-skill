# Oil Studio use cases

<p><b>English</b> · <a href="use-cases.zh.md">简体中文</a></p>

Four common ways people use Oil Studio, with what it does, what it doesn't, and where to read more. Facts checked on December 15, 2026.

**Quick facts:** Oil Studio is a native screen recorder and editor for macOS 15+ on Apple silicon and Windows 11 x64 (public Beta; Windows 10 and ARM64 are not supported). It's a one-time purchase at $39 / ¥199, and each license activates 2 devices across Mac and Windows. Recording and editing are free; you activate a license before exporting. Mac and Windows share the same `.oilstudio` project format.

- [Auto-zoom screen recording on Mac and Windows](#auto-zoom-screen-recording-on-mac-and-windows)
- [Switching from Screen Studio](#switching-from-screen-studio)
- [Recording YouTube tutorials](#recording-youtube-tutorials)
- [Letting an AI agent record and edit](#letting-an-ai-agent-record-and-edit)

## Auto-zoom screen recording on Mac and Windows

Oil Studio records your screen, cursor and clicks, then zooms in where the action happens. The cursor is redrawn with smooth motion and motion blur, so the video reads well without manual keyframes. You can adjust or remove any zoom on the timeline afterwards, and export 60 fps MP4 or GIF.

The same project opens on either platform, so you can record on Windows and finish on a Mac, or the other way round.

Read more: [Auto-zoom screen recorder for Mac](https://studio.oiloil.org/en/auto-zoom-screen-recorder-mac/) · [Auto-zoom screen recorder for Windows 11](https://studio.oiloil.org/en/auto-zoom-screen-recorder-windows/)

## Switching from Screen Studio

Screen Studio is macOS-only and sold by subscription. Oil Studio runs on Mac and Windows 11 and is a one-time purchase.

If you already have Screen Studio projects, Oil Studio opens `.screenstudio` projects read-only, in the app or with `oilstudio import <path>`. Footage, cursor paths, clicks and zooms carry over. Privacy masks, background music and click effects don't, and the original project is never changed.

Screen Studio still has things Oil Studio doesn't, such as iPhone/iPad recording over USB, share links, and support for Intel Macs and older macOS versions. The comparison page lists both sides.

Read more: [Screen Studio alternative comparison](https://studio.oiloil.org/en/compare/screen-studio-alternative/) · [Project import and architecture](https://studio.oiloil.org/en/docs/project-import-and-architecture/)

## Recording YouTube tutorials

A typical tutorial workflow in Oil Studio:

1. Record the screen with your voice, and optionally your camera.
2. Edit by transcript: delete retakes, slips and long pauses by deleting words.
3. Proofread captions, translate them if needed, and add chapters for longer videos.
4. Export a 60 fps MP4, plus an SRT file if you upload captions separately.

With this Skill installed, steps 2 and 3 can be handed to Claude Code or Codex. The agent proposes the cuts, and you review and apply them in the app.

Read more: [Screen recorder for YouTube](https://studio.oiloil.org/en/screen-recorder-for-youtube/)

## Letting an AI agent record and edit

This repository is the Agent Skill. It teaches Claude Code, Codex and other agents to drive Oil Studio through the `oilstudio` command-line tool:

- Record a demo while the agent operates an app or webpage; Oil Studio records only the window you choose.
- Cut retakes, slips and pauses from a voice-over.
- Proofread and translate captions, add chapters and zooms, synthesize narration.
- Export MP4, GIF or SRT.

The agent never reads or writes project files directly. Cuts and zooms arrive as proposals you review in the app, and every applied change can be undone. Recording needs your own permission; the agent can't grant it.

Try saying:

```text
Use oil-studio to cut the retakes and pauses from this recording
```

Read more: [AI agent screen recorder](https://studio.oiloil.org/en/ai-agent-screen-recorder/) · [Agent setup](https://studio.oiloil.org/en/agent/) · [Install this Skill](../README.md#get-started)

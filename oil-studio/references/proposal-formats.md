# 提案格式

精剪、缩放、布局、画面元素与打码方案，以及字幕修改文件的格式。提交前一律先用命令行校验或由 `subtitles apply` 当场核对。返回 [SKILL.md](../SKILL.md)。

## 目录

- [精剪方案](#精剪方案-plan-validate--plan-submit)
- [片段范围](#片段范围-clip)
- [口头禅覆盖检查](#口头禅覆盖检查)
- [缩放](#方案里的缩放-zooms) · [3D 倾斜](#3d-倾斜) · [放大镜与聚光灯](#放大镜与聚光灯)
- [布局](#方案里的布局-layouts)
- [标题、图片与 B-roll](#方案里的标题图片与-b-roll-overlays)
- [打码](#方案里的打码-redactions)
- [录屏片段](#方案里的录屏片段-screenclips)
- [提交后的返回](#提交后的返回)
- [字幕修改](#字幕修改-subtitles-apply)
- [脚本字幕整轨](#脚本字幕整轨-subtitles-apply)

## 精剪方案（`plan validate` / `plan submit`）

```json
{
  "schemaVersion": 1,
  "projectFingerprint": "从 context 原样复制",
  "contextFingerprint": "从 context 原样复制",
  "summary": "删除 3 处重说、2 处口误，预计缩短 48 秒",
  "decisions": [
    {
      "decision": "cut",
      "confidence": "high",
      "range": {"from": "U0012", "to": "U0015"},
      "category": "abandoned_take",
      "removedText": "被删的原话",
      "keptText": "后面保留下来、覆盖了它的原话",
      "keptRange": {"from": "U0020", "to": "U0022"},
      "reason": "后一遍完整覆盖了前一遍的信息",
      "screenAction": "redundant",
      "visualAssessment": "同一个设置在 U0021 处重新演示了一遍"
    },
    {
      "decision": "review",
      "confidence": "low",
      "sourceMs": [61200, 64850],
      "category": "filler",
      "removedText": "可能可以删的原话",
      "keptText": "",
      "reason": "像是闲聊，但提到了一个后面没再出现的设置"
    }
  ]
}
```

| 字段 | 取值 |
| --- | --- |
| `decision` | `cut`（建议删除）、`keep`（明确保留，用于说明）、`review`（拿不准，请用户看） |
| `confidence` | `high`、`medium`、`low`；只有 `cut` 且 `high` / `medium` 会进入待确认列表 |
| `category` | `abandoned_take`、`false_start`、`slip`、`filler`、`silence` |
| `range` | 发言编号，`from` 和 `to` 都包含在内；整句删除时优先用它 |
| `sourceMs` | `[开始, 结束]` 源时间毫秒；只删半句时用它，按词级时间取边界 |
| `keptRange` | 覆盖被删内容的那几句的发言编号；`abandoned_take` 必填，其他类别可省略 |
| `screenAction` | 只在删减与画面操作重叠时写：`redundant`（看过画面，操作在后面重做了或与讲解无关）；不确定就不写 |
| `visualAssessment` | 写了 `screenAction` 时必填，一句话说明看到的画面 |

`range` 和 `sourceMs` 每条只写一个。不要写成片时间。时间直接用 context 里的整数毫秒，不用自己补小数；剪到某个片段或整段录制的末尾时，照抄它的结束时间即可。

非 `silence` 类别的普通语义删减若超过 30 秒（30000 ms），校验器会将其标为 `uncheckedByDefault`（默认不勾选）；高置信度（`confidence: "high"`）且提供合法 `keptRange` 的 `abandoned_take` 整段重说上限放宽至 3 分钟（180000 ms）。任何与画面操作重叠却未写 `"screenAction": "redundant"` 及 `"visualAssessment"` 的语义删减仍会标为 `uncheckedByDefault`。对于超长废片（含多段 `pauses` 草案中的 `silence`），保留其中的 `silence` 条目，并将有语音的 `abandoned_take` 标清 `keptRange`、`screenAction: "redundant"` 和 `visualAssessment`，使确认无误的删减默认勾选生效。

精剪优先用 `context <工程> --out <context.json> --out-plan <plan.json>` 一次生成上下文和停顿草案（或按需用 `pauses <工程> --out-plan <json>` 自定义门限与气口），将语义删减追加到同一份 `decisions`。草案的指纹必须与 context 一致；不提前提交清理。`plan validate` / `plan submit` 加 `--compact` 可只返回汇总计数与异常项（`rejected`、`uncheckedByDefault`、带说明项、`cutAdjustments`、`boundaryReviews`），命中的操作保护会在条目的 `matchedActivity` 中标出事件类型（`click`、`mouseUp`、`key`、`screenChange`）与源时间。`plan preview <方案文件> --index <从 0 开始的条目编号> --out <wav>` 可试听合并全部可执行删减后的接缝，只读取原始麦克风声音，不修改工程。变速、重复或重排时间线不支持。

## 片段范围（`clip`）

从视频切片段时，用方案顶层的 `clip` 说明成片只保留哪段源时间，不要用两条 `cut` 剪掉前后：

```json
{"schemaVersion": 1, "projectFingerprint": "从 context 原样复制", "contextFingerprint": "从 context 原样复制",
 "clip": {"sourceStartMs": 48180, "sourceEndMs": 120510, "reason": "从获客讲到官网成交，观点完整"}}
```

- `sourceStartMs` / `sourceEndMs` 是源时间毫秒，取自 context 的词级时间；起点不小于 0，终点不超过最后一个 `slices` 的 `sourceEndMs`。
- 每份方案最多一个 `clip`，`reason` 必填（一句话说明为什么选这段），不需要 `category` 或 `removedText`；审阅时显示为一项“片段范围”，默认勾选。`clip` 校验不通过时整份方案都不会应用，按错误提示修正后重新提交。
- 可以和 `decisions` 一起提交，用来顺带删掉片段内的停顿或口误。

## 口头禅覆盖检查

每个 `fillerCandidates` 候选都必须有明确去向和具体 `reason`。确认可删用 `cut` 写入 `plan.json` 的 `decisions`（被整段重说删减完整覆盖的无需再切）。会约束相邻剪点的 `keep` / `review` 也留在 `decisions`，让 App 在清理时保护这些范围。其余保留与复核记录写入工程外的 `filler-audit.json`。提案只使用已定义的字段。

独立审阅清单格式：

```json
{
  "schemaVersion": 1,
  "projectFingerprint": "从 context 原样复制",
  "contextFingerprint": "从 context 原样复制",
  "items": [
    {"id": "候选id", "decision": "keep", "reason": "句尾自然语气词，保留更通顺"},
    {"sourceMs": [61200, 61480], "decision": "review", "reason": "与下字连读，需听声确认"}
  ]
}
```

有 Python 3 时，在 `plan submit` 前运行随 Skill 分发的校验脚本（路径中的 Skill 目录是当前加载的根目录）：

```sh
python3 -B <Skill目录>/scripts/verify_plan.py --context <当前context.json> --plan <方案.json> --audit <审阅清单.json> --coverage-out <新的覆盖报告.json>
# 或单独运行覆盖检查：
python3 -B <Skill目录>/scripts/check_filler_coverage.py --context <当前context.json> --plan <方案.json> --audit <审阅清单.json> --out <新的覆盖报告.json>
```

[检查器](../scripts/check_filler_coverage.py)核对两份指纹、整段范围与词级范围，按源时间并集合计覆盖；语义删减只切掉一个词的一部分不算已删除，低置信度 `cut` 不算可执行；停顿草案（`category: "silence"`）若仅裁到拉长词的词尾静音且候选已明确标记 `keep` / `review`，不会误判未覆盖，而是在报告里标注 `silenceOverlapIndices` 供核对。退出码 0 表示每项已有去向，1 表示仍有 `unresolved`，2 表示输入/指纹/文件错误。输入失配要重新读取工程，不手工换指纹。报告不覆盖旧文件。

`verify_plan.py` 还会把 `cutAdjustments` 与清单中的保留、复核范围比对。如果 `auditProtectionConflicts` 列出了条目，把它们移回方案的 `decisions`，用源时间填写范围后再核对。出现 `cleanupWarning` 时先修复素材再提交。分别运行覆盖检查和命令行校验时，也要手动核对这两项。

没有 Python 或旧版 context 缺 `fillerCandidates` 时，按现有词级转录逐项建立同样的人工清单，不安装依赖、不把缺失字段当成零候选。无论用哪种方法，都要让每项有去向，再校验提案。覆盖通过不证明语义、接缝或画面判断正确；`review` 仍是未完成的编辑判断。

`keep`、`review` 不进入 App 的可执行删减列表；不能说用户可在 App 勾选这些 `review`。汇报待复核项的具体范围、理由与清单路径。不要为让一项显示在列表中而把不确定判断改成 `cut`。对于已有充分删减依据、仅操作保护要求复核的 `cut`，保留校验器的 `uncheckedByDefault`。

应用后以回执的接受/跳过条目为准，重新读当前保留部分；对照已接受范围检查预期删掉的词是否还在。保留、复核和用户未接受的删减都可能合理残留，不能按剩余候选数量宣称失败，也不能把“校验通过”说成“没有漏删”。

## 方案里的缩放（`zooms`）

同一份方案可以包含 `decisions`、`zooms`、`layouts` 的任意组合。

```json
"zooms": [
  {"action": "add", "sourceStartMs": 84200, "sourceEndMs": 89600, "level": 1.8, "mode": "manual",
   "target": {"x": 0.72, "y": 0.31}, "transition": "smooth", "reason": "讲解右上角的报错文字，字很小"},
  {"action": "update", "id": "z7", "level": 1.4, "reason": "2.2 倍裁掉了正在讲的按钮"},
  {"action": "remove", "id": "z9", "reason": "镜头在两处之间来回推拉，和讲解无关"}
]
```

| 字段 | 取值 |
| --- | --- |
| `action` | `add`、`update`（只写要改的字段）、`remove` |
| `id` | `update` 和 `remove` 必填，从 context 的 `zooms` 复制 |
| `sourceStartMs` / `sourceEndMs` | 源时间毫秒，至少相隔 600；按同一方案所有更新后的结果检查重叠；必须与保留画面有交集，允许跨过被剪掉的部分 |
| `level` | 1.0–3.0 |
| `mode` | `auto`（跟随点击）或 `manual`（固定在 `target`） |
| `target` | `manual` 时必填，录屏画面上的归一化坐标，`x`、`y` 都在 0–1 |
| `transition` | `smooth` 或 `instant` |

同一缩放 `id` 在一份方案里最多出现一条 `update` 或 `remove`，避免重复操作的先后顺序改变最终结果。

### 3D 倾斜

先运行 `oilstudio status` 和 `oilstudio context <工程> --out <文件>`。倾斜、放大镜、聚光灯最低要求 macOS 客户端 0.3.74 或 Windows 客户端 0.3.74-beta.1。Windows 需要 `capabilities.zoomTilt` 为 true。macOS 0.3.74 省略此标记。明确为 false、无法核实客户端版本或已有目标缺少 `tiltPreset` 时跳过倾斜。

在 `zooms` 的 add 或 update 条目中直接填写下列字段。从放大镜切回时设 `display` 为 `full`。示例中的 id 要换成 context 里的真实值。只改倍率时，除 action 和 id 外只传 `level`。

| `tiltPreset` | 默认 `tiltPitch` / `tiltYaw`（度） |
| --- | --- |
| `follow` 跟焦 | +3 / 8，左右角表示非负幅度 |
| `left` 左倾 | +2 / −10 |
| `right` 右倾 | +2 / +10 |
| `rise` 仰视 | +8 / 0 |
| `off` 关闭 | 省略其余三个倾斜字段 |

景深 `tiltDof` 取 0–1，默认 0.30，0 表示全画面清晰。更新时省略的自定义值会保留，切换到指定预设角度时要明确填写两轴。产品展示可轻微倾斜，远处小字变糊时先降低景深。

**已发布版本**。单轴 −15° 至 +15°（跟焦左右幅度 0–15°），合成角不超过 18°。例如 15°/−10° 通过，15°/−10.1° 被拒绝。下面的片段修改一个已有缩放。

```json
{"zooms":[{"action":"update","id":"z7","tiltPreset":"left","tiltPitch":2,"tiltYaw":-10,"tiltDof":0.30}]}
```

**仅限后续客户端**。强倾斜和 25° 上限最低需要 0.3.74（Windows 0.3.74-beta.1）之后首个明确包含这两项的发行版，具体版本号尚未公布。核对 `app.version`，再用 `oilstudio --help` 查看 `commands` 中 `command` 为 `plan validate` 的 `purpose`。只有客户端已升级且帮助明确列出两项上限均为 25° 时才用新范围。否则沿用已发布范围，遇到超限需求说明需要升级。新范围为单轴 ±25°（跟焦左右幅度 0–25°），合成角最大 25°。纯仰视 25° 时左右角要设为 0。强倾斜使用 `left` 加自定义角度，不要传 `strong` 或 `bold`。

```json
{"zooms":[{"action":"update","id":"z7","tiltPreset":"left","tiltPitch":20,"tiltYaw":-9,"tiltDof":0.30}]}
```

同一目标只选一个示例。补齐方案头和当前指纹后运行 `oilstudio plan validate <方案文件> --compact`，有拒绝项时不要提交。

### 放大镜与聚光灯

运行 `oilstudio status`。只有 `capabilities.zoomLoupe` 或 `capabilities.spotlight` 明确为 true 时才可分别提议放大镜或聚光灯。缺失或为 false 时保留现有字段，跳过对应功能。聚光灯不能保护隐私，敏感内容仍需打码。

先核对 context 里缩放的 `display`。只改 `level` 时省略其他设置。切换到 `loupe` 后，`loupeSize` 是画布短边的 0.18–0.40 倍，默认 0.26，`loupeShape` 默认 rounded，也可选 circle。沿用缩放的倍率、跟随和目标。镜片停用倾斜，不能同时提议启用倾斜。显式设为 `full` 可移除镜片并恢复保存的倾斜。

`spotlights` 是独立数组，允许重叠。新增用 add，不传 id。update 和 remove 按 context 的 id 操作，每盏灯每份方案限一次。只改指定字段，清轨迹传空数组。正长源时段须在录屏范围内且可见，不跨场景，必要时传 sceneIndex。region 为录屏归一化正面积矩形，须完整落在 0–1 内。shape 为 rounded（默认）或 ellipse，`dim` 限 0–0.8（默认 0.28），`feather` 限 0–0.12（默认 0.025），`blur` 为布尔值（默认 false）。可用 `disabled` 暂时隐藏聚光灯。track 逐帧含 sourceMs、region 和可选的 confidence（0–1），时间在片段内严格递增，允许结束点。以下片段需补齐当前指纹和版本。

```json
{
  "zooms": [{"action":"update","id":"z7","display":"loupe","loupeSize":0.26,"loupeShape":"rounded"}],
  "spotlights": [{"action":"add","sourceStartMs":5000,"sourceEndMs":8000,"region":{"x":0.17,"y":0.21,"width":0.25,"height":0.18},"dim":0.28,"feather":0.025,"blur":false}]
}
```

## 方案里的布局（`layouts`）

只用于已录制的摄像头。导入的人像视频请按[人像轨与替换画面](../SKILL.md#人像轨与替换画面)在编辑器操作，CLI 无法增删或修改人像视频段。时间用提交前的**成片时间**毫秒，从 context 的 `layouts` 读取现有分段。

```json
"layouts": [
  {"action": "add", "outputStartMs": 2000, "outputEndMs": 9500, "type": "camera", "transitionDuration": 0.5, "reason": "开场只看讲解者"},
  {"action": "update", "id": "l7", "type": "side-by-side", "reason": "同时展示操作与讲解者"},
  {"action": "remove", "id": "l9", "reason": "恢复默认布局"}
]
```

| 字段 | 取值 |
| --- | --- |
| `action` | `add`、`update`（只写要改的字段）、`remove` |
| `type` | `both`（画面 + 摄像头）、`screen`（只有画面）、`camera`（只有摄像头）、`side-by-side`（并排） |
| `transitionDuration` | 0.3、0.5 或 0.8 秒 |
| `outputStartMs` / `outputEndMs` | 至少相隔 600；分段之间不能重叠 |

## 方案里的标题、图片与 B-roll（`overlays`）

方案可以同时包含 `decisions`、`zooms`、`layouts`、`overlays` 和 `redactions`。`overlays` 与 `redactions` 是计划顶层数组；计划字段为扁平结构，不使用 `context.overlays` 读取结果中的嵌套 `content`。

```json
"overlays": [
  {
    "action": "add", "id": "o-title-1", "kind": "text", "text": "先看核心流程",
    "template": "title", "anchorSourceMs": 84200, "durationOutputMs": 3200,
    "frame": {"x": 0.5, "y": 0.13, "fontSize": 0.055}, "opacity": 1,
    "enter": {"style": "pop", "durationMs": 300}, "exit": {"style": "fade", "durationMs": 250}
  },
  {
    "action": "add", "id": "o-image-1", "kind": "image", "layer": "screen",
    "sourcePath": "/absolute/local/path/feature.png", "anchorSourceMs": 120000, "durationOutputMs": 2400,
    "fit": "fit", "focus": {"x": 0.5, "y": 0.5},
    "enter": {"style": "dissolve", "durationMs": 300}, "exit": {"style": "dissolve", "durationMs": 300}
  },
  {"action": "update", "id": "o-title-1", "durationOutputMs": 4000},
  {"action": "remove", "id": "o-image-old"}
]
```

替换画面使用视频时，按下例换成本机绝对路径和实际时间。提交前核对视频原声音量。

```json
{"overlays":[{"action":"add","id":"demo-broll-1","kind":"video","layer":"screen","sourcePath":"/absolute/local/path/demo.mp4","anchorSourceMs":500,"durationOutputMs":1500,"media":{"inMs":0,"volume":0,"loop":false}}]}
```

| 字段 | 取值与规则 |
| --- | --- |
| `action`、`id` | `add`、`update`、`remove`；每项都要有唯一且非空的 `id`。`add` 的 id 不得与工程中已有 id 冲突；`update` / `remove` 的 id 必须在工程中唯一命中。`remove` 只需 `action` 与 `id`。 |
| `kind` | `text`、`image` 或 `video`，直接写在条目顶层。`video` 仅用于 `layer: "screen"` 替换画面。 |
| `text`、`template` | `text` 类型必填 `text`；可选 `template` 为 `title` 或 `label`。文字只放在 `float` 层；`layer` 省略时默认为 `float`，显式填写也只能是 `float`。 |
| `sourcePath`、`file` | `image` / `video` 类型二选一：`sourcePath` 是本机图片或视频（MP4/MOV/M4V）的绝对路径；`file` 是工程 `assets/overlays/` 中已存在的文件名。不要在 `file` 中写目录路径。 |
| `layer` | 图片必填，取 `float`（浮在录屏上）或 `screen`（替换录屏画面）；视频固定为 `screen`（可省略，默认 `screen`）。 |
| `media` | 仅 `video` 可选：`{inMs, volume, loop}`。`inMs` 为素材起点毫秒（从 0 开始，小于素材时长，缺省 0）；`volume` 为原声音量 0–2（缺省 0 即静音）；`loop` 默认 `false`。 |
| `anchorSourceMs`、`durationOutputMs` | 文字、图片与视频都必填。锚点是源时间毫秒；显示时长是成片时间毫秒，至少 100 毫秒。 |
| `frame` | 可选的浮层位置与大小，坐标是画布归一化中心点：图片用 `{x,y,width}`，文字用 `{x,y,fontSize}`；显式值均为 0–1，`width` / `fontSize` 必须大于 0。缺省图片位置为中心且宽度为 0.25；文字字号为 0.055。 |
| `opacity` | 仅浮层可选，不透明度 0–1；`screen` 图片与视频不接受显式 `opacity`，用 `enter` / `exit` 设置无效果或溶解过渡。 |
| `fit`、`focus` | 仅 `screen` 图片与视频使用。`fit` 为 `fill` 或 `fit`；`focus` 为归一化 `{x,y}`，范围 0–1。 |
| `enter`、`exit` | 可选 `{style,durationMs}`。浮层 `style` 为 `none`、`fade`、`pop` 或 `rise`；替换画面为 `none` 或 `dissolve`。缺省时浮层进入用 `pop`/300 ms、退出用 `fade`/250 ms；替换画面均为 `dissolve`/300 ms。 |

`update` 只传需要改变的字段，按字段合并并保留未提供字段与未知工程字段；新增项要提供对应类型的必需信息。`sourcePath` 图片只有在应用被接受时才导入 `assets/overlays/`，以 SHA-256 去重。`plan validate` 只读校验，不写工程或导入图片。应用之后核对 plan 回执的实际 `applied` / `skipped` 项，并用 `frame --text` 检查关键时刻；需要交付成片时导出并复核最终画面。

## 方案里的打码（`redactions`）

打码条目单独作为顶层 `redactions` 数组，不嵌套在 `overlays`。`region` 是录屏原始画面上的固定归一化矩形；不会自动跟踪移动对象。

```json
"redactions": [
  {
    "action": "add", "id": "r-account-1",
    "sourceStartMs": 50000, "sourceEndMs": 61500,
    "region": {"x": 0.61, "y": 0.08, "width": 0.27, "height": 0.09},
    "style": "pixelate", "reason": "遮盖画面右上角的账号信息"
  },
  {"action": "update", "id": "r-account-existing", "style": "blur", "reason": "改用模糊遮盖账号信息"},
  {"action": "remove", "id": "r-obsolete"}
]
```

| 字段 | 取值与规则 |
| --- | --- |
| `action`、`id` | `add`、`update`、`remove`；`id` 必须唯一且非空。`add` 的 id 不得冲突；`update` / `remove` 必须唯一命中现有条目。`remove` 只需 `action` 与 `id`。 |
| `sourceStartMs`、`sourceEndMs` | 源时间毫秒，必须是有效的正向范围并落在同一录制片段内。 |
| `region` | `{x,y,width,height}` 归一化矩形，须完全落在 0–1 画面范围内，宽高均大于 0。 |
| `style` | `pixelate`、`blur` 或 `fill`。 |
| `reason` | 新增时必填非空字符串；更新后的合并结果必须有非空 `reason`，已有条目有值时可继承，没有时要在更新中补写。 |

`update` 是局部合并，只传需要改的字段；需要保留或补写有效的时间、区域、样式与非空 `reason`。移动内容要在各自时间段指定并检查对应区域，不要把矩形遮盖描述为对象跟踪。校验通过不代表遮盖已应用：应用后用 `oilstudio frame <工程> --source-ms <毫秒> --text --out <png>` 核对画面与识别文字；若用户需要导出，抽查并播放导出成片，确认遮盖在整个指定区间生效后再汇报完成。敏感内容仍可见时先修正方案并重新校验，不要把未验证的遮盖说成已完成。

## 方案里的录屏片段（`screenClips`）

只用于口播工程（context 的 `voiceOver` 为 true），调整已经录好的录屏片段；新片段只能用 `record start --into` 录。与时间轴上的拖动、裁剪、变速、删除是同一套编辑，一步可撤销。同一片段在一份方案里只能出现一次。

```json
{"schemaVersion": 1, "projectFingerprint": "…", "contextFingerprint": "…", "screenClips": [
  {"action": "move", "id": "片段 id", "outputStartMs": 12400, "reason": "让点击落在“点开这篇文章”"},
  {"action": "trim", "id": "片段 id", "sourceStartMs": 520300},
  {"action": "speed", "id": "片段 id", "playbackRate": 1.25},
  {"action": "remove", "id": "片段 id"}
]}
```

| 字段 | 说明 |
| --- | --- |
| `move` | `outputStartMs`（片段在成片里开始的时刻）与 `anchorSourceMs`（口播源时刻）二选一；落点与别的片段重叠时覆盖重叠部分。 |
| `trim` | `sourceStartMs` / `sourceEndMs` 至少一个，取 context 里这个片段的源时间范围之内（是这段录制自己的源时间，不是口播的）。 |
| `speed` | `playbackRate` 与切片变速范围相同；变长时夹到下一片段起点。 |
| `remove` | 只删片段，不删录制文件。 |

## 提交后的返回

`plan submit`、`pauses --submit`、`idle --submit`、`subtitles apply`、`chapters apply` 都返回 `proposalId` 和 `autoApplied`。

```json
{"ok": true, "proposalId": "…", "autoApplied": true, "applied": [0, 1, 3], "skipped": [{"index": 2, "reason": "你改过这个缩放"}]}
```

- `autoApplied: false`：提案在等用户确认，用 `proposal status <proposalId> --wait` 等结果。
- `autoApplied: true`：`applied` 里的条目已经生效，`skipped` 里的没有应用。

`applied`、`skipped` 的索引按同一个 plan 的顺序编号：`decisions`、`zooms`、`layouts`、`overlays`、`redactions`、`screenClips`、可选的 `clip`、`spotlights` 依次排列。核对每一项后，已生效的修改可在 Oil Studio 里用 ⌘Z 或 Ctrl+Z 撤销。

## 字幕修改（`subtitles apply`）

```json
{
  "schemaVersion": 1,
  "edits": [
    {
      "id": "c0042",
      "expectedText": "我平时用 cloud code 写代码",
      "text": "我平时用 Claude Code 写代码"
    },
    {
      "id": "c0043",
      "expectedText": "被录进去的内部视频背景串音",
      "delete": true
    }
  ],
  "glossary": [
    {"wrong": "cloud code", "correct": "Claude Code"}
  ]
}
```

- `id` 与 `expectedText` 分别从 `subtitles get` 结果的 `id`、`text` 原样复制（不是 `displayText`，那是去掉标点后用于显示的文字）；`expectedText` 与当前字幕不一致的条目会被拒绝。
- 修改文字填非空 `text`；删除冗余或双轨重叠的系统串音字幕填 `"delete": true`（此时不填 `text`）。只改或删字幕条目，不改时间。
- `glossary` 可以省略；只放会反复出现的错误。

## 脚本字幕整轨（`subtitles apply`）

无口播的演示工程可以直接提交按源时间编写的字幕；`cues` 与上面的 `edits` 是两种互斥格式。

```json
{
  "schemaVersion": 1,
  "cues": [
    {"id": "intro", "sourceStartMs": 0, "sourceEndMs": 2400, "text": "先看项目首页"},
    {"sourceStartMs": 2400, "sourceEndMs": 5100, "text": "这里可以调整访问权限"}
  ]
}
```

- `id` 可省略；省略时由 Oil Studio 生成。时间用录屏源时间毫秒，校验前会将距离片段边界不超过 0.5 毫秒的值吸附到边界。
- 时间须满足 `0 <= sourceStartMs < sourceEndMs <= durationSourceMs`；按起始时间升序排列，区间不能重叠；`text` 不能为空。每条字幕建议只写一句自然的口语短句（中文约 10–18 字），不要把两个分句拼成一条长字幕。
- 校验通过后，整条字幕轨道替换为 `cues`。每项按源时间绑定到对应 recording session，并写入 `edited: true`；跨 session 的字幕在边界拆分，首段保留原 ID，后续段使用确定性的 `<原ID>-session-<sessionIndex>`（如有冲突再追加序号），各段复制原英文翻译。没有有效 session 区间或 ID 冲突会拒绝，不会静默丢弃。开启字幕显示；新轨道里 ID 相同的字幕保留原英文翻译，其余旧翻译清除。
- 修改以字幕提案提交。Agent 自录工程会按 `autoApply` 直接应用；随后可运行 `subtitles get`、`subtitles export` 或 `export --subtitles burn`。普通文字校对继续使用 `edits`，逐项按旧字幕 ID 和 `expectedText` 核对。

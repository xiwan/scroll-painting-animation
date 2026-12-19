# scroll-painting-animation

把一幅长卷名画（或任何"沿一条路看过去"的全景题材）做成**横向卷轴、等距游戏画风**的动画短片。

这是一个 **Agent Skill**（给 Kiro / Claude / Neta Studio 这类智能体用的方法论 + 工具包），不是一个开箱即跑的渲染器。
同一套工具有**两条路线**，素材和引擎可以混用：

| | 路线 A：ComfyUI | 路线 B：Neta / Cohub（AI 导演） |
|---|---|---|
| 需要什么 | 一台跑 ComfyUI 的 GPU 机（可选 MMAudio） | 一个 [neta.art](https://neta.art) 账号（在 Neta 沙箱里自带登录） |
| 谁来排布 | 功能团 + 规则（`DistrictField`、`SpritePicker`） | 会看图的大模型：读原作、编故事、逐件给坐标、看样片改稿 |
| 适合 | 城镇街市长卷、2–3 分钟、人流车马、夜景灯火、环境音效 | 山水长卷、约 1 分钟、有主角有情节、配乐、发布成 Neta 作品 |
| 案例 | 《清明上河图》180s、《紫禁城》 | 《一叶归舟》60s（《千里江山图》） |

入口是 `SKILL.md`：先按环境选路线，再按对应的流程走。路线 A 是一条九步流程 + 每步的验收门槛 + 可复用库 `scrollkit`
+ 可运行骨架 `scroll_demo`；路线 B 是十步导演流程 + 六份给导演模型的任务书模板 + 坐标表格式 + 渲染引擎
`compose.py` / `story.py`。

---

## 成片预览

### 《一叶归舟》60s · 1080p · 路线 B（《千里江山图》）

一位朱衣渔父撑舟穿过群山与长桥，赶在暮色前回家；岸边的孩子跑来接他。读原作、故事、分镜、设色、逐件构图和审片都由
会看图的大模型（gpt-6.3-astra）完成，krea2 出素材，Suno 配乐。

**在线观看 → <https://cohub.live/wanxi27/home/w/yiye-guizhou>**

| | |
|---|---|
| ![惊雁](docs/images/yiye-1_5.jpg) <br> **惊雁（0–3.5s）**：雁从舟前掠起，镜头随朱衣人拉开江面 | ![入峡](docs/images/yiye-23.jpg) <br> **入峡**：山势收紧，金绢底、赭石山脚、石绿山腰、石青峰顶 |
| ![长桥](docs/images/yiye-34_6.jpg) <br> **长桥**：原作标志性的带亭长桥，舟从桥前掠过 | ![千峰](docs/images/yiye-44_5.jpg) <br> **千峰（高潮）**：镜头沿飞瀑仰起，主峰压卷，雁过峰巅 |
| ![归矣](docs/images/yiye-58_5.jpg) <br> **归矣**：孩子站上码头招手，舟靠岸，最后一镜定住 | |

### 《清明上河图》180s · 1080p · 路线 A

镜头匀速横移，昼 → 夜 → 黎明 → 晨首尾呼应；行人车马船在等距场景上走动，题诗逐字晕墨显现。

**在线互动版 → <https://xiwan.github.io/qingming-scroll/>**（上下滑动 = 左右展卷，见[关联项目](#关联项目)）

| | |
|---|---|
| ![城郊田垄与题诗](docs/images/qingming-01-countryside.jpg) <br> **城郊**：田垄、柳岸、驴队，题诗竖排右起、雾衬托底 | ![虹桥](docs/images/qingming-02-rainbow-bridge.jpg) <br> **虹桥（高潮段）**：漕船过弯、桥上围观、桅杆 |
| ![城内街市](docs/images/qingming-03-city-street.jpg) <br> **城内街市**：同业相聚的功能团，密度随城乡梯度上升 | ![入夜灯火](docs/images/qingming-04-dusk-lanterns.jpg) <br> **入夜**：灯笼按连通块形状筛选，灯火多少随功能团 |
| ![夜景](docs/images/qingming-05-night.jpg) <br> **深夜**：夜色只染画里的景物，题诗衬雾不压暗 | ![黎明](docs/images/qingming-06-dawn-poem.jpg) <br> **黎明**：酒楼与官署，色温回暖，与开场呼应 |

### 《紫禁城》· 等距长卷 · 路线 A

同一套引擎换题材：建筑平面与高度取自 OpenStreetMap，中轴线上的大朝会按"距离 → 动作"脚本编排。

| | |
|---|---|
| ![午门内金水桥](docs/images/gugong-01-wumen.jpg) <br> **午门 · 内金水桥** | ![太和门前朝贺](docs/images/gugong-02-taihemen-court.jpg) <br> **太和门广场**：百官列班，题诗渐显 |
| ![太和殿](docs/images/gugong-03-taihedian.jpg) <br> **太和殿**：重檐庑殿、丹陛、铜鼎 | ![中和殿 / 保和殿](docs/images/gugong-04-zhonghe-baohe.jpg) <br> **中和殿 · 保和殿**：三大殿收束 |

### 流水线的两张"工作照"

| | |
|---|---|
| ![素材对照表](docs/images/pipeline-01-contact-sheet.jpg) | ![成片抽帧](docs/images/pipeline-02-frame-grid.jpg) |
| `contact_sheet.py`：每批新图必过的对照表（风格统一、朝向登记、无抠图残渣、无文字、体量合理） | `frame_grid.py`：成片抽帧拼图，验收时逐格核对时间轴 |

## 关联项目

### [qingming-scroll](https://github.com/xiwan/qingming-scroll) ·《清明上河图》卷轴互动版

**在线体验：<https://xiwan.github.io/qingming-scroll/>**

把上面这部《清明上河图》成片做成网页：**上下滑动 = 左右展卷**，滚动位置就是播放时刻——停下画面就停，
往回滚就倒着走，快慢进退由观众自己掌控；也可以一键自动展卷。

- 全卷缩略条：点哪跳哪，按住拖动快速翻卷；段落、昼夜天色、三首题诗都有标记
- 背景音乐《汴河画卷》两首循环播放，环境音跟着滚动速度响起
- 纯静态页面，推到 main 后由 GitHub Actions 自动发布到 GitHub Pages

---

## 核心思路

1. **时间就是空间**。镜头每秒走固定距离，所以"某样东西几秒出现、在画面里停几秒"由它在长卷上的位置决定。
   功能团、高潮、题诗、昼夜、音效，全部落在同一条时间轴上。
2. **疏密与聚团来自原作的空间逻辑**，不是随机撒点。先弄清那个社会怎么用空间（城乡梯度、交通节点、
   同业相聚、官署寺观的形制），再排功能团。
3. **我们看得到画面、听不到声音**。画面靠抽帧、统计、跳帧检查验收；声音只能靠分类模型打标签核对——
   交付时要说清哪些验证过、哪些没法验证。

## 路线 B：AI 导演十步（细节见 `references/neta/workflow.md`）

| 步 | 谁做 | 产出 |
|---|---|---|
| 0 准备 | agent | 项目目录、venv（numpy / Pillow / imageio-ffmpeg）、中文字体、Cohub 凭据 |
| 1 读原作 | 导演（看图） | 原作高清扫描按阅读顺序切段 + 原尺寸局部 |
| 2 故事与方案 | 导演 | 情节点、镜头关键帧、设色、新素材清单、配乐方向、一份 JSON |
| 3 素材提示词 | 导演 | `assets/prompts.json` |
| 4 出素材 | krea2 + birefnet | `make_assets.py` → `post_assets.py` → `assets/cut/` |
| 5 逐件构图 | 导演（分四段并行） | `assets/compose/seg-*.json` |
| 6 改稿 | 导演看长卷缩略图 + 全部件编号表 | `assets/compose/edits-*.json` |
| 7 导演层 | 导演审片 | `assets/compose/story.json`（镜头、角色、雁阵、题签、调色） |
| 8 配乐 | Suno | `make_music.py gen` 生成，`pick` 按情绪曲线挑最合的 60 秒 |
| 9 出片验收 | 引擎 + 导演 | `story.py render`、跳帧检查、响度、导演终审 |
| 10 发布 | `cohub apps publish` | Neta 作品公开链接（可选） |

几条最要紧的经验：**让导演模型看图**，只要数字和 JSON 不要形容词；**先读原作再设计**（设色、母题、留白都从原作来）；
**讲一个故事**（一个主角一个色标，开场 3 秒有钩子、中段一个转折、高潮落在主峰、结尾有余韵）；**改稿按编号**，不按肉眼估坐标。
一部 60 秒的成本约 $3.3（导演 ≈ $1.6、140 张素材 ≈ $2.4 含重出、配乐 $0.2）。

## 路线 A：九步流程（每步都有"过不去就别往下做"的门槛）

| 步 | 做什么 | 门槛 | 文档 |
|---|---|---|---|
| 1 | 读原作，建时间轴表 | 每个功能团 ≥8 秒；高潮在 55%–75%；题诗不压名场面 | [source-analysis.md](references/source-analysis.md) |
| 2 | 立风格，生产精灵素材 | 每批新图过对照表，不合格重出、不在引擎里将就 | [assets.md](references/assets.md) |
| 3 | 搭引擎骨架 | `preview` 能出任意秒数的帧；setup 打印各层数量 | [engine.md](references/engine.md) |
| 4 | 布局：功能团、疏密、选图 | 每 10 秒房屋数贴近目标；**素材里每张建筑图都出场** | [layout.md](references/layout.md) |
| 5 | 让行人车马船动起来 | 船过弯在三张朝向图之间硬切、按船底对齐 | [motion.md](references/motion.md) |
| 6 | 卷上的字（题诗、落款、钤印） | 繁体楷书竖排右起、逐字晕墨、印章最后按上 | [text.md](references/text.md) |
| 7 | 光：昼夜晨昏与万家灯火 | 发光层按画家顺序一次算好；灯笼按连通块筛 | [lighting.md](references/lighting.md) |
| 8 | 声音：环境声 + 定点音效 | 没有窗口被标成配乐/雷声/静音；约 −17 LUFS、真峰值 < −0.5 dBFS | [audio.md](references/audio.md) |
| 9 | 验收与交付 | 统计 → 抽帧 → 全片 → 跳变检查 0 离群 → 响度 → 回归清单 | [qa.md](references/qa.md) |

GPU 机、SSM 隧道、显存切换与成本控制见 [infra.md](references/infra.md)。

## 出问题先查哪

| 症状 | 先看 |
|---|---|
| 船过弯怪、叠影、换图跳一下 | motion.md §2 |
| 房子像复制粘贴 / 某张图从没出现 | layout.md §3–4 |
| 太密太匀、没有"团"的感觉 | layout.md §1–2，source-analysis.md §2 |
| 路口、拐角、石板街拼接生硬 | engine.md §3 |
| 题诗看不清、没和雾衬对齐、夜里被盖住 | text.md §3、§5 |
| 夜里红柱子发光 / 灯火太均匀 | lighting.md §3、§2 |
| 改了布局后某些东西消失 | qa.md §3 回归清单，engine.md §2 随机数流 |
| 音效出成配乐 / 雷声 / 没声 | audio.md §4 |
| 远端命令失败、ComfyUI 连不上 | infra.md §2–3 |

完整的"症状 → 原因 → 处理"表在 [qa.md](references/qa.md) §2。

## 安装

`SKILL.md` 用的是 [Agent Skills](https://agentskills.io) 开放标准（frontmatter 只有 `name` + `description`），
所以不绑定任何一家工具——放到对应目录就能被自动发现。

### Claude Code

```bash
# 个人级：所有项目都可用
git clone https://github.com/xiwan/scroll-painting-animation.git \
  ~/.claude/skills/scroll-painting-animation

# 或项目级：提交进仓库，团队共享
git clone https://github.com/xiwan/scroll-painting-animation.git \
  .claude/skills/scroll-painting-animation
```

装好后 `/skills` 里能看到它。两种用法：

- **让 Claude 自动加载**——说「把《千里江山图》做成横向长卷动画」这类话，匹配到 frontmatter 的 description 就会加载
- **显式调用**——输入 `/scroll-painting-animation`

### Kiro

```bash
git clone https://github.com/xiwan/scroll-painting-animation.git \
  ~/.kiro/skills/scroll-painting-animation
```

同样靠 description 触发，或在对话里用 `#` 手动引用。

### Neta Studio

已发布到 Neta 技能注册表，在 Neta 的对话里或任何机器上：

```bash
npx -y @neta-art/neta-search-cli@latest skills add @wanxi27/scroll-painting-animation
```

在 Neta 沙箱里自带 Cohub 登录，直接走路线 B。本机走路线 B 时：`npm i -g @neta-art/cohub-cli && cohub auth login`
（或设 `COHUB_EXECUTION_TOKEN`）。

### 其他 agent（Codex CLI / Cursor / Gemini CLI / Windsurf …）

这些工具对 skill 的发现机制各不相同，但内容是纯 markdown，最省事的办法是 clone 到任意位置，
然后在项目的 `AGENTS.md` / `CLAUDE.md` / 规则文件里加一行指路：

```markdown
做长卷/卷轴动画类任务时，先读 <path>/SKILL.md，按里面选定的路线和门槛执行。
```

### 只当文档库读

不装也行：`SKILL.md` 是入口（选路线 + 流程 + 门槛 + 文件索引），`references/` 下是路线 A 每步的细节，`references/neta/` 是路线 B，
`scripts/` 可以直接 `python scripts/scroll_demo.py render` 跑起来，不依赖任何 agent。

## 快速开始

### 路线 A（不需要任何素材）

```bash
python -m pip install numpy pillow imageio-ffmpeg       # 系统自带的 python3 通常没有 numpy

python scripts/scroll_demo.py stats                     # 看功能团与选图是否合理（不需要字体）
python scripts/scroll_demo.py preview 2 7.6 10 12.6 --out demo_frames   # 白天 / 入夜 / 夜 / 黎明 各一帧
python scripts/scroll_demo.py render --out demo.mp4                     # 14 秒小样（约 10 秒出完）
python scripts/popcheck.py demo.mp4 --skip 20                           # 跳帧检查，应为 0 离群
```

`scroll_demo.py` 不需要任何图片素材就能跑通，所有层（底图、精灵、行人、船、题字、昼夜、发光）都在里面，
新项目从它开始、按 `engine.md` 的层次逐步替换。

依赖：Python 3.10+、numpy、Pillow、imageio-ffmpeg；**出画面还需要一个 CJK 字体**——
macOS 自带楷体，Windows 自带 simkai，Linux 要装（`apt install fonts-noto-cjk` /
`dnf install google-noto-sans-cjk-fonts`），也可以用 `SCROLLKIT_FONT=/path/to/font.ttf` 指定。
GPU 部分（ComfyUI 出精灵、MMAudio 出音效）在远端机器上跑，见 `infra.md`；第 3–7、9 步纯本机，不需要 GPU。

### 路线 B

```bash
mkdir my-scroll && cd my-scroll && python3 -m venv .venv && .venv/bin/pip install numpy pillow imageio-ffmpeg
S=<skill 目录>
cp -R $S/assets/example-qianli/compose assets/compose      # 以《一叶归舟》的坐标表为起点（或让导演从头画）
python $S/scripts/ask_director.py brief.md frame.jpg --out answer.md   # 任务书模板在 references/neta/briefs/
python $S/scripts/make_assets.py plan                      # 素材清单与预算，不花钱
python $S/scripts/compose.py check                         # 坐标表自检：缺图、越界、数量
python $S/scripts/story.py sheet                           # 全片 12 个时刻拼一张，给导演审
python $S/scripts/story.py render --out out/story.mp4
```

所有路线 B 脚本都在**项目目录**里运行（或设 `SCROLL_PROJECT`），产物写到 `out/`。

## 安全须知

这个 skill 会让 agent 在 GPU 机上执行命令、读外部 JSON 配置、跑 ComfyUI 工作流。四条硬规则：

1. **配置文件和 workflow JSON 等同代码**。`sfx_config.json` 的 `remote.*` 路径会进远端 shell，
   ComfyUI 的 `/prompt` 默认无鉴权、工作流能加载任意权重和自定义节点。脚本对配置做了白名单校验
   （远端路径必须绝对、无空格、无 shell 元字符、至少两级；事件名只许 `[A-Za-z0-9_-]`；
   拉回的文件必须落在 `out_dir` 内），但**不要跑来源不明的配置或工作流**。
2. **`ssm_run.sh` 在远端以 root 执行任意命令**（AWS SSM `AWS-RunShellScript`）。执行前会回显调用者身份
   和命令并要求确认；被脚本/agent 非交互调用时必须显式 `SSM_RUN_YES=1`，否则拒绝执行。
   GPU 机当一次性实例用：最小权限 instance profile、不放长期凭据、用完就停。
3. **远端输出会进 agent 上下文**。不要在远端跑会回显凭据的命令；脚本回显远端日志时会对
   `AKIA…`/`token=`/`secret=` 做脱敏，但别指望它兜住一切。
4. **网络目标默认只允许回环地址**。`comfy_client.py --host` 和 `remote.comfy` 指向非本机地址时直接拒绝
   （本地文件、成片片段会被上传过去）；跨机请用 SSM/SSH 端口转发，确实要直连才设
   `COMFY_ALLOW_REMOTE_HOST=1` / `SFX_ALLOW_REMOTE_HOST=1`。

5. **路线 B 会把渲染帧发给 Cohub 上的模型**（看图审片）并在你的账号上扣积分。`cohub_api.py` 不打印、不落盘凭据；
   `make_assets.py gen` 有花费上限（`--max-cost`，默认 $3）；发布作品是公开动作，脚本和流程都要求先问用户。

本仓库不含模型权重、素材库和成片。路线 A 不会把你的代码或数据发往第三方；路线 B 只发往你自己的 Cohub 账号。

## 换题材要注意什么

方法论（九步、门槛、时间轴表）是通用的；`scrollkit` 里有几处是为中式题材写的，换题材要动：

| 情况 | 要改什么 |
|---|---|
| 片长不是 180 秒 | `DayNight` 默认是**绝对秒数**，做短片不传参会永远不入夜 → 用 `DayNight.for_duration(总秒数)` |
| 镜头速度不是 85.7 单位/秒 | `DistrictField(edge=420, warp=260)`、`SpritePicker(rep_r=360)` 要按秒换算（`edge ≈ 4 × speed / cos30`） |
| 非中式光源 | `lantern_mask` 的颜色判据默认认红灯笼 → 传 `color=LAMP_WARM`（火把/壁灯）或 `LAMP_WHITE`（路灯/窗光） |
| 非中文题字 | `InkItem.row()` 横排代替 `column()`；`draw_seal`（朱文方印）整体换掉 |
| 山水长卷 | 路线 A 的引擎没有地形；用**路线 B**（`compose.py` 按坐标摆山、坡岸、雾、水，`story.py` 做镜头与角色） |
| 室内叙事 | 两条路线都没有墙体剖切，这是重写级工作，不是改配置 |

详见 [source-analysis.md §5](references/source-analysis.md)（迁移清单）。字体在非 macOS 平台的坑见
[text.md §0](references/text.md)：找不到 CJK 字体会直接报错，不会静默把题诗画成空白。

## 仓库结构

```
SKILL.md                      入口：选路线、两条流程、门槛、文件索引
references/                   路线 A：九步 + 基础设施的细节文档（10 篇）+ route-comfyui.md（1.x 版入口正文）
references/neta/              路线 B：workflow、schema、art-notes、pitfalls，briefs/ 六份导演任务书模板
scripts/
  scrollkit.py                可复用零件：Iso/Camera、DistrictField、SpritePicker、InkItem、DayNight、lantern_mask
  scroll_demo.py              最小可运行骨架（stats / preview / render）
  comfy_client.py             ComfyUI 提交/等待/拉回/合成透明精灵/上传/释放显存
  contact_sheet.py            素材对照表
  tex_tile.py                 无缝贴图（bond/grid/soft/wrapx）
  frame_grid.py               成片抽帧拼图、跟拍条
  popcheck.py                 逐帧跳变检查
  sfx_mmaudio.py              配置驱动的音效流水线（plan/cut/run/tag/search/events/fetch/mix/auto）
  ssm_run.sh                  经 AWS SSM 在 GPU 机上执行命令（不开 22 端口）
  cohub_api.py                路线 B：Cohub 客户端（纯标准库，流式看图问答、出图、轮询）
  ask_director.py             路线 B：任务书 + 渲染帧 → 导演回答（并抽出 JSON）
  make_assets.py              路线 B：提示词库 → krea2 → birefnet，可续跑、有花费上限
  post_assets.py              路线 B：裁边、缩放、羽化被画布裁平的边、拆人物图集
  make_music.py               路线 B：Suno 自定义模式作曲；按故事情绪曲线挑 60 秒窗口
  compose.py / ground.py      路线 B：按坐标表 + 改稿指令画出静态长卷
  story.py                    路线 B：导演层（镜头、角色、雁阵、题签、山体分区染色、水纹、船尾水痕、配乐包络）
assets/
  districts.qingming.json     北宋都城的功能团、档案、用途组、亲和度、地标时间轴
  prompts.qingming.json       73 条精灵提示词 + 风格常量 + 编辑提示词 + 贴图提示词
  sfx_config.example.json     音效配置样例（场景、修正、标签、事件）
  example-qianli/             路线 B 范例：《一叶归舟》的提示词库、四段坐标表、改稿指令、导演层
evals/matrix.json             各场景应交付什么（Neta 技能注册表的测试声明）
.listing/                     Neta 技能注册表的展示卡片（标题、简介、方形封面）
docs/images/                  README 里的预览图
```

## 说明与致谢

- 预览图是本方法论产出的**原创渲染帧**，不是原画扫描件；《清明上河图》《紫禁城》作为题材与空间参考。
- 《紫禁城》案例的建筑平面与高度来自 **[OpenStreetMap](https://www.openstreetmap.org/copyright) 贡献者（ODbL）**。
- 素材由 ComfyUI 上的开源模型生成（Z-Image Turbo、Qwen-Image-Edit、BiRefNet 等）；
  音效由 **MMAudio** 生成，其权重为**非商用**许可——商用前请自行替换音源并核对许可。
- 《一叶归舟》以王希孟《千里江山图》（北宋，北京故宫博物院藏，已进入公有领域）为本；读原作用的高清扫描来自
  Wikimedia Commons。故事为动画原创，不代表原作内容。素材由 Krea 2 生成、BiRefNet 抠图，配乐由 Suno 生成，
  导演工作由 gpt-6.3-astra 完成（均经 Neta / Cohub 调用）。
- 本仓库只含方法论、脚本与配置，**不含模型权重、素材图库和成片**。

## 许可

代码与文档以 [MIT](LICENSE) 许可发布。预览图版权归作者所有，可在署名本仓库的前提下引用。

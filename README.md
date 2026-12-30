# ArtistYSM · 4.0-rc4

## 4.0-rc4 候选版

衣装先搭轮廓、开口和关节遮挡，布面细褶优先用贴图明暗表现。单袖去色后再与衣身合看，交回前重开副本确认默认贴图。

[宽袖与褶影取舍](ysm-character-craft/references/sleeve-mass.md) · [敞开外套的衣身与帽兜](ysm-character-craft/references/coat-order.md)。一轮开放练习与静态试摆，尚未游戏实测。首版多图集重开异常在独立副本修复，不能计入首次通过。

## 4.0-rc3 候选版

新增 [模型选择界面 GUI](ysm-character-craft/references/gui.md)、[中央垂发施工](ysm-character-craft/references/fringe-window.md)、[眼睛与脸部联调](ysm-character-craft/references/face-window.md)、[低密度风格化发色](ysm-character-craft/references/hair-values.md)。沿用 RC2 的 C 眼素体，补充[侧鬓反折与分层](ysm-character-craft/references/side-locks.md)，修正 UV 检查器在半格边界的浮点误报。

验证范围：同实例开放练习，前发实搭与独立绘色各一次。绘色前后几何、UV、骨组和动画一致，新增 222 面符合 1×。原灰模仍有额角共面、转头鬓尾穿肩等结构问题，不能视为整模通过。尚未验证跨角色稳定性或游戏菜单表现。

[下载主线源码](https://github.com/lyingice/ArtistYSM/archive/refs/heads/main.zip) · [查看发行版本](https://github.com/lyingice/ArtistYSM/releases)

面向 Blockbench 和 Yes Steve Model（YSM）的角色制作 Skill。用原生 Cube、Group 和逐面 UV，从角色辨识点、灰模轮廓一路检查到绘色、骨骼和动作。它是一套按需使用的教材和只读检查工具，不是自动生成器，也不是可直接安装进游戏的角色包。

**[打开 Skill 入口](ysm-character-craft/SKILL.md)** · [整模施工](ysm-character-craft/references/whole.md) · [整身联检](ysm-character-craft/references/integration.md) · [验收与返工](ysm-character-craft/references/review.md)

## 快速开始

解压后只需安装 `ysm-character-craft/`，不要把整个仓库放进技能目录。重启会话后，先用下面的只读示例确认能找到入口，再接入实际工程。

```text
/ysm-character-craft 只读检查这张角色设定，列出三个辨识点和第一批灰模要保留的轮廓。不修改工程。
/ysm-character-craft 快速模式：只检查当前副本的耳后露肤，保持脸、衣装和贴图不动。
/ysm-character-craft 高质量模式：根据原画制作可编辑灰模，分阶段复验，先不精绘、不打包。
```

默认只处理当前任务，涉及发型或裙体改形先做对应的开工练习，不自动启动整套回归。Blockbench 5.2.4、MCP Server 1.10.1 与 `ysm_modeling` 0.5.0 是实测组合，不代表最低版本要求。实际制作强制依赖 BSAM；插件不随包分发，确认缺失时由智能体按[安装与复验步骤](ysm-character-craft/references/bsam-setup.md)下载、校验并在权限内安装。只读分析不要求安装。见 [原生实操](ysm-character-craft/references/native05.md) 与 [工程保护](ysm-character-craft/references/mcp.md)。

## 安装与可选检查工具

将 `ysm-character-craft/` 整个目录放入支持 `SKILL.md` 的客户端技能目录，保持目录名和相对路径。以 ZCode 为例，可放到目标项目的 `.agents/skills/ysm-character-craft/`。如果已有同名版本，先备份并检查加载优先级。新会话中可用 `/ysm-character-craft` 指定调用。没有技能加载器也可以从入口按任务阅读。

实际编辑需要连接可用的 Blockbench MCP，并核对活动工程与操作权限。仅阅读教材不需要 Python；运行检查脚本建议使用 Python 3.10+、NumPy 和 Pillow。以下命令在仓库根目录运行：

```sh
python -m pip install numpy pillow
python -I ysm-character-craft/scripts/check_bbmodel.py "角色副本.bbmodel"
python -I ysm-character-craft/scripts/check_uv_budget.py "角色副本.bbmodel" --density 1 --padding 1 --occupancy
```

第二个示例用于单图集、逐面 UV 的面积估算。新增方块默认 1×（1 px/u），仅用户明确指定时改变倍率；原素体不自动重排。各脚本支持 `--help`，输入要求以对应章节为准。

## 这一版重点

| 遇到的问题 | 建议从这里开始 |
| --- | --- |
| 原画转方块后比例失真 | [开工卡](ysm-character-craft/references/00-start.md) → [比例对照](ysm-character-craft/references/P02.md) |
| 刘海挡眼、后角露肤 | [整头联检](ysm-character-craft/references/head.md) → [后枕包覆](ysm-character-craft/references/wrap.md) |
| 弯腰脱节、迈步碰裙、挎包挡腿 | [整身联检](ysm-character-craft/references/integration.md) → [裙摆](ysm-character-craft/references/skirt-motion.md) / [配饰](ysm-character-craft/references/accessories.md) |
| 共用色格、图集容量和跨面绘色 | [UV 定标](ysm-character-craft/references/uv.md) → [绘色差分](ysm-character-craft/references/paint-check.md) |
| 动画轨道与实际表现不同 | [原生动作检查](ysm-character-craft/references/track-check.md) → [交付验收](ysm-character-craft/references/delivery.md) |

![同一站姿下，弯腰时头肩误挂和正确跟随的对比](ysm-character-craft/references/images/follow.png)

## 4.0-rc2 候选规则

本版内置 C 眼型，留出更多脸颊和眼下空间。新版素体直接使用，不重复缩放、不批量改旧角色。新增可绘面默认 1×，同源副本的 `check_rc1.py` 增加逐面密度检查（保留原命令名）。实际制作先检查 BSAM，缺失时按权限安装并复验。

新角色默认从随包[第一代素体](ysm-character-craft/assets/第一代素体.bbmodel)的副本开始。显式不要素体或指定已有工程时按用户选择。默认锁定顶、侧、后九块发壳，只调色；前刘海同束宽厚各自极差不超过 0.1 模型单位；眉眼沿用原件，先调色，必要精修上限 25%。详见[保护范围、量法与只读检查](ysm-character-craft/references/base-rc1.md)。安装时保留 assets、references 和 scripts。此为候选版，不代表已通过新角色或游戏验收。

## V3.0.0 历史验证范围

- 增加 [整发层次](ysm-character-craft/references/hair-layers.md)、[前发转折](ysm-character-craft/references/fringe-turn.md)、[侧鬓脸框](ysm-character-craft/references/side-locks.md) 和 [袖裙分层](ysm-character-craft/references/layer-read.md) 教学。
- 补充 [低密度跨面绘色](ysm-character-craft/references/paint.md)、按批交接、颈角净空与 MCP 0.5 操作。五个新增只读工具分别检查侧面分区、色格、发面闭孔、分层贡献及交接差异。
- 已知限制：局部练习仍出现眉尾、耳下小缝和长鬓台阶；整面采样可能漏掉细缝。透明面、动态遮挡和特殊骨架应单独复核。错缝色稿示意是离线投影，不是原生三版绘色验收。

已做文字原创角色的全身灰模、局部像素试色和编辑器短动作练习。尚未验证完整角色精绘、不同环境下的自动触发及目标游戏版本的冷加载表现。静态检查、编辑器采样和游戏实测是三种不同证据。

公开版不附私人参考库、考试工程、测试截图或第三方模型。请使用自有或已获授权的素材。参与研究与评审前请阅读 [项目规约](AGENTS.md)。

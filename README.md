# Personal Skills

保存和维护个人安装的 9 个 Codex Skills。每个 Skill 都位于独立目录中，保留入口、脚本、参考资料、必要素材、测试及原有许可文件。此仓库计划作为 GitHub 私有仓库使用。

本次导入日期为 2026-12-09。来源为本机 `~/.codex/skills/` 中的个人安装目录；不包含系统内置 Skills、插件缓存、虚拟环境或任务临时输出。已导入文件与本地安装版本逐文件校验，原始快照见 [sources-lock.json](sources-lock.json)，来源和许可说明见 [SOURCES.md](SOURCES.md)。

## Skill 目录

| Skill | 功能 | 使用示例 |
| --- | --- | --- |
| [precision-image-editing](skills/precision-image-editing/SKILL.md) | 对工程、机械、产品和建筑照片进行精确局部编辑，验证非修改区域像素并输出修改图层、对比图及放大图 | 「使用 $precision-image-editing 调整照片中的支架连接位置，保留其他区域。」 |
| [frontend-design](skills/frontend-design/SKILL.md) | 设计和实现前端界面，确定布局、字体、配色与视觉风格 | 「使用 $frontend-design 为工作室设计作品集首页。」 |
| [dsh-plugin-development](skills/dsh-plugin-development/SKILL.md) | 开发和审查 DeepSeek Harness／Cordis 的 Host、Web Client 与 Desktop 插件 | 「使用 $dsh-plugin-development 审查这个 DSH 插件的兼容性。」 |
| [information-hierarchy](skills/information-hierarchy/SKILL.md) | 组织长文档和复杂信息，选择文字、表格、图示与信息层级 | 「使用 $information-hierarchy 重新组织这份技术方案。」 |
| [intent-modeling](skills/intent-modeling/SKILL.md) | 分析用户指令与实际目标，识别范围和歧义 | 「使用 $intent-modeling 梳理这项需求的目标和约束。」 |
| [llm-writing](skills/llm-writing/SKILL.md) | 撰写和修改面向人的内容，改善结构与表达，减少套话 | 「使用 $llm-writing 修改这份产品说明。」 |
| [tech-doc-style-chinese](skills/tech-doc-style-chinese/SKILL.md) | 规范中文技术文档、API 说明、界面文案和操作手册 | 「使用 $tech-doc-style-chinese 校对这份中文 API 文档。」 |
| [md-validation](skills/md-validation/SKILL.md) | 检查 Markdown 相对链接和 Mermaid 图表 | 「使用 $md-validation 检查文档中的链接和流程图。」 |
| [museon-cli](skills/museon-cli/SKILL.md) | 通过 Museon CLI 处理社交媒体调研、内容、账号、排期、发布和效果分析 | 「使用 $museon-cli 调研近期相关话题，整理候选内容。」 |

## 目录结构

```text
personal-skills/
├── README.md
├── SOURCES.md
├── VALIDATION.md
├── sources-lock.json
├── requirements-validation.txt
├── .gitignore
├── scripts/
│   └── validate_repository.py
└── skills/
    ├── dsh-plugin-development/
    ├── frontend-design/
    ├── information-hierarchy/
    ├── intent-modeling/
    ├── llm-writing/
    ├── md-validation/
    ├── museon-cli/
    ├── precision-image-editing/
    └── tech-doc-style-chinese/
```

## 使用与依赖

每个目录中的 `SKILL.md` 是入口。按任务读取入口，再读取它引用的说明或运行对应脚本。Skills 描述工作流程，不会自动提供所有外部服务连接或工具；例如 Museon 的账号授权、DSH 开发环境及图像处理依赖仍按各自 Skill 配置。

当前本机的 9 个 Skills 已安装，本次归档不覆盖安装目录。换电脑时，可以让 Skill 安装器从本仓库的 `skills/<名称>` 路径安装所需 Skill，或按目标宿主的安装规范复制整个 Skill 目录。私有仓库需要已授权的 GitHub 账号访问。

`precision-image-editing` 的 Python 依赖由它自己的 `requirements.txt` 和 `requirements-dev.txt` 固定；虚拟环境不入库。仓库验证环境可按以下方式创建，验证命令从仓库根目录执行：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-validation.txt
.venv/bin/python scripts/validate_repository.py --snapshot
.venv/bin/python -m pytest skills/precision-image-editing/tests -q
.venv/bin/python -m unittest discover -s skills/tech-doc-style-chinese/tests -v
```

验证环境使用 Python 3.9–3.12。导入时的验证结果和实际覆盖范围见 [VALIDATION.md](VALIDATION.md)。

## 维护方式

以此仓库中的文件为维护源：修改 Skill → 执行相应验证 → 更新本机安装副本 → 提交并推送。每次只提交已审阅的改动，不将虚拟环境、账号凭据或任务照片混入 Skill 源码。

`sources-lock.json` 是首次导入快照，后续自主修改不应重新生成它来掩盖差异。日常检查运行 `python scripts/validate_repository.py`；需要与首次导入逐字节比较时加 `--snapshot`。新的上游同步应另行记录日期、来源版本和变更，保留 Git 历史。

`tech-doc-style-chinese/.github/workflows/skill-lint.yml` 作为原始 Skill 文件保留；它位于子目录中，不会成为本仓库根目录的 GitHub Actions 工作流。本次未额外启用云端工作流。

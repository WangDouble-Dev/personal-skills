# 来源与许可记录

本仓库收录的是 2026-12-09 本机已安装版本的快照。源目录为 `~/.codex/skills/<名称>`。9 个源目录均未携带 Git 元数据，因此无法从本机确认上游提交号或原始安装日期；此处不将抓取当天的上游主分支冒充已安装版本。

逐文件 SHA-256 和大小记录在 [sources-lock.json](sources-lock.json)。本次未改写 Skill 文件内容；新增的仓库说明、忽略规则和验证脚本位于仓库根目录及根目录的 `scripts/` 中。

| Skill | 已确认的来源证据 | 作者或上游版本 | 原有许可 |
| --- | --- | --- | --- |
| [dsh-plugin-development](skills/dsh-plugin-development/SKILL.md) | 本机安装快照；入口引用 [DSH 开发文档](https://deepseek-harness.github.io/deepseek-harness/develop/basic/) | Skill 作者及发布仓库未确认；产品文档不是 Skill 来源证明 | 本地未附许可文件 |
| [frontend-design](skills/frontend-design/SKILL.md) | 本机安装快照；入口明确指向随附 `LICENSE.txt` | 作者、原始发布仓库及上游提交未确认 | 保留 [Apache-2.0 许可文本](skills/frontend-design/LICENSE.txt) |
| [information-hierarchy](skills/information-hierarchy/SKILL.md) | 本机安装快照；正文列出 NN/g 信息阅读与渐进披露参考资料 | Skill 作者及发布仓库未确认；引用文章是参考资料 | 本地未附许可文件 |
| [intent-modeling](skills/intent-modeling/SKILL.md) | 本机安装快照 | 作者、发布仓库和上游版本未确认 | 本地未附许可文件 |
| [llm-writing](skills/llm-writing/SKILL.md) | 本机安装快照；依赖本仓库中的 intent-modeling 与 information-hierarchy | 作者、发布仓库和上游版本未确认 | 本地未附许可文件 |
| [md-validation](skills/md-validation/SKILL.md) | 本机安装快照，包含 Mermaid 参考资料 | 作者、发布仓库和上游版本未确认 | 本地未附许可文件 |
| [museon-cli](skills/museon-cli/SKILL.md) | 本机安装快照；入口引用 [Museon CLI](https://github.com/Museon-AI/museon-cli) v0.5.9 的安装地址 | v0.5.9 是引用的工具版本，不等于 Skill 的发布版本；Skill 作者未确认 | 本地未附许可文件 |
| [precision-image-editing](skills/precision-image-editing/SKILL.md) | 2026-12-09 根据用户需求在 Codex 中创建，并安装到个人目录 | 本地自建版本；本次导入未重新生成或改写 | 未另行指定开源许可；依赖及参考项目说明见 [调研记录](skills/precision-image-editing/references/sources.md) |
| [tech-doc-style-chinese](skills/tech-doc-style-chinese/SKILL.md) | 本地 README 明确指向 [Fenng/tech-doc-style-chinese](https://github.com/Fenng/tech-doc-style-chinese)，入口及许可包含作者信息 | Fenng；本地没有可确认的上游提交号或 Release 标记 | 保留 [MIT License](skills/tech-doc-style-chinese/LICENSE)，Copyright © 2026 Fenng |

## 许可边界

本仓库作为私有归档，不为全部内容统一添加新的开源许可。已附带的作者声明和许可文件完整保留；「未附许可文件」表示当前快照中没有发现许可文件，不表示内容属于公有领域或已获再许可。

依赖库和工具没有被打包进仓库。虚拟环境、缓存、第三方安装包及账号配置均未导入。若后续公开分发，应以各 Skill 和依赖实际适用的许可为准。

## 后续来源更新

确认来源时，记录实际取得的仓库地址、具体提交或 Release、获取日期以及本地改动。无法确认的信息继续保持「未确认」，不要根据相似名称或相近内容推断作者。

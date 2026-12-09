---
name: dsh-plugin-development
description: 开发、扩展或审查 DeepSeek Harness（DSH/Cordis）的 Host、Web Client 与 Desktop 兼容插件；按现行公开接口和生态约定实现。不要用于 Codex 插件。
---

# DSH 插件开发

把插件做成能与其他 DSH 插件共同安装、卸载和升级的独立贡献。先确认用户要扩展的是 Host 能力、Web 界面，还是 Desktop 专用功能；不要因为运行在 Desktop 中，就默认需要 Electron 接口。

## 先核对契约

开发前核对目标安装版本及最新的[第一个插件](https://deepseek-harness.github.io/deepseek-harness/develop/basic/)、[打包与安装](https://deepseek-harness.github.io/deepseek-harness/develop/basic/publish)、[Web Client Slots](https://deepseek-harness.github.io/deepseek-harness/en/reference/subsystems/slots)、[Client Modules](https://deepseek-harness.github.io/deepseek-harness/en/reference/subsystems/client-modules)、[Desktop 插件开发](https://github.com/anywhere-labs/dsh-desktop/blob/master/docs/plugin-development.md)和[生态倡议](https://github.com/anywhere-labs/dsh-desktop/blob/master/docs/plugin-ecosystem.md)。文档、安装包和当前运行版本不一致时，查清差异并说明兼容范围。Community Fabric 的 manifest/capability/event 仍是 RFC Draft，不能当作已经可用的运行时接口。

## 生态约定

- **组合优先**：通过公开 slot、service、Remote、route 和 bundle/patch 增加能力。不要修改上游源码、插入 DOM 到别的插件界面、覆盖其他插件的内部实现，或依赖 Electron BrowserWindow、私有 helper、shim 等 Desktop 内部对象。
- **声明清晰**：声明实际所需的 Host inject、Client dsh.client.inject 和目标 slot；避免依赖启动顺序或全局对象的偶然存在。调用 ctx.slots.inject(slot, callback) 以跟随该 slot 所有者的声明生命周期；用 ctx.effect() 清理自己持有的资源。
- **兼容优先**：查看 slot 的基数、作用域、owner props、现有占用者和替换风险。添加入口时用独立的 list id 或 keyed key；重用既有 cell 是替换行为，只在用户明确需要时做。不要假设截图中每个位置都有公开插槽；无插槽时说明最接近的可扩展位置或所需上游改动。
- **边界真实**：Renderer 不直接调用 Desktop Host service；跨端使用公开 DSH Web route、RPC/Remote 与 Client 机制。不要把同进程插件描述为权限隔离沙箱，也不要把草案或市场愿景写成当前发布要求。

## 落地与验证

普通插件导出 apply(ctx)，所需 service 通过 inject 声明。可安装 bundle 用 package.json 的 dsh.bundle.patch 指向自己的 patch，patch 用包名引用发布入口；Web 插件另声明 dsh.client 和已构建的 exports["./client"]，按当前 Client Modules 格式产出浏览器 bundle。把本地 --patch 与可分发 bundle 区分开。涉及 Desktop 管理操作时先读公开 service contract，不要把 Desktop 托管 profile 当成普通 CLI profile。

验证实际所需层级：关键逻辑与卸载生命周期、隔离 profile 的配置组合、Web boot graph 中的 Client 包、浏览器里可见且可操作的界面，以及目标 Desktop 版本中的行为。boot graph 出现只证明模块被发现，不能代替界面验收。准确报告未验证的层级。

本次 Excel 工作区入口的具体取舍、配置层和 Desktop 注意事项见[实践记录](references/field-notes.md)；只有做类似侧边栏/文件浏览插件时才需要读它。

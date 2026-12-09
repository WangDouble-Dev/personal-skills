# DSH 插件实践记录：工作区 Excel 入口

这份记录区分**公开契约**与**本机案例**，供开发类似 Web UI / 工作区文件插件时参考；按目标版本重新核对接口。案例源码位于 /Users/double/buyer/plugins/dsh-excel-workspace-tab，不是通用脚手架。

## 公开契约：组合、打包与 Client

- Host 插件是 Cordis 插件，导出 apply(ctx)；依赖的 service 用 inject 声明。注册到 ctx 的能力跟随生命周期；自行持有的定时器、连接等用 ctx.effect() 返回清理函数。[第一个插件](https://deepseek-harness.github.io/deepseek-harness/develop/basic/)
- dsh.bundle 是包贡献的配置层；dsh.profile 是用户的组合清单，两者不是同一个东西。包的 cordis.patch.yml 使用包名定位安装的插件。开发用的 --patch 引用本地源码时需绝对路径；patch 文件所在目录不改变 Loader 的模块解析基准。[打包与安装](https://deepseek-harness.github.io/deepseek-harness/develop/basic/publish)
- 配置依次叠加 bundle、profile 自身 patch、home patch、命令行 --patch。覆盖一行时，其 config 整体替换，不做深度合并。避免为增加一处 UI 就覆盖官方行，导致其他插件或用户配置失效。[打包与安装](https://deepseek-harness.github.io/deepseek-harness/develop/basic/publish)
- 有浏览器界面的包需要 dsh.client: { platform: "web", inject: [...] } 和已构建的 ./client export。Client Modules 从活跃 Loader 行扫描包元数据，建立 boot graph 并供应 bundle。浏览器 bundle 要符合当前 lazy-CJS 模块格式；不要把 Node ESM 源文件原样指向 ./client。[Client Modules](https://deepseek-harness.github.io/deepseek-harness/en/reference/subsystems/client-modules)
- Slot 的 owner 声明决定它何时存在。其他插件向该 slot 注册时使用 ctx.slots.inject，跟随 owner 重新挂载和清理。用当前版本的 slot catalog / cordis_inspect what:"client" 查真实 key、基数、scope、props、占用和替换风险；sidebar.panellist 是列表入口，main 是 keyed 页面，截图所示“新会话”按钮内部没有已公开的插槽。[Web Client Slots](https://deepseek-harness.github.io/deepseek-harness/en/reference/subsystems/slots)

## 公开契约：Desktop 的边界

普通 DSH 插件应尽量复用于 CLI、Web、Desktop。Desktop 提供的公开 Host service 是 desktopProfiles 和 desktopPnpm，Renderer 不能直接读取它们；只在 Desktop 中运行的 Host 功能可以声明 required injection。跨 Desktop/普通 Web 的插件按官方指南检测可用性，并让两项 service 的嵌套 injection 一同受 generation 生命周期管理。不要用命令行参数、URL、DSH_HOME 猜 Desktop 当前 profile，也不要依赖 desktopRuntime、Electron 对象或其他私有实现。[Desktop 插件开发](https://github.com/anywhere-labs/dsh-desktop/blob/master/docs/plugin-development.md)

仅在**插件自身实现包管理功能**时，才需要 desktopPnpm 的 operation/recovery 细则：非安装操作用 runPlugin，安装用带持久 receipt 的 installPlugin，本地构建可用 run；operation 要消耗输出流、设超时、检查退出码与 signal，卸载时取消并等待。普通功能插件不需要为此注入 Desktop service。具体签名与失败语义以当前 service contract 为准。[Desktop 插件开发](https://github.com/anywhere-labs/dsh-desktop/blob/master/docs/plugin-development.md)

## 本机案例与可迁移的教训

本次 dsh-excel-workspace-tab 在 DSH Desktop 0.1.5-rc.2 中，以 sidebar.panellist 增加“Excel 表格”入口，以相同标识的 main keyed 页显示内容。用户圈出的区域是“新会话”按钮的一部分，公开扩展点能达到的位置是该按钮下方；不能宣称已经把按钮内部改成 tab。该 UI 选择来自具体需求，不是所有插件都该占用主面板。

插件使用当前会话的工作目录和公开 workspaceFiles.list 只读 Remote 递归找 .xlsx、.xls、.xlsm、.xlsb；排除 ~$ 临时锁文件，切换会话时取消旧请求，显示空状态、读取失败和目录条目被截断的提示。若用户要求“预览表格内容”，单列文件名并不满足，需要另行选择公开文件读取与显示契约。

单席位 Slot 可用不同 `priority` shadow，较低值渲染，但 `children` 同时承担声明和渲染授权：shadow 注册不能渲染由官方占用者声明的子 Slot；重复声明相同 `children` 又会被运行时拒绝。因此，`sidebar` shadow 只适合不复用官方子 Slot 的完整替换，不能用来一边替换外壳、一边继续渲染官方 `sidebar.brand.*`、`sidebar.panellist`、`sidebar.workspaces` 和设置席位。目标 Desktop 2.0.10 的实测还表明，给 `ui-sidebar` Loader 行设置 `disabled: true` 并不能据此断言浏览器侧注册消失。当前公开侧边栏在硬编码的“新会话”和工作区之间没有添加入口的 Slot；要把二者做成并列导航，需要上游新增类似 `sidebar.navigation` 的 owner Slot，或明确接受会隐藏官方侧边栏子功能的完整替换。配置合成和 boot graph 都不能代替 Renderer 与真实画面验收。

本机 Desktop 的 desktop profile 由 Electron 托管，普通 dsh --profile desktop 不可用；此前为本地试用，在其 cordis.patch.yml 添加绝对路径 Loader 行。这是机器本地接入方式，不是插件包的分发安装流程。向其他用户交付仍应核对 bundle metadata、构建产物及目标 Desktop 的安装路径；不要把 profile 里的绝对路径写进发布包。

本次已通过三项单元测试，并在隔离的 Web profile 中确认 Host 行和 Client boot graph 出现；当时未直接观察目标 Desktop 窗口的真实 UI。因此“已进入 boot graph”与“按钮能点、列表能刷新、卸载后不留残影”是不同验收层级。后续开发至少用有文件、无文件、权限失败/截断、切换会话等真实场景检查界面，说明任何未做的目标环境验收。

生态倡议的三条主线是组合优先、声明清晰、兼容优先；它是活文档。Community Fabric 的 manifest/capability/event 仍是 Draft；插件市场尚在设计中，不能据此承诺现在已有安装器或权限沙箱。[生态倡议](https://github.com/anywhere-labs/dsh-desktop/blob/master/docs/plugin-ecosystem.md)

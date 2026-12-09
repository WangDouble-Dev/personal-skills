# 开源调研与复用说明

调研日期：2026-12-09。以下为实际读取的上游 Skill、实现和官方库文档；链接中的主分支与在线文档可能更新。运行依赖版本固定在 `requirements.txt`，不以在线文档的最新版本号替代测试版本。

| 来源 | 调研结论 | 本 Skill 的采用方式 |
| --- | --- | --- |
| [jlouage/Image-Editing-Claude-Skill](https://github.com/jlouage/Image-Editing-Claude-Skill/blob/main/.claude/skills/image-editing/SKILL.md) 及其 [Python 实现](https://github.com/jlouage/Image-Editing-Claude-Skill/blob/main/.claude/skills/image-editing/scripts/image_edit.py) | Pillow/NumPy 常规编辑 CLI，提供透明处理、差异图和 JSON 输出 | 参考可执行工具与 JSON 结果的组织方式；直接依赖成熟库，没有整包引入或复制上游脚本 |
| [OpenAI imagegen Skill](https://github.com/openai/skills/blob/main/skills/.system/imagegen/SKILL.md) | 生成与编辑工作流区分输入角色并要求检查图片 | 仅作为缺少局部素材时的流程参考，不继承生成式编辑优先的路线，不增加 API 封装 |
| [OpenCV 几何变换](https://docs.opencv.org/4.x/da/d6e/tutorial_py_geometric_transformations.html) | 仿射与透视变换使用不同矩阵 | 直接调用 `getAffineTransform`、`getPerspectiveTransform`、`warpAffine`、`warpPerspective` |
| [OpenCV 传统局部修复](https://docs.opencv.org/4.x/df/d3d/tutorial_py_inpainting.html) | 提供 Telea 与 Navier–Stokes 修复 | 直接调用 `inpaint`，再受边界遮罩合成，不自行实现修复算法 |
| [OpenCV 模板匹配](https://docs.opencv.org/4.x/d4/dc6/tutorial_py_template_matching.html) | 返回同尺度模板的匹配位置和分数 | 直接调用 `matchTemplate`，仅输出定位候选，不当作语义识别 |
| [Pillow ImageOps](https://pillow.readthedocs.io/en/stable/reference/ImageOps.html) | 提供 EXIF 方向处理 | 直接调用 `exif_transpose`；读写、Alpha 合成和 ICC 转换也复用 Pillow |

## 不直接复用的行为

读取到的 jlouage 差异函数会自动缩放待比较图，并以超过 10 的通道差统计变化；这不满足本任务的严格区域保真要求。它的差异放大还在 uint8 上计算，不适合本 Skill 的数值检查。因此这里实现的是边界约束与验证编排，图像算法仍调用成熟库。

本实现增加的代码集中在任务特有的职责：独立允许遮罩、保护区域、预乘 Alpha 的变换编排、来源哈希、原图只读、保存后复读、逐像素验证、图层可回放和视觉验收记录。它不自行实现几何插值、色彩空间变换或修复算法。

## 来源与许可

jlouage 项目提供 [MIT 许可](https://github.com/jlouage/Image-Editing-Claude-Skill/blob/main/LICENSE)。此包未复制其实现或提示全文，也未复制 OpenAI Skill 的脚本。Pillow、NumPy 与 OpenCV 以 Python 依赖安装，不内嵌其源代码；分发依赖二进制时应同时保留对应发行包的许可文件。

已固定并实测：NumPy 1.26.4、Pillow 11.3.0、opencv-python-headless 4.11.0.86。测试依赖单列于 `requirements-dev.txt`。新增版本须重跑测试和实际图片验收，不能只更新版本号。

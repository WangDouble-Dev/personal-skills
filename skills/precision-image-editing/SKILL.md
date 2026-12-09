---
name: precision-image-editing
description: 使用 Python、OpenCV、Pillow 和 NumPy 对工程现场、机械设备、产品及建筑照片进行精确局部编辑，包括坐标或圈选定位、参考素材合成、连接结构调整和非修改区域逐像素验证。适用于必须保留原图无关区域的编辑；不用于从零生成整图或全图风格重绘。
---

# 精确局部图像编辑

以不可变原图为底图，通过确定性局部操作完成修改。Agent 根据任务选择技术并编写可重放的 JSON 配方；脚本负责执行和数值验证。空间结构判断与视觉验收由实际查看图片完成，不能由进程退出码替代。

## 执行约束

- 优先复用本 Skill 的 Python 脚本及 OpenCV/Pillow/NumPy 算法。不要直接生成式重绘整图。
- 在执行前确定允许修改区域、保护区域及关键检查位置。允许区域独立于最终差异图；不能根据已经发生的改动反推边界，不能扩大边界来掩盖越界。
- 原文件只读，保留原始 SHA-256。所有操作从同一规范化底图复制；底图规范为 EXIF 方向校正后的 8 位 sRGB。最终 PNG 与该底图比较，不承诺 JPEG 压缩字节、元数据或色彩转换前编码值一致。
- 非修改区域必须逐像素完全一致，容差为 0。羽化、阴影、插值、修复都受允许区域约束；遮挡前景和文字标识可列为保护区域。
- 移动物体包含旧位置修复、新位置合成、接触阴影与遮挡处理。不得仅贴上新物体而遗留旧物体。
- 必须读取保存后的完整图、对比图、遮罩预览及关键放大图。自动像素检查与实际视觉检查都通过，才报告完成。

## 工作流程

1. 读取原图及参考图，区分底图、圈选标注图、素材图和示意图。按 [工作流程与技术选择](references/workflow.md) 定位目标，并记录坐标映射；标注图不能充当干净底图。
2. 修改连接关系时，先记录物体、前后顺序、接触面、遮挡、透视方向、锚点和验收条件。无法从图像判断且会改变结果的关系才询问用户；其他部分继续执行。
3. 按 [配方与 API](references/recipe.md) 选择局部遮罩、纹理提取、图层合成、仿射/透视变换、颜色匹配、阴影或局部修复。先检查遮罩覆盖是否合理，再运行配方。
4. 导出到新的结果目录。执行 `verify`；读取实际图片，按 [验收与修正](references/validation.md) 检查关键结构、边缘、光照及未改区域。填写真实检查记录，再运行 `review`。
5. 检查失败时修正具体原因，从不可变底图重跑到新目录。默认最多修正 3 轮；仍有问题时交付明确标注为「未通过」的结果、失败项与所需补充信息。不要把失败记录改成通过或声称达到未验证效果。

## 运行

在 Skill 目录中运行；`python3` 需为 Python 3.9–3.12。依赖首次安装需要网络，编辑和测试不调用网络或 AI API。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python scripts/make_example.py --out /path/to/new-example
.venv/bin/python scripts/edit.py render --recipe /path/to/new-example/recipe.json --out /path/to/new-result
.venv/bin/python scripts/edit.py verify --bundle /path/to/new-result
.venv/bin/python -m pytest tests -q
```

`render` 成功只表示 `pixel_pass_visual_pending`。真实任务可仅安装 `requirements.txt`。复现时保留输入、配方、版本和素材哈希；跨平台结果仍须重新验证，不承诺所有 OpenCV 构建逐字节一致。

## 局部生成素材

仅在原图纹理、参考素材、几何处理或传统修复无法提供所需内容时采用。先说明缺少的素材，生成最小必要局部素材并保存原始生成结果、生成参数和哈希；之后使用 `patch`、明确遮罩和原图合成。生成模型的遮罩或「保留原图」指令不构成像素保证。可用时使用宿主的图像生成工具，不自行封装新 API 客户端；工具不可用时如实报告素材缺口。详细边界见 [工作流程](references/workflow.md#局部生成回退)。

## 交付

必须包含 `final.png` 完整图、`edit-layer.png` 透明修改层、`comparison.png` 前后对比、`zoom-*.png` 关键部位放大图及 `report.json` 验证报告。保留 `base.png`、允许/保护遮罩、各操作图层、配方和差异图用于重放与排错。

透明修改层是带二值 Alpha 的最终差异覆盖层，可精确重现最终图；柔边与半透明细节已经烘焙到差异像素中。需要继续编辑时使用保留的 `operation-*.png` 独立操作图层。

开源调研、复用选择与限制见 [来源与实现依据](references/sources.md)。

# 配方与 Python API

所有文件路径相对配方文件所在目录解析，也接受绝对路径。结果中的 `recipe-original.json` 保留原始配方，`recipe.json` 将输入路径解析为绝对路径，可直接用于本机重放。迁移任务时一并复制输入并更新路径后重新运行。输出目录必须不存在，避免覆盖原图或已有结果。

## 最小配方

以下示例适用于宽高至少为 180×140 的不透明照片；实际任务需按原图修改坐标。

```json
{
  "version": 1,
  "source": "source.png",
  "intent": "轻微提亮选中的面板，保留其他区域",
  "localization": {"method": "用户提供像素框", "coordinate_space": "EXIF 校正后的原图"},
  "allowed": {"rect": [40, 40, 160, 120]},
  "protected": [],
  "structure": {"connection_change": false},
  "operations": [
    {"type": "color", "mask": {"rect": [50, 50, 150, 110]}, "gain": [1.04, 1.04, 1.04], "feather": 2}
  ],
  "rois": [{"name": "面板边缘", "box": [30, 30, 170, 130], "scale": 4}]
}
```

## 坐标与遮罩

- 坐标原点在左上角，x 向右、y 向下，单位为原图像素。矩形采用 `[x0,y0,x1,y1)` 半开区间；多边形顶点是整数像素坐标，边界像素包含在内。
- `rect`、`ellipse`：值为半开包围盒。`ellipse` 表示填充椭圆；不是圈线。
- `polygon`：至少三个有效顶点，按边界顺序给出；不得自交。复杂多区域/带孔形状使用 L 遮罩。
- `mask`：路径指向方向已校正、与画布同尺寸的单通道 L 图片。0 保留、255 修改，操作遮罩的灰度控制覆盖率。允许/保护遮罩中任何非零值都视为选中，应提供干净的二值边界。
- 一个区域只能含上述一个键。`allowed` 为单一区域；不连通范围使用 L 遮罩。`protected` 是区域数组，在 `allowed` 中扣除。
- 每步 `mask` 必须在有效允许范围内；触碰保护像素直接报错。`feather` 为向内收敛的高斯标准差，不能扩大编辑范围。
- `shadow` 特殊：偏移/模糊可扩展到预先声明的允许区域内，最终严格截断。若阴影被边界截出硬边，应检查授权范围是否足够，不能默认扩区。

## 操作参数

所有操作共有 `type`、`mask`；可选 `opacity`（0–1，默认 1）、`feather`（非负像素标准差，默认 0）、`note`。未知操作字段报错，每一步没有改变像素也报错。

### patch：素材或纹理合成

```json
{
  "type": "patch",
  "source": "reference.png",
  "source_mask": {"polygon": [[10, 10], [89, 10], [89, 49], [10, 49]]},
  "crop": [10, 10, 90, 50],
  "mode": "perspective",
  "src_points": [[0, 0], [79, 0], [79, 39], [0, 39]],
  "dst_points": [[100, 100], [220, 90], [225, 150], [98, 160]],
  "mask": {"polygon": [[100, 100], [220, 90], [225, 150], [98, 160]]},
  "color_match": {"target": {"rect": [240, 100, 280, 150]}, "strength": 0.4}
}
```

`source: "base"` 从不可变底图提取纹理；其他值读取参考图。`source_mask` 作用于完整素材，之后才 `crop`。`src_points` 是裁剪后局部坐标，`dst_points` 是底图全局坐标，二者一一对应。仿射需要 3 对非共线点；透视需要 4 对同序凸四边形点。变换不能穿过投影无穷远；无效矩阵会拒绝。

素材 Alpha 与操作遮罩相乘，使用预乘 Alpha 的 OpenCV 插值防止边缘污染。单张面不能代表非平面物体的全部透视。素材不可见区域是透明的，不能自动填充新纹理。

`color_match` 将有效素材（Alpha > 0.5）与当前画布 `target` 采样区在 LAB 空间匹配均值和标准差；增益限制在 0.5–2，`strength` 为 0–1，默认 1。两侧至少 4 个采样像素。颜色匹配是统计工具，不能识别材质或自动判断光照。

### color：局部颜色调整

`gain` 为三个 RGB 乘数，默认 `[1,1,1]`；`bias` 为三个 RGB 加数，默认 `[0,0,0]`，结果截到 0–255。也可使用与 `patch` 相同的 `color_match`，参考区域只用于采样，不会因此被修改。先 gain/bias，后 LAB 匹配，最后遮罩混合。

### inpaint：局部传统修复

`method` 为 `telea`（默认）或 `ns`，`radius` 为 0.1–100 像素（默认 3）。遮罩内非零像素都作为缺损参与 OpenCV 修复，再通过原灰度/羽化遮罩合成。修复需要遮罩外上下文。对规则构件或重复细节优先用真实纹理贴片；不能将修复算法生成的细节当作事实。

### shadow：局部阴影图层

`mask` 为阴影初始形状，`offset` 为 `[dx,dy]`（默认 `[0,0]`），`sigma` 为 0–1000 的高斯模糊标准差（默认 2），`color` 为 0–255 RGB（默认黑色）。用 `opacity` 控制强度。阴影在新物体之前合成；真实接触阴影可拆成窄暗层与宽软层。

## 验证与检查记录

`rois` 至少一项，每项包含 `name`、合法 `box` 与可选放大倍数 `scale`（整数 2–8，默认 4）。连接变化的每个接点、旧位置修复和复杂遮挡边界都应有独立 ROI。

```bash
python scripts/edit.py verify --bundle /path/to/result
python scripts/edit.py review --bundle /path/to/result --record /path/to/visual-review.json
```

`verify` 返回数值验收、哈希检查和视觉状态。数值失败退出码为 2；数值成功退出 0 不代表视觉通过。`review` 需要按 `review-template.json` 填写真实查看记录；失败状态退出码为 2。详见 [验收说明](validation.md)。

## Python 模块

`scripts/precision/` 可通过把 `scripts` 加入 `PYTHONPATH` 导入。所有像素数组使用 RGB/RGBA 顺序，8 位无符号整数；OpenCV 需要 BGR 的位置在内部显式转换。

| 模块 | 可复用入口 | 作用 |
| --- | --- | --- |
| `io` | `read_image`、`save_png`、`Inputs` | 方向/ICC 规范化、无损保存、输入哈希 |
| `masks` | `region`、`bounded_alpha` | 区域构建、边界校验、向内羽化 |
| `ops` | `transform`、`warp_rgba`、`match_color`、`apply_operation` | 几何、透明纹理、颜色、阴影与修复 |
| `pipeline` | `render` | 配方执行与交付包 |
| `verify` | `pixel_check`、`verify_bundle`、`accept_review` | 精确像素检查、保存后复读与视觉记录 |

自定义操作时不要绕开 `allowed` 和验证器。直接调用底层 API 的调用者负责输入检查；完整不变量由 `render` 工作流提供。

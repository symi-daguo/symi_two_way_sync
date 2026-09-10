# SYMI 双向同步

Home Assistant 自定义集成：在任意两个（或多个）已存在的实体之间做**可靠双向状态同步**。

当前版本：**1.0.4**

> 官方 [KNX 集成](https://www.home-assistant.io/integrations/knx/) 负责网关与组地址；本集成只同步 HA 实体（含 KNX 实体与其它平台实体），不重复对接 KNX 总线。

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=symi-daguo&repository=symi_two_way_sync&category=integration)

## 特点

- **Origin 戳记防死循环** + 防抖队列 + 每实体写锁
- **灯光颜色互斥**：按 `color_mode` 只下发一种颜色描述符
- **覆盖 KNX 主流可写实体**：灯光 / 开关 / 窗帘 / 温控(地暖空调) / 新风(风扇) / 场景 / 数值 / 选择 / 文本 / 按钮 等
- **中文配置界面** + 设备页官方 `switch` 测试控件（可见状态）
- **HACS 就绪**：`hacs.json`、根目录 `brand/` 图标、hassfest / HACS CI、GitHub Release

## 支持同步的实体类型

| 类型 | 域名 | 同步内容 |
|------|------|----------|
| 灯光 | `light` | 开关、亮度、单一色温/颜色、效果 |
| 开关 | `switch` / `input_boolean` | 开/关 |
| 窗帘 | `cover` | 开合、位置、倾角 |
| 温控 / 地暖 / 空调 | `climate` | HVAC 模式、设定温度、风速、摆风 |
| 新风 / 风扇 | `fan` | 开关、百分比风速、预设 |
| 场景 | `scene` | 触发激活 |
| 数值 | `number` / `input_number` | 数值（可与 climate 设定温度互转） |
| 选择 | `select` / `input_select` | 选项 |
| 文本 | `text` / `input_text` | 文本 |
| 按钮 | `button` | 按下（可联动场景/脚本） |
| 其它 | `lock` / `valve` / `humidifier` / `water_heater` / `media_player` / `vacuum` / `siren` / `script` / `automation` | 对应服务 |

只读类（`sensor` / `binary_sensor` / `weather`）不参与双向写入。

同类实体同步完整属性；跨域时在可切换域之间同步开/关（例如墙开 ↔ 灯）。

## 安装（HACS）

### 自定义存储库（立即可用）

1. HACS → 集成 → ⋮ → 自定义存储库  
2. 仓库：`https://github.com/symi-daguo/symi_two_way_sync`  
3. 类别：**Integration**  
4. 搜索 **SYMI 双向同步** → 下载 → 重启 Home Assistant  

或使用 My 链接：[打开 HACS 添加本仓库](https://my.home-assistant.io/redirect/hacs_repository/?owner=symi-daguo&repository=symi_two_way_sync&category=integration)

### 手动安装

将 `custom_components/symi_two_way_sync` 复制到 HA 的 `custom_components/` 后重启。

## 使用

1. **设置 → 设备与服务 → 添加集成** →「SYMI 双向同步」  
2. 选择至少两个实体（例如 KNX 窗帘 ↔ 其它窗帘，KNX 温控 ↔ Wi‑Fi 温控）  
3. 打开该同步组**设备**页：每个成员对应一个开关，可查看状态并测试同步  

## 服务

| 服务 | 说明 |
|------|------|
| `symi_two_way_sync.reload` | 重载全部同步组 |
| `symi_two_way_sync.describe` | 将队列 / 回环缓存状态写入日志 |

## Brand 图标尺寸

符合 Home Assistant brands / HACS 检查：

| 文件 | 尺寸 |
|------|------|
| `brand/icon.png` | 256×256 |
| `brand/icon@2x.png` | 512×512 |
| `brand/logo.png` | 640×640 |
| `brand/logo@2x.png` | 1280×1280 |

## 版本

`1.0.0` → … → **1.0.4**

### 1.0.4

- 补齐 KNX 主流域：`text` / `button`，强化 climate / fan / scene / cover
- climate↔number 设定温度互转；场景/按钮触发联动
- 根目录 `brand/` 与规范尺寸 logo，完善 HACS 收录材料

### 1.0.3

- 灯光按 `color_mode` 提取；清理旧 button 残留说明

### 1.0.2

- 设备页改为官方 switch 测试控件；修复灯光 Color descriptors

## 要求

- Home Assistant ≥ 2024.12

## License

MIT

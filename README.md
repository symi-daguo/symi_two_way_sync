# SYMI 双向同步

Home Assistant 自定义集成：在任意两个（或多个）已存在的实体之间做**可靠双向状态同步**。

当前版本：**1.0.4**

> 官方 [KNX 集成](https://www.home-assistant.io/integrations/knx/) 负责网关与组地址；本集成只同步 HA 实体（含 KNX 实体与其它平台实体），不重复对接 KNX 总线。

## 特点

- **Origin 戳记防死循环** + 防抖队列 + 每实体写锁
- **灯光颜色互斥**：按 `color_mode` 只下发一种颜色描述符
- **KNX 可写平台对齐**：灯光 / 开关 / 窗帘 / 温控(地暖/空调) / 新风(风扇) / 场景 / 数值 / 选择 / 文本 / 按钮 等
- **设备页官方 switch 测试**：可见 on/off，操作真实实体
- **全中文配置**，HACS 就绪（含 `brand/` 本地图标）

## 支持的实体类型（与 KNX 可写平台对齐）

| 类型 | Domain | 同步内容 |
|------|--------|----------|
| 灯光 | `light` | 开关、亮度、色温/颜色（单一描述符）、效果 |
| 开关 | `switch` / `input_boolean` | 开/关 |
| 窗帘 | `cover` | 开合、位置、倾角 |
| 温控 / 地暖 / 空调 | `climate` | HVAC 模式、设定温度、风速/摆风 |
| 新风 / 风扇 | `fan` | 开关、百分比、预设模式 |
| 场景 | `scene` | 触发激活（可与 `button`/`script` 互触发） |
| 数值 | `number` / `input_number` | 数值；可与 `climate` 设定温度互映 |
| 选择 | `select` / `input_select` | 选项 |
| 文本 | `text` / `input_text` | 文本 |
| 按钮 | `button` | 按下（可触发对端 button/scene/script） |
| 阀门 | `valve` | 开合、位置 |
| 其它 | `lock` / `humidifier` / `water_heater` / `media_player` / `vacuum` / `siren` / `automation` / `script` | 按平台常规服务 |

只读的 `sensor` / `binary_sensor` / `weather` **不参与双向写入**（KNX 传感器请用官方集成展示）。

跨域时：同类完整属性同步；开关类跨域仅同步开/关。

## 安装

### HACS（推荐）

1. HACS → 集成 → 自定义存储库  
2. 添加 `https://github.com/symi-daguo/symi_two_way_sync`，类别选 **Integration**  
3. 搜索 **SYMI 双向同步** 并下载  
4. 重启 Home Assistant  

收录默认商店后可直接搜索安装。

### 手动安装

将 `custom_components/symi_two_way_sync` 复制到 HA 的 `custom_components/`，重启。

## 使用

1. **设置 → 设备与服务 → 添加集成** →「SYMI 双向同步」  
2. 选择至少两个实体（例如 `cover.knx_…` ↔ `cover.wifi_…`，或 `climate.knx_地暖` ↔ `climate.其它`）  
3. 打开该同步组**设备**页，用代理开关查看状态并测试  

### 示例

| 场景 | 实体 |
|------|------|
| KNX 灯 ↔ Wi-Fi 灯 | `light.knx_*` ↔ `light.wifi_*` |
| KNX 窗帘 ↔ 其它窗帘 | `cover.knx_*` ↔ `cover.*` |
| KNX 地暖 ↔ HA 温控 | `climate.knx_*` ↔ `climate.*` |
| KNX 新风 ↔ 风扇 | `fan.knx_*` ↔ `fan.*` |
| KNX 场景 ↔ 脚本/按钮 | `scene.knx_*` ↔ `script.*` / `button.*` |

## 服务

| 服务 | 说明 |
|------|------|
| `symi_two_way_sync.reload` | 重载全部同步组 |
| `symi_two_way_sync.describe` | 将队列 / 回环缓存状态打到日志 |

## 品牌图标

`custom_components/symi_two_way_sync/brand/`（HA 2026.3+ 本地 brands）：

| 文件 | 尺寸 |
|------|------|
| `icon.png` / `logo.png` / `dark_*` | 256×256 |
| `icon@2x.png` / `logo@2x.png` / `dark_*@2x` | 512×512 |

## 版本

`1.0.0` → … → **1.0.4**

### 1.0.4

- 规范 `brand/` 图标尺寸（256 / 512）并补充 dark 变体
- 文档对齐 KNX 可写平台（窗帘/温控/新风/地暖/场景等）
- 完善仓库 HACS 收录元数据（topics / issues / description）

### 1.0.3

- 灯光按 `color_mode` 提取单一颜色载荷
- 清理 1.0.1 遗留 button 说明

### 1.0.2

- 设备页改为官方 `switch` 测试控件
- 修复灯光 Color descriptors 冲突

## 要求

- Home Assistant ≥ 2024.12（品牌本地目录建议 ≥ 2026.3）

## License

MIT

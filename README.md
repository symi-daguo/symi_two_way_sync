# SYMI 双向同步

Home Assistant 自定义集成：在任意两个（或多个）已存在的实体之间做**可靠双向状态同步**。

当前版本：**1.0.4**

> 官方 [KNX 集成](https://www.home-assistant.io/integrations/knx/) 负责网关与组地址；本集成只同步 HA 实体（含 KNX 实体与其它平台实体），**不直连 KNX 总线**。

## 特点

- Origin 戳记防死循环 + 防抖队列 + 每实体写锁
- 灯光按 `color_mode` 只下发一种颜色描述符（避免 HA Color descriptors 冲突）
- 设备页挂载**真实成员实体**：点击即打开该实体原生 more-info（灯亮度/颜色、窗帘位置、温控设定等），不造代理开关
- 全中文 Config Flow / Options
- HACS 就绪：`hacs.json` + `brand/`（256 / 512 图标）+ CI

## 支持的实体类型（与 KNX / 主流平台可写域对齐）

| 类型 | 域名 | 同步内容 |
|------|------|----------|
| 灯光 | `light` | 开关、亮度、色温/颜色（互斥）、效果 |
| 开关 | `switch` / `input_boolean` | 开关 |
| 窗帘 | `cover` | 开合、位置、倾角 |
| 风扇 / 新风 | `fan` | 开关、百分比风速、预设 |
| 空调 / 地暖 / 温控 | `climate` | HVAC 模式、设定温度、风速摆风 |
| 场景 | `scene` | 触发（`turn_on`） |
| 数值 | `number` / `input_number` | 数值 |
| 选择 | `select` / `input_select` | 选项 |
| 文本 | `text` / `input_text` | 文本 |
| 锁 / 阀门 / 加湿器 / 热水器 / 扫地机 / 媒体 / 警报 / 脚本 / 自动化 / 按钮 | 对应域名 | 各自标准服务 |

只读域（`sensor` / `binary_sensor` / `weather`）不参与双向写入。

跨域时：开关类实体之间仅同步开/关；同类域同步完整属性。

## 安装（HACS）

1. HACS → 集成 → ⋮ → **自定义存储库**
2. 添加：`https://github.com/symi-daguo/symi_two_way_sync`，类别 **Integration**
3. 搜索 **SYMI 双向同步** → 下载 → **重启 Home Assistant**
4. 设置 → 设备与服务 → 添加集成 →「SYMI 双向同步」

手动安装：将 `custom_components/symi_two_way_sync` 复制到配置目录后重启。

## 使用与测试

1. 添加同步组，选择 ≥2 个实体  
2. 打开该同步组对应的**设备**页 →「控制」下列出的是**真实实体**  
3. 点击实体 → 弹出该实体原生控制窗口（与在原集成设备页一致）  
4. 操作一端，对端应同步；**不必重建同步组**即可测试  

> 从 1.0.1/1.0.2 升级后若仍看到旧的「测试同步 / 切换 …」button 或代理 switch，可在实体注册表删除这些残留项，或重载集成；无需删除同步配置。

## 服务

| 服务 | 说明 |
|------|------|
| `symi_two_way_sync.reload` | 重载全部同步组 |
| `symi_two_way_sync.describe` | 队列 / 回环缓存状态写入日志 |

## 品牌图标

`custom_components/symi_two_way_sync/brand/`（符合 HA 2026.3+ 本地 brand 规范）：

- `icon.png` / `logo.png`：256×256  
- `icon@2x.png` / `logo@2x.png`：512×512  
- 含 `dark_*` 变体  

## 版本

`1.0.0` → … → **1.0.4**

### 1.0.4

- 设备页改为挂载真实成员实体（原生 more-info），移除代理 switch
- 文档明确窗帘 / 温控 / 新风 / 地暖 / 场景等同步范围
- brand 图标尺寸核对

### 1.0.3

- 灯光 `color_mode` 单一颜色载荷

### 1.0.2

- 曾用代理 switch 测试（已由 1.0.4 取代）

## 要求

- Home Assistant ≥ 2024.12（品牌本地目录建议 ≥ 2026.3）

## License

MIT

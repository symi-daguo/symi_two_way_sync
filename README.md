# SYMI 双向同步

Home Assistant 自定义集成：在任意两个（或多个）已存在的实体之间做**可靠双向状态同步**。

当前版本：**1.0.3**

> 官方 [KNX 集成](https://www.home-assistant.io/integrations/knx/) 负责网关与组地址；本集成只同步 HA 实体（含 KNX 实体与其它平台实体），不重复对接 KNX 总线。

## 特点

- **Origin 戳记防死循环**：写入前登记载荷签名，回声状态变化精确丢弃
- **队列 + 防抖 + 每实体写锁**：滑条连发不会打爆总线
- **灯光颜色互斥**：`turn_on` 只下发一种颜色描述符，避免 HA Color descriptors 冲突
- **跨域开/关同步**：例如 `switch` ↔ `light`（仅开关）；同类实体同步亮度/色温/位置等
- **中文配置界面**：添加 / 修改全程中文
- **设备页测试开关**：每组同步注册为 HA 设备，成员以官方 `switch` 实体呈现，**可见 on/off 状态**，开关即操作真实实体（`homeassistant.turn_on` / `turn_off`）
- **HACS 就绪**：标准目录、`hacs.json`、CI

## 使用

1. **设置 → 设备与服务 → 添加集成** →「SYMI 双向同步」
2. 选择至少两个实体并保存
3. 打开该同步组的**设备**页：每个成员对应一个开关，状态与真实实体一致；拨动开关即可测试同步

### 示例

| 场景 | 实体 |
|------|------|
| KNX 灯 ↔ Wi-Fi 灯 | `light.knx_living` ↔ `light.wifi_living` |
| 墙开 ↔ 灯 | `switch.wall` ↔ `light.ceiling` |

## 服务

| 服务 | 说明 |
|------|------|
| `symi_two_way_sync.reload` | 重载全部同步组 |
| `symi_two_way_sync.describe` | 将队列 / 回环缓存状态打到日志 |

## 目录结构

```text
custom_components/symi_two_way_sync/
├── __init__.py
├── switch.py
├── config_flow.py
├── const.py
├── engine.py
├── exceptions.py
├── runtime.py
├── manifest.json
├── services.yaml
├── strings.json
├── icon.png / logo.png
├── brand/
└── translations/
```

## 版本

`1.0.0` → `1.0.1` → `1.0.2` → `1.0.3` → …（语义化小版本）

### 1.0.3

- 灯光按 `color_mode` 提取单一颜色载荷，进一步避免 Color descriptors 冲突
- 说明：1.0.1 遗留的 `button` 测试实体可在实体注册表删除，**不必重建同步组**；1.0.2+ 使用带状态的 `switch`

### 1.0.2

- 测试控件改为官方 `switch`（可见状态）
- 修复灯光同步多颜色描述符冲突导致对端无反应
- 去掉不可靠的 `homeassistant_started` 延迟启动

### 1.0.1

- 初版设备页测试按钮（已由 1.0.2 的 switch 取代）

## 要求

- Home Assistant ≥ 2024.12

## License

MIT

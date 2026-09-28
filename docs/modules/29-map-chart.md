# 29. map_chart.py —— 舆图（两京一十三省形势示意）

**路径：** `dynasty/map_chart.py`  
**类：** `ProvinceMapWidget`（绘制件）/ `ProvinceMapDialog`（弹窗）  
**职责：** 国祚 Tab「查看舆图」弹窗：以示意方格绘两京一十三省，省色与警讯随当朝实况而变；悬停一省观近年之事。纯展示，不入状态、不写档。

## 1. 示意方位

`PROVINCE_GRID`：15 省各落一格（6 列 × 4 行）——北疆在上（京师居中偏北），沿海在右
（山东/南京/浙江/福建/广东），两京居要。**示意之图，非尺幅千里**（QPainter 自绘，
配色依 styles「素笺·墨印」约定，与国运图同一语系）。

- 北疆省份（蓟辽/宣大/三边当面）：`NORTH_PROVINCES = ("京师", "山西", "陕西")`
- 沿海省份：`COAST_PROVINCES = ("山东", "南京", "浙江", "福建", "广东")`

## 2. 信号来源（`collect_signals`）

| 信号 | 数据源 | 表现 |
|------|--------|------|
| 流寇蜂起 | `rebels`（`status == "猖獗"`，按 `region`） | 朱晕底 + 朱框 + 右上「寇」字小旗 + 次行「寇起 · 渠帅名」（数股并立以「、」连） |
| 灾异兵燹 | 纪事尾段 `_RECENT_EVENT_TAIL`（600 条）按省名命中，且含 `_DISASTER_KEYWORDS`（灾/疫/饥/震/决/寇/乱/焚/陷/蝗/旱/贼/民变/抗税/人相食/流民） | 朱框加粗 |
| 虏警 | `steppe_khan` 非空且 `steppe_strength ≥ 55`（与危局栏同口径） | 北疆三省沙尘底 + 次行「虏警岁至」 |
| 倭警 | `wokou_active` | 沿海五省沙晕底 + 次行「倭警未息」 |
| 近年之事 | 同上纪事扫描 | 悬停 tooltip：省名 + 至多三条「纪时　纪事（截 48 字）」，自近及远；无事则「近岁无事，郡县晏然」 |

底色优先级：流寇朱晕 > 北疆虏警 > 沿海倭警 > 素面。边情总述一行在弹窗顶部
（立国年数 / 北虏档位 / 海上 / 民力），图例一行在图下。

## 3. 接线

- `app.show_province_map_dialog`：现取 `event_happened`/`rebels`/`wokou_active`/
  `steppe_*`/`year`/民力 四维，构弹窗 `exec()`。
- 入口按钮在国祚 Tab「查看国运图」旁（`setup_main_game_screen`）。

## 4. 测试

- `tools/test_flavor5.py` 第 4 项：信号聚合断言 + 绘制件离屏 `grab()` 渲染。
- `tools/shot_flavor5.py` 第 2 节出 `tools/shot5_map.png`（无流寇之局造两股演示旗，仅入截图）。

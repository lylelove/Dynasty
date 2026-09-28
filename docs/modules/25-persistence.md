# 25 存档读档（mixins/persistence.py）

对应源码：`dynasty/mixins/persistence.py` · 入口：`app.py` 天下 Tab「存档/读档」

## 职责

一局完整状态的 JSON 快照与还原：人物、宗室世系、朝廷/地方/武备/内臣、
科举、朋党、国势四维、财赋、流寇、外患、后妃、帝德、史册纪事——
全部入档；随时存档、随时续玩。

## 设计要点

1. **引用保序**：`Person/Minister/LocalOfficial/MilitaryOfficial/EunuchOfficial/
   Scholar/Party/RebelArmy` 存入**对象表**（oid）；多处引用——朋党成员桶
   与官员名录同一人、`post_history` 各职账内的 mid——还原后仍是同一实例。
2. **不重掷骰值**：对象以 `object.__new__` 重建、逐字段 `setattr`，
   **不调用 `__init__`**（能力、天寿等随机值不得因读档而变）。
3. **类型编码**：集合 → `__set__`，元组 → `__tup__`（地方席位键
   `(region, post, seat)`），非字符串键字典 → `__map__`。
4. **别名重建**（`_after_load_fixups`）：`shoufu_history` 与
   `post_history["首辅"]` 重新绑为同一列表；`people_by_id` 索引重建。
5. **不入档**：QObject/UI 控件（编码不支持的值整体跳过）、`timer`、
   `auto_run`/`auto_speed`（运行时件）。

## 接口

| 方法 | 作用 |
|------|------|
| `build_save_payload()` | 编码为可 json 化 dict（`{save_version, saved_at, attrs, objs}`） |
| `apply_save_payload(payload)` | `init_game_state()` 复位后覆写还原 |
| `save_game_to_path / load_game_from_path` | 文件读写（UTF-8 JSON） |
| `save_game_dialog / load_game_dialog`（app.py） | QFileDialog 入口；默认存 `./saves/`，文件名带朝代纪年 |

读档后：未亡之局回主界面并退出翻阅模式；已亡之局入翻阅国史模式。
自动运行在读档前停止（防还原中途步进）。

## 倍速（app.py）

天下 Tab「倍速」下拉（1×/2×/4×/8×）：`set_auto_speed` 缩短自动运行步进
间隔（`auto_run_interval`：按宗室规模 500–900ms 基准 ÷ 倍速，下限 60ms），
运行中即时生效。

## 版本兼容

`SAVE_VERSION` 不符则拒绝读档（报「存档版本不兼容」）——未来状态结构
变更时升版本并写迁移。

## V2 扩展点

自动存档（每 N 年滚存三档）、存档缩略信息（朝代/年代/四维）入文件名或
选择器、导出/导入分享、回放（逐年快照流）。

## V1.60 增补

- `SAVE_VERSION=2`：拒绝晚于本程序之档；**旧版（v1）存档可读**——缺状态字段由
  `state.STATE_FIELD_DEFAULTS` 补默认、缺对象字段由 `_OBJ_FIELD_DEFAULTS` 补默认
  （不重掷骰值），读入即完成迁移。
- 冒烟测试新增硬校验：存→读→再存两份载荷逐字段一致（引用保序、骰值不重掷）。

## V1.70 增补（仕途履历与结衔）

- `_OBJ_FIELD_DEFAULTS` 新增缺省：`Scholar.junior_post/junior_province/
  junior_since_year/junior_terms`、`Minister.junior_terms/tejin/benguan/origin`、
  `LocalOfficial.junior_terms/origin`（见 [26-career.md](./26-career.md)）。
  旧档进士无初职者，候铨身份列退回风味称谓，游戏不中断。

## V1.90 四期增补

- `_OBJ_FIELD_DEFAULTS` 新增缺省：`Person.traits`（皇帝性习）；
  `Minister/LocalOfficial/Scholar.zi`（表字）、`Minister/LocalOfficial.hao`
  （别号）、`LocalOfficial/MilitaryOfficial/EunuchOfficial.nickname`（绰号）、
  `MilitaryOfficial.tiequan`（铁券免死之数）。旧档读入自动补空，不重掷骰值。
- `_after_load_fixups` 增 `rebuild_consorts_from_names`：旧档无妃嫔位号账
  而 `consort_names` 在者按名单补立（宠遇中平，位号掷自词池）。

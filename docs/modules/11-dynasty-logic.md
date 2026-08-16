# dynasty_logic.py — 国祚、开局、覆灭

**路径：** `dynasty/mixins/dynasty_logic.py`  
**类：** `DynastyLogicMixin`  
**职责：** 开局创建开国皇帝、国祚逐年结算、天下大势文案、亡国重置。

---

## 1. `gamestart`

开始界面确认后：

1. 校验帝名非空；从姓名推断国姓  
2. 开国帝年龄 26，天寿 20～44，能力固定 10  
3. 创建 `Person`（代数 1，title 皇帝，已婚，尊号）  
4. `_seed_founder_family` 播种开局宗室（见下）  
5. 国祚 100；登记已用名/年号；初始化年号史  
6. 组建朝廷（`init_court`）与地方官（`init_local_gov`）  
7. 刷新大势文案与 UI，切到主游戏页  

### 1.1 `_seed_founder_family` — 开局播种宗室

开国之君并非孤身一人，开局即播种宗室，避免前几代嗣绝、
「皇族无人」导致游戏未及展开便直接终局：

- **先考**：享年 42～60，卒于开国之年（仅世系之根，已故无爵不入表）。
  帝与皇弟由此同出一父，兄终弟及、过继、亲属称谓与世系树方有据可依  
- **皇弟** 1～2 人：16～24 岁，例定亲王（待岁满授封），为旁支储备  
- **皇子** 1～3 人：长子 3～9 岁以次递减，皆亲王，为储贰之选  

此后走既有生育/授爵流程自然演化，不另开特权。

---

## 2. `gamemin_dynasty` — 国祚公式

每年（国祚仍 >0）：

```text
dynasty_hp +=
  - (amuse / 60 * 2.5 / max(1, emperor_ab))
  + (hardworking / 60 * emperor_ab / 15)
  + (court_avg_ability - 5.0) * 0.06    # 朝廷相辅
  + (local_gov_avg_ability - 5.0) * 0.04 # 地方治理
dynasty_age += 1
```

- 上限 clamp 到 100  
- 若 `0 < dynasty_hp ≤ 15` 且 `emperor_ab ≥ 8`：每任一次地板 15（能臣可暂缓崩溃）
  （`_reign_mingjun_floor_used`，新君即位时重置）  
- `dynasty_hp ≤ 0`：亡国 → 给末帝上谥、记入史书、结束对话框  

**设计目标：** 合理存续约 150～300 年（配合滑块与事件）。

---

## 3. `dynasty_function_st`

按 `dynasty_hp` 与 `emperor_ab` 组合输出天下大势短句，如：

- 高国运 + 高能力 →「开元盛世，万国来朝」  
- 低国运 →「亡国之兆，日暮途穷」  

仅影响展示，不改数值。

---

## 4. 亡国与重开

| 方法 | 作用 |
|------|------|
| `gamemin_dynasty_change` | 亡国时 `_record_emperor` |
| `gamemin_dynasty_new` | 清空人物、ID、池子、史书、已用名号、字辈等 |
| `dio2` | 结束弹窗「重新开始」或翻阅国史模式的「重新开始」→ 重置 + 恢复主界面按钮 + 回开始界面并清空输入 |

---

## 5. 与皇帝模块的分工

| 场景 | 主导模块 |
|------|----------|
| 国运逐年变化 | dynasty_logic |
| 皇帝寿终换代 | emperor |
| 无继承人亡国 | emperor 触发 + dynasty 收尾 |
| 国运归零亡国 | dynasty_logic |

---

## 6. 调参

| 国祚公式系数：`gamemin_dynasty` 内 `/60`、`2.5`、`/15`  
| 朝廷/地方相辅：`gamemin_dynasty` 内 `0.06` / `0.04`  
| 能臣地板：`15`、`emperor_ab >= 8` 与 `_reign_mingjun_floor_used`  
| 换代国祚损耗：`gamemin_emperor_new` 中 `-2`

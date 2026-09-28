# styles.py — 古风主题样式

**路径：** `dynasty/styles.py`  
**类：** `StylesMixin`  
**职责：** 向全局 `QApplication` 注入一套「素笺·墨印」宋式极简 QSS；**国势随色**——强调色随国运档位微移。

---

## 1. `apply_stylesheet(hp=None)`

在 `DynastyApp.__init__` 末尾调用（无参 = 平档即建局配色）；`app.update_ui` 每岁比对档位，**档内不重施**，过档才整份重设 QSS。

### 视觉基调

- 背景：宣纸素底 `#f3efe6`，卡片 / 表格面 `#faf8f1`  
- 文字：墨色 `#29241d`，弱化文字 `#8b8071`  
- 字体优先：楷体 / 仿宋 / 宋体  
- 强调色：朱砂 `#b03d2e`（唯一强调色，用于主按钮、选中页签下划线、节标题朱钉、滑块轨、聚焦边框）  
- 深色仅两处：匾额墨漆 `#2b2620` + 描金 `#a8874a`；其余控件一律素面平色、无渐变  
- **家族树 / 世系人物行背景必须浅色**：默认 `#faf8f1`、隔行 `#f5f1e6`、悬停 `#f0ebdd`、选中 `#f2e3dd`（勿用深色作人物底）  
- **不可为 `QTreeWidget::branch` 写任何 QSS**：一旦定义而未给 `branch:closed` / `branch:open` 提供图片，Qt 将不再绘制树控件默认的展开/折叠箭头（世系树展开按钮会因此消失）  
- 自绘图（`lineage_chart.py`、`fortune_chart.py`、`map_chart.py`）的硬编码色需与本表保持一致

### 国势随色（五期）

QSS 模板内嵌 `@TOKEN`（`@ACCENT`/`@ACCENT_DARK`/`@HOVER_BG`/`@PRESSED_BG`/`@PAPER`/`@MUTED`/`@BANNER_BORDER`），
由 `THEME_BANDS[theme_band_for_hp(hp)]` 一组色代入。**长 token 先替换**（`@ACCENT_DARK` 含 `@ACCENT` 前缀）。

| 档位 | 国运 | 朱（强调） | 纸面 | 气质 |
|------|------|-----------|------|------|
| 隆 | ≥75 | `#bb4a30` | `#f6f1e3` | 朱暖纸温，匾额描金转亮 |
| 平 | 40–74 | `#b03d2e` | `#f3efe6` | 建局配色 |
| 衰 | 20–39 | `#a03a2c` | `#f1ede4` | 朱转沉，弱化字稍冷 |
| 危 | <20 | `#8a3226` | `#eeeae1` | 朱黯如凝血，纸面泛灰 |

`apply_stylesheet` 自记 `self._style_band` 档位标记（`update_ui` 比对之据）。

### 使用了 `objectName` 的控件

| objectName | 用途 |
|------------|------|
| `seal_label` | 开始界面朱文印章「王/朝」；**定鼎序幕**朱印「定/鼎」 |
| `title_label` / `subtitle_label` | 开始界面标题、副标题 |
| `start_card` / `form_caption` | 开始界面表单卡片及行首小字 |
| `reign_banner` | 主界面「朝代 · 年号」墨漆匾额（全局页头，描边随档位移色） |
| `stat_strip` / `stat_caption` / `stat_value` / `stat_vline` | 数据条卡片、小字注释、数值、竖分隔线 |
| `hero_caption` / `hero_value` | 今上页大字帝名 |
| `section_label` / `hint_label` | 各区段标题（朱钉左线）与淡字提示 |
| `primary_btn` | 朱砂主按钮（开始游戏、自动运行、入主社稷、重新开始） |
| `ghost_small_btn` | 开始界面「另换」小描边按钮 |
| `fief_*` | 宗藩页专用（列表、横幅、提示、分割条） |
| `lineage_chart_*` | 世系图面板（scroll / hint / 全屏按钮） |
| `jinbang_banner` / `jinbang_table` | 登科录弹窗金榜横批（黄绫底）与榜文表（黄绫表头、隔行米色） |

在 `app.py` 里创建控件后调用 `setObjectName(...)` 才会吃到对应样式。

### 覆盖的 Qt 控件类型

`QWidget`、`QMainWindow`、`QDialog`、`QLineEdit`、`QComboBox`、`QPushButton`、`QPlainTextEdit`、`QTabWidget`/`QTabBar`、`QTableWidget`/`QTreeWidget`、`QHeaderView`、`QSlider`、`QScrollBar`、`QSplitter`、`QToolTip`、`QLabel`。

---

## 2. 修改建议

- 只改颜色/字号：编辑本文件中的 QSS 模板即可；**改强调色须同步四档 `THEME_BANDS`**。  
- 新控件样式：优先复用已有 objectName，或追加选择器。  
- 不要在业务 mixin 里散落 `setStyleSheet`，保持主题单一入口（国势随色经 `apply_stylesheet(hp)` 一个口子）。  

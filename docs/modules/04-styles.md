# styles.py — 古风主题样式

**路径：** `dynasty/styles.py`  
**类：** `StylesMixin`  
**职责：** 向全局 `QApplication` 注入一套「素笺·墨印」宋式极简 QSS。

---

## 1. `apply_stylesheet()`

在 `DynastyApp.__init__` 末尾调用。

### 视觉基调

- 背景：宣纸素底 `#f3efe6`，卡片 / 表格面 `#faf8f1`  
- 文字：墨色 `#29241d`，弱化文字 `#8b8071`  
- 字体优先：楷体 / 仿宋 / 宋体  
- 强调色：朱砂 `#b03d2e`（唯一强调色，用于主按钮、选中页签下划线、节标题朱钉、滑块轨、聚焦边框）  
- 深色仅两处：匾额墨漆 `#2b2620` + 描金 `#a8874a`；其余控件一律素面平色、无渐变  
- **家族树 / 世系人物行背景必须浅色**：默认 `#faf8f1`、隔行 `#f5f1e6`、悬停 `#f0ebdd`、选中 `#f2e3dd`（勿用深色作人物底）  
- **不可为 `QTreeWidget::branch` 写任何 QSS**：一旦定义而未给 `branch:closed` / `branch:open` 提供图片，Qt 将不再绘制树控件默认的展开/折叠箭头（世系树展开按钮会因此消失）  
- 自绘图（`lineage_chart.py`、`fortune_chart.py`）的硬编码色需与本表保持一致

### 使用了 `objectName` 的控件

| objectName | 用途 |
|------------|------|
| `seal_label` | 开始界面朱文印章「王/朝」（视觉中心） |
| `title_label` / `subtitle_label` | 开始界面标题、副标题 |
| `start_card` / `form_caption` | 开始界面表单卡片及行首小字 |
| `reign_banner` | 主界面「朝代 · 年号」墨漆匾额（全局页头） |
| `stat_strip` / `stat_caption` / `stat_value` / `stat_vline` | 数据条卡片、小字注释、数值、竖分隔线 |
| `hero_caption` / `hero_value` | 今上页大字帝名 |
| `section_label` / `hint_label` | 各区段标题（朱钉左线）与淡字提示 |
| `primary_btn` | 朱砂主按钮（开始游戏、自动运行、复制、重新开始） |
| `ghost_small_btn` | 开始界面「另换」小描边按钮 |
| `fief_*` | 宗藩页专用（列表、横幅、提示、分割条） |
| `lineage_chart_*` | 世系图面板（scroll / hint / 全屏按钮） |

在 `app.py` 里创建控件后调用 `setObjectName(...)` 才会吃到对应样式。

### 覆盖的 Qt 控件类型

`QWidget`、`QMainWindow`、`QDialog`、`QLineEdit`、`QComboBox`、`QPushButton`、`QPlainTextEdit`、`QTabWidget`/`QTabBar`、`QTableWidget`/`QTreeWidget`、`QHeaderView`、`QSlider`、`QScrollBar`、`QSplitter`、`QToolTip`、`QLabel`。

---

## 2. 修改建议

- 只改颜色/字号：编辑本文件中的 QSS 字符串即可。  
- 新控件样式：优先复用已有 objectName，或追加选择器。  
- 不要在业务 mixin 里散落 `setStyleSheet`，保持主题单一入口。

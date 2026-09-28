# models.py — 核心数据模型

**路径：** `dynasty/models.py`  
**职责：** 定义游戏中唯一的人物实体 `Person`，以及皇帝/宗室能力随机函数 `roll_ability`。

---

## 1. `roll_ability()`

```text
能力 = max(1, 5 + floor(U[0,1)*5) - floor(U[0,1)*5))
```

- 结果落在 **[1, 9]**（实际因 floor 差多为 0～4，再加 5，再 clamp 到 ≥1）。
- 呈近似三角分布：中间值（约 5）更常见，极端 1 或 9 较少。
- 用于：新建 `Person` 时默认能力；无继承人时随机新君能力。

---

## 2. 类 `Person`

一局游戏中所有已模拟的男系皇室成员都是 `Person` 实例，集中在 `DynastyApp.people` 列表。

### 2.1 构造参数

| 参数 | 含义 |
|------|------|
| `pid` | 全局唯一 ID（由 `next_pid` 递增分配） |
| `name` | 全名（姓+名） |
| `gender` | `"M"` 男 / `"F"` 女 |
| `birth_year` | 出生游戏年（相对 `year`） |
| `father_id` / `mother_id` | 父母 ID；当前男系模拟仅写入 `father_id` |
| `generation` | 相对开国皇帝的代数（开国帝 = 1） |

### 2.2 身份与爵位字段

| 字段 | 含义 |
|------|------|
| `title` | **展示用**完整称号（如「晋亲王」「太子」「皇帝」） |
| `title_name` | 封国/封号名（如「晋」「彭城」） |
| `title_rank` | 爵等：0 帝室相关；1 亲王 … 9 县男 |
| `is_heir` | 是否为父爵之世子（嫡长） |
| `has_title` | 是否**现任**持有该封爵（父死承袭或独立受封后为 True） |

### 2.3 生命与家族

| 字段 | 含义 |
|------|------|
| `hp` | 剩余寿限（每年 -1，≤0 死亡） |
| `age` | 当前年龄 |
| `is_alive` | 存活 |
| `children` | 子嗣 ID 列表（仅男） |
| `extinct` | 是否绝嗣（无男系后裔） |
| `adopted_from` | 过继来源（嗣父 ID） |
| `survival_floor` | 保底享年（0=无）：遗腹子承统等天不绝嗣之君，登基重掷终年时取此下限 |

### 2.4 谥号 / 庙号 / 尊号

| 字段 | 适用 |
|------|------|
| `shihao` | 死后谥号全文 |
| `miaohao` | 皇帝庙号（如「太宗」） |
| `zunhao` | 在位尊号（如「圣神文武皇帝」） |
| `ability` | 治国手腕 1～9 |

### 2.5 设计注意

- `Person` **不含业务方法**，只存数据；规则在 mixins 中。
- 皇帝同时有「全局状态」（`emperor_hp` 等）与对应 `Person` 对象，`gamemin_emperor` 会同步年龄/hp。
- 仅男系人物；无配偶实体。

---

## 3. 与其他模块关系

```
Person  ←  family 创建/查询/婚育
        ←  titles     写 title / shihao / has_title
        ←  succession 写 is_heir / 太子
        ←  emperor    写皇帝 miaohao/shihao/zunhao
        ←  app        展示
```

---

## 4. 类 `Minister` / `LocalOfficial` / `MilitaryOfficial` / `EunuchOfficial`

朝臣与地方官均**独立于宗室 `Person`**：无父系、爵位、子嗣，不进 `self.people`，
不参与 prune。字段与语义见 [14-court.md](./14-court.md)、[15-local-gov.md](./15-local-gov.md)。

- `Minister`：内阁 + 六部（尚书/侍郎）+ 九卿卿贰朝臣，`entry_year`（初仕）早于
  `post_since_year`（现职就任）；`jiaxian`/`zengguan` 为三公三孤加衔（**宫衔式**，
  如「少师兼太子太师」）与卒后赠官，`dianGe` 为阁臣殿阁名号，`tejin` 为特进
  殊恩（散阶越至特进光禄大夫），`benguan` 为阁臣本官（入阁前所任尚书）。
- `LocalOfficial`：总督 / 巡抚 / 布政使 / 按察使 / 府尹 / 知府，另含 `province`
  （两京一十三省政区或总督辖区）、`prefecture`（所守之府，知府/府尹系具体
  府名）与 `merit`（政绩）。
- `MilitaryOfficial`：都督府（左都督/同知）/ 九边总兵 / 都指挥使 / 锦衣卫指挥使，
  `ability` 为武略、`merit` 为军功，另含 `jiaxian`/`zengguan`（太保/少保等）。
- `EunuchOfficial`：司礼监掌印/秉笔太监与东厂提督，`ability` 为干才、`merit` 为
  贤否；入宫约 8–14 岁（`entry_year`），身后不谥。
- `Minister`/`LocalOfficial` 另有 `exam_year`（及第之年；荐举辟召者 None）：
  朋党**同年网络与座主门生**之据（见 [19-party.md](./19-party.md)），
  不变量：凡有 `exam_origin` 者 `exam_year == entry_year`。
- `Party` 另有 `eunuch_allied` / `eunuch_allied_year`（附阉标记，见 [19-party.md](./19-party.md)）。
- 两者共享 `roll_ability` 与 `roll_minister_death_age`（50–84）。

## 5. 类 `Scholar`（进士，V1.40）

登科进士账（见 [18-exam.md](./18-exam.md)）：`tier`/`rank`（等第名次）、
`exam_year`（及第 = 初仕起算）、`status`（候铨/释褐/老于候选/卒）、
`appoint_note`（释褐去向）。**及第即授初等官职**（V1.70，见
[26-career.md](./26-career.md)）：`junior_post`（现任初职，如「翰林院修撰」
「刑部主事」）、`junior_province`（外任初职政区）、`junior_since_year`
（起任年）、`junior_terms`（初等官职历任账）；释褐转任时由
`career.carry_junior_terms` 并入 `Minister`/`LocalOfficial.junior_terms`。

## 6. 类 `RebelArmy`（V1.50）

流寇义军（见 [22-rebellion.md](./22-rebellion.md)）：渠帅姓名/材具、蜂起之地、
旗号、兵势（0–120）、状态（猖獗/剿灭/受抚/星散）。独立于官员系统
（不入 `next_official_id` 计数，无谥无仕途）；首领或取自落第老儒
（`Scholar.status=老于候选` 者）。

## V1.60 增补

- `Person` 新字段：`female_rank`（女封等第：1公主/2郡主/3县主，0=宗女无封）、
  `married`（女系婚配：驸马/仪宾/和亲可汗之名）、`is_diborn`（嫡出，皇后所生）、
  `mother_name`（帝系子女生母）、`fief_region`（封国所在政区）、
  `reckless_count`（愚王不法累计）。
- `Minister` / `LocalOfficial` 新字段：`ambition`（野心 1–9，权臣之资）、
  `integrity`（清望 1–9，贪墨之防/谥号之衡）。跨系统转任随人转移。

## V1.90 四期增补：性习、表字别号与铁券字段

- `Person.traits`：皇帝性习（`flavor.roll_emperor_traits` 登基掷一至二条，
  见 [10-emperor.md](./10-emperor.md)）。
- `Minister` / `LocalOfficial`：`zi`（表字，入仕授）、`hao`（别号，
  致仕/病免/终养者 40% 自号）、`LocalOfficial.nickname`（清官青天之目/
  贪墨之讥，见 [27-flavor.md](./27-flavor.md)）。
- `Minister.zi` / `hao` 同上；`Minister.nickname` 已有（权臣庸相之目）。
- `MilitaryOfficial`：`zi`、`nickname`（名将之目/败军之讥）、
  `tiequan`（丹书铁券免死之数，0=无券，见 [28-nobility.md](./28-nobility.md)）。
- `EunuchOfficial.nickname`（权宦之目：「九千岁」「立皇帝」）。
- `Scholar.zi`（及第题名，字以行世）。

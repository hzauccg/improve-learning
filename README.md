# 知行学习 · 数学、历史与 C++ 学习网站

Python / Flask + SQLite，提供数学、初中历史和 C++ 三个学科入口。数学提供 **实数、平面直角坐标系、勾股定理** 三章讲解，共 50 道客观练习、15 道手写题和 25 个知识点的证据汇总。勾股定理继续使用原有 12 幕几何讲义与 24 段 OpenAI 配音视频。网站入口：**http://train.local:8088**（能访问 train.local 的局域网设备）。

## 读书

`/reading/` 是统一读书板块，已接入首页和主导航，收录《结构》、波利亚《怎样解题》（`/reading/how-to-solve-it`）和密码学专题《从 RSA 到椭圆曲线》（`/reading/rsa-to-ecc`）。其中 `/reading/structures` 为 J. E. Gordon《Structures: Or Why Things Don't Fall Down》的中文精读：按原书 16 章和四部分组织的初中生图解版。每章用一个生活问题、3 幅分步或对照 SVG 图（共 48 幅）、简短解释和小观察展开；3 个互动演示（拉杆面积、梁截面朝向、柱长与屈曲）也用图形显示变化。新增 12 道配情境图的双层自测（`#self-check`）：分别核对判断和理由，保留本次首次选择与反馈后修正的区别，并提供口头变式；不上传或持久保存作答，不把选择正确率当作掌握程度。保留 19 组自编思考题及解析、简明术语与逐章 PDF 页序；较难计算和原书附录放在可选展开区。所有生活算例与实验均标明模型边界，不把一次观察当作一般证明。

正文单一来源是 `docs/reading/structures.html`，样式、SVG 和 JavaScript 全部内嵌，可从页面下载离线 HTML；在线阅读与下载均要求登录。支持目录搜索、大字阅读、展开解析和打印，阅读不写入练习或成绩记录。来源版本、原文件 SHA-256 与页码索引在 `docs/reading/structures-source.json`；原 PDF 不复制到网站或 Git。`tests/test_reading.py` 检查登录保护、导航和在线/离线内容一致性。

## 实数与平面直角坐标系

数学首页 `/subjects/math` 新增两章入口，分别为 `/math/chapters/real-numbers` 与 `/math/chapters/coordinates`。内容依据用户提供的 `~/Downloads/pic/实数/`、`~/Downloads/pic/平面直角坐标系/` 共 16 张课本照片（第 60–75 页）整理；未重新处理勾股定理。照片页码、文件名及 SHA-256 记录在 `docs/初中数学/lessons/math-chapters/sources.json`，原始照片不复制到网站。

每章 6 节图文讲解、12 道客观题及 6 道手写题。讲解包含概念依据、例题推导、先思考再展开的自检，以及开方数轴、坐标位置和平移的本地 SVG 交互。练习按课本例题及知识点整理，支持整章或单节选题、未练变式优先；坐标手写题提供带刻度的坐标纸，沿用长答题纸、草稿、提交及订正流程。两章均连接对应中考真题筛选。

阅读标记只代表读过，独立保存在数据库版本 12 新增的 `math_unit_completions` 中；不会改变勾股定理的视频进度或生成练习成绩。新练习沿用数学作答、收藏、个人历史、AI 提示与学习报告，创建轮次时保存题目快照，手写题保持待评阅。`/export` 的 `answers` 包含新章节作答，`math_reading_progress` 包含版本化阅读记录。旧勾股定理题库仍为 29 道。

内容和路由分别在 `mathsite/math_chapter_content.py`、`mathsite/math_chapters.py`；`tests/test_math_chapters.py` 检查章节、阅读与作答隔离、题目快照、选题轮换、收藏重做、历史、报告、AI 上下文及账号权限。

## 初中历史

`/history/` 提供中国古代史、中国近代史、中国现代史、世界古代史、世界近代史、世界现代史六个板块。首批 **30 道本站自编入门题**（24 道单项选择、6 道材料简答），每个板块 5 道；只是各板块的起步题组，不代表覆盖全部考点。范围参考教育部 [《义务教育历史课程标准（2022 年版）》](https://www.moe.gov.cn/srcsite/A26/s8001/202204/W020220420582345700037.pdf)，题干与解析由本站编写，材料题中的学习情境不是原始史料引文。没有虚构原卷分值，也没有沿用数学难度换算。

题库支持板块、题型、关键词组合筛选和分页；可以单独练一道或按筛选最多练 6 道，优先较少做过的题。选择题提交后核对选项，材料题保留为待评阅，不按关键词给分。支持长答题纸、草稿恢复、版本冲突检查、提交原稿与另存订正；收藏与个人中心练习历史包含历史学科。`/export` 新增 `history_attempts`，原稿及订正进入已有 `handwriting` 导出。

`/history/sources` 收录 5 条已打开核对的中考试卷来源页，可搜索地区、年份和来源站，核对日期为 2026-12-04：

- [2025 年湖北省中考历史（PDF 含标答）](https://www.wh111.com/zhengshidi/zhongkaogaokao/zhongkaowenzongzhenti/2025-06-24/80948.html)
- [2025 年武汉市中考历史（PDF）](https://www.wh111.com/zhengshidi/zhongkaogaokao/zhongkaowenzongzhenti/2025-09-15/81997.html)
- [2024 年北京中考历史（PDF 无答案）](https://www.zxls.com/generationm/2024/08/22/514610.html)
- [2024 年深圳中考历史（Word 有答案）](https://www.zxls.com/generationm/2024/09/27/526516.html)
- [2024 年广东中考历史（原卷及解析版）](https://www.zxls.com/generationm/2024/10/28/535531.html)

以上为外部来源入口，完整文件和答案尚未逐题核验或导入。来源站可能要求登录或点数；武汉页面标题写“免费”，下载区显示 5 点，页面已标注该差异。网页可访问不等于下载免费或已取得转载许可，仓库不镜像这些试卷。

内容在 `mathsite/history_content.py`，路由在 `mathsite/history.py`。数据库版本 11 只增建 `history_sessions`、`history_attempts`；每轮保存题库版本和完整题目快照，内容更新不覆盖历史作答。`tests/test_history.py` 验证搜索、分页、练习与重复提交、答前不显示解析、材料题待评阅、收藏、导出、账号隔离、笔迹版本与重启持久性。

另外开放 **实盘 · 中考真题**（`/real/`）：按原课本 34 章、细知识点、试卷和题型选择练习。32 份“26年精选全国中考真题卷”共 795 个题号入库，793 题可练习；南京卷 2 道原文“略”的题保留缺失记录并排除出题。年份沿用资料文件标注。

实盘复用已经核对的 `docs/初中数学/exams/data/exams.json`，存入试卷、知识点、题目及 2,012 条关联记录，保留原卷哈希、题干、公式、图像路径、答案解析、主章节、主考点和关联依据。启动应用时按内容哈希幂等导入；数据库版本 5 仅增加新表，重启不会重复题目或重置学生进度。题库更新不覆盖历史作答中的题目快照。配图继续使用仓库中已有的原卷图片，视频和 SQLite 文件仍不入 Git。

实盘每轮最多 6 题，优先未做题，默认再按选择、填空、解答排列。题库也可按预估难度从易到难或从难到易排序；选择难度顺序后，同等作答次数按该顺序安排。章节筛选按唯一主章节归属；知识点筛选包括跨章节的关联题。每题支持文字和 Apple Pencil 草稿、刷新恢复、提交原稿、查看原卷解析、自查与另存订正。305 道选择题能核对选项；填空、解答和手写过程保留为待评阅，不根据字面匹配自动评分。报告按不同题的首次客观作答、已核原卷分值加权，未知分值不当作零分；自查与 AI 帮助单独记录。

实盘 AI 助手绑定当前轮次、题目、知识点及原卷题干配图，沿用练习模式的提示与防答案泄漏检查。对话、作答、笔迹和知识点关联进入 SQLite，作答可在学习报告中查看或随 JSON 导出。

原题配图同时载入手写答题纸，作为锁定底图；多图按题干顺序等比例排列，原文明确给出的图形选项保留 A–D 标注。下方留出演算空间，可直接在图上画辅助线，清空、撤销和橡皮只修改学生笔迹。底图内嵌在提交 SVG、下载备份和 AI 作答附件中，不依赖外部图片地址。旧空白草稿补入配图时保留笔迹坐标，已提交的旧原稿保持不变，订正版本可以带入配图。

### 实盘题目预估难度

题库的 949 道可练习题提供 **1–10 分**的规则初评，分数越高表示预估要求越高：1–2 基础、3–4 较易、5–6 中等、7–8 较难、9–10 挑战。8 道题干缺失或歧义待核的记录暂不评分。题目卡片、作答与反馈页可展开评分依据；难度等级与原卷分值分别展示；这是选题参考，未经逐题教师复核，不是学生能力分数或实测正确率，也没有按年级进行实测校准。

当前规则 `paper-marks-v2` 位于 `mathsite/exam_difficulty.py`，以原题资料已标注的单题分值为主要依据。949 道可练习题中，658 道有已记录分值，291 道分值缺失。只有 `scoreStatus` 为“分值已核实”或 `source` 且分值为有效正数时，才采用分值换算；其余明确标为“原卷分值待核 · 辅助预估”。不均分大题总分，也不将缺失分值当成零分。

分值换算区间为：≤1 分→难度 1，(1,2]→2，(2,3]→3，(3,4]→4，(4,6]→5，(6,8]→6，(8,10]→7，(10,12]→8，(12,14]→9，>14→10。有明确分值的题目只按此表确定难度，题干特征不改变其难度分；同等级再按原卷分值排序，原卷分值相同才按题干辅助分排序。两个方向均将同等级的辅助预估题放在有明确分值的题目之后。原卷分值还反映题目作答量，不等于实测难度，不同试卷的设分习惯可能不同。

题干辅助规则沿用初版：根据合并后的知识组、小问数量、证明、分类讨论、参数、最值、图形运动、新定义、探索及综合专题等累加并限制在 1–10。它仅用于缺失分值题的临时评分，以及同分值题的次级排序；公式指数不算小问编号，题号、篇幅、配图数量、答案是否齐全及学生作答数据不参与评分。

SQLite 版本 10 增量新增 `exam_difficulty`，保存每题的难度、依据、特征、原题版本和规则版本。启动时只重评新增、题目内容变化或规则版本变化的题目，重复启动不会改写评分时间。历史练习轮次和提交保留当时快照；排序不会重算学习成绩。筛选器中的 `sort=difficulty_asc` / `difficulty_desc` 对筛选结果全量排序后分页，同难度优先按原卷分值、再按题干辅助分排序，仍相同才按试卷和题号稳定排序；未评分项始终排最后；分页、单题/整轮练习和返回题库均保留排序选择。

`tests/test_exam_difficulty.py` 覆盖全库评分完整性、规则边界、幂等更新、历史快照、组合筛选、跨页排序、未评分项顺序、练习出题与返回链接。

## 学生使用

1. 创建自己的学生代号和密码，登录学习空间。
2. 进入知识讲解。12 节视频包含 26 个推导选择题：先观察条件，在关键结论前暂停，提交选择并查看针对性反馈，再主动继续动画。每次选择、题目上下文和反馈保存到 SQLite；推导笔记仍支持文字与 Apple Pencil。
3. 选择基础、应用、迁移，或针对一个知识点练习。每轮最多 6 题，优先未做题目。记录自己的关键步骤、信心和帮助情况。
4. 提交后查看客观结果与解题依据；打开学习报告，查看需要核对的地方、尚未测到的知识点和下一步练习。
5. 可下载报告 HTML 或导出全部作答 JSON。服务器数据库长期保留历史提交，不依赖浏览器 localStorage。

自动反馈核对的是选择题结果，**不自动评判自由回答或解题步骤**。分数按题目分值加权，同题汇总取最近一次；所有原始尝试仍保存。一次错误只标为待核对，未测不是不会，提示后的正确与看过反馈后的原题重做不会算作新的独立掌握证据。报告不会给出未经验证的“掌握度百分比”。题库为教学自编题，不代表官方考试量规；题库版本和题干快照随每次提交保存。

### iPad 手写与画图

- 练习和视频思考题均配答题纸，支持 Apple Pencil、鼠标和手指。触摸设备默认“笔写，手指移动”；也可切换为手指书写。支持双指缩放、展开答题纸、直线、整笔橡皮、撤销/重做、颜色与方格。题目底图锁定，清空只移除学生笔迹，且可以撤销。
- 新答题纸默认提供原来两倍的纵向空间；写到接近底部时，在抬笔后自动追加一段空白，也可点“＋ 增加空白”主动扩展并移到新增区域。用手指、鼠标滚轮、上下按钮或位置滑块浏览长答题纸，最多可扩展到原来 20 段的长度。纸张增长不会缩小已有字迹、移动题图或改变笔迹坐标；旧答题纸保持原样，继续书写时也能扩展。
- “开始三道手写题”依次练习求边计算、面积证明和辅助线。可直接在底图上标注，再在空白处列式。文字框仍可使用。
- 每次落笔结束先保存本机草稿，再自动同步服务器。浏览器 IndexedDB 与 localStorage 提供草稿恢复；也可下载/导入当前题目的 JSON 备份。断网后已打开的答题纸仍能书写，**正式提交和重新打开网站需要联网**。清理浏览器数据会删除未同步草稿，应先同步或下载备份。
- 同一题在多窗口或多设备同时编辑时，版本检查会阻止静默覆盖，提示先备份再选择本机或服务器版本。
- SQLite 保存原始笔迹坐标、题目与底图快照、文字和 SVG 图像快照；首次提交保持不变，查看参考后的订正另存版本。报告可以查看原稿与订正，下载的 HTML 内嵌图像，JSON 导出含全部版本。
- 扩展后的纸张高度随本机草稿、服务器草稿、JSON 备份、提交与订正一并保存，SVG 快照和 AI 作答附件包含底部笔迹。编辑器只绘制当前可见区域，避免长答题纸生成巨大的浏览器画布；原有笔画数量与文件大小限制继续适用。
- 手写题标为“待评阅”，不计入自动得分或当成错题；订正不作为新的独立掌握证据。本版没有手写识别或 AI 自动批改，记录可导出后进一步分析。

浏览器测试覆盖鼠标书写、刷新恢复、服务器断线后重连、提交和订正；Apple Pencil 的延迟、防误触与双指操作仍需在实际 iPad 上确认。

长答题纸回归检查：`tests/test_ink.py` 覆盖扩展高度校验、草稿冲突、提交/订正不可变快照与底部 SVG/PNG 笔迹；`tests/ink-space-check.js` 执行真实编辑器逻辑，检查自动/手动扩展、下方书写、上下移动、离线与服务器恢复、撤销、缩放及空间上限，可用 macOS JavaScriptCore 的 `jsc` 运行。长答题纸的 iPad 实际操作仍需实机验证。

连续书写使用窗口级指针监听兜底：移出画布或捕获失效仍接收后续移动和抬笔；新的落笔会结束遗留笔画，避免漏掉抬笔事件后画布一直拒绝输入。Apple Pencil 优先于手指，窗口失焦或切到后台时保留已写部分并清理输入状态。画布按屏幕帧合并重绘，书写中暂缓启动服务器同步。`tests/ink-input-check.js` 覆盖这些事件序列及双指缩放与手掌接触。

Safari 连续抬笔兼容：仅在答题画布内以非被动监听器取消 `touchmove` 的默认行为，避免 iPadOS 随手写（Scribble）接管后续落笔；保留 `touchstart` 和画布外的默认触摸行为。笔迹仍只由 Pointer Events 生成，避免触摸与指针两套事件重复记笔。此处理参考 [Flutter 的 Apple Pencil 问题记录](https://github.com/flutter/flutter/issues/172865)，实际 iPadOS 版本仍需实机验证。

### AI 学习助手

课程目录、视频教学、几何演示、练习和订正页面右下角提供“问问 AI 助手”。教学模式可以解释概念与推导；练习模式只给前置问题、条件提醒与局部提示，不直接提供当前题的正确选项、最终结果或完整解法。服务器签名绑定页面模式与题目，客户端不能把练习会话改成教学模式。练习回复及报告线索还会经过第二次模型检查；未通过或检查服务不可用时，改用保守的引导问题。模型检查不能保证永不误判，实际教学中仍应核对。

发送前可以取消“附上当前作答”。选中时附带当前文字、选择及手写快照，手写由服务器从校验后的矢量笔迹生成 PNG，供模型辨认；未勾选的作答不发送。账号名、密码和密钥不会加入模型请求。助手不自动给手写题判分，图形或字迹不清时应请学生确认。

每个账号、课程片段或练习题分别保存对话。SQLite 版本 3 增量增加 `ai_conversations`、`ai_messages`、`ai_turns`、`ai_attempts`，保留消息正文、题目/课程快照、关联知识点、作答附件、时间、模型与提示词版本、使用的上下文消息编号、回复状态和用量。模型每轮使用最近 24 条消息及其中最近 3 张图；更早内容仍完整保留在数据库和 JSON 导出中，实际使用范围随每轮记录保存。服务端使用 Responses API，设置 `store=false`；本站数据库继续保留学习记录。

提问先入库，再由后台任务调用 API。收起窗口或刷新不会取消回复；网络重试不会重复保存同一条消息。失败有明确状态，可重试；服务重启中断的任务在 150 秒后可重试。每个会话同一时刻处理一个问题，全站最多两个同时调用；每账号限制每 5 分钟 20 次、每天 200 次尝试。

学习报告新增“AI 对话中的学习线索”，按知识点显示待验证卡点、提示后的进展、原话或手写证据及下一步任务，并链接完整对话。只有能对应到学生真实消息的线索才保存。求助频率不等于薄弱程度，提示后的答对不会作为独立掌握证据；提交后才发起的求助也不会改写先前作答的独立性记录。报告 HTML 包含线索，完整对话及附件通过作答 JSON 导出。

OpenAI 配置在服务器本机完成：默认从进程环境读取 `OPENAI_API_KEY`，否则只解析 `~/.zshrc` 中的字面量赋值，例如 `export OPENAI_API_KEY="你的密钥"`。不会执行或 source 整个 shell 配置，也不会将密钥写入 Git、SQLite、浏览器或 LaunchAgent。更新 `.zshrc` 的密钥后，下一次调用即读取新值。默认模型为 `gpt-5.4-mini`；`MATH_AI_MODEL` 可覆盖模型，`MATH_OPENAI_KEY_FILE` 可覆盖密钥配置文件路径，重新安装服务时会传入这两个非密钥配置。

实现依据：[OpenAI Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create)、[结构化输出](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses)、[图像输入](https://developers.openai.com/api/docs/guides/images-vision)。

AI 助手支持语音输入：点击录音，结束后由 OpenAI `gpt-transcribe` 转成可编辑文字，学生核对公式、变量名后点击发送。每段最多 60 秒；也可上传不超过 4 MB 的 M4A/MP4、WAV、MP3、WebM、OGG、FLAC 录音。转写期间新增的文字会保留，切换讨论画面或关闭助手会取消当前语音输入，旧请求不会写入新题目的草稿。录音权限被拒绝时可以使用键盘听写或上传文件，转写失败可手动重试。

转写接口只接收学生主动选择的音频与通用的中文数学/编程词汇提示，不发送题目答案、聊天历史或学生身份。原始音频不长期保存；未确认的转写文字只放在浏览器草稿中，点击发送后才进入原有聊天和报告流程，练习模式仍只给引导提示。SQLite 版本 8 增加 `ai_voice_attempts`，仅存账号、请求时间和完成标志用于限流，超过一天自动清理：每账号 5 分钟 10 次、每天 60 次，一次仅转写一段，全站同时最多两段。模型通过 `MATH_AI_TRANSCRIBE_MODEL` 配置，密钥沿用现有 OpenAI 配置。实现依据：[OpenAI 文件转写](https://developers.openai.com/api/docs/guides/speech-to-text)。

### iPad 直接录音与 HTTPS

HTTPS 入口：**https://train.local:8443**。iPad Safari 首次使用时，打开 **http://train.local:8088/https** 下载本站公开根证书，按页面指引安装，再在“设置 → 通用 → 关于本机 → 证书信任设置”中信任 `Learning Local CA`，之后打开 HTTPS 入口并重新登录、允许麦克风。HTTP 入口继续支持文字、系统键盘听写和上传录音。两种入口使用独立的登录 Cookie，HTTPS Cookie 带 Secure 标志，学习记录使用同一数据库。[Apple 证书信任说明](https://support.apple.com/zh-cn/102390)、[浏览器麦克风的安全上下文要求](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia)。

首次安装 HTTPS 代理（在 train.local 的仓库中执行）：

```bash
/Users/alpha/miniconda3/bin/conda run -n alpha1 python deploy/https.py
bash deploy/update.sh
```

安装器校验官方 Caddy 2.11.9 Apple Silicon 压缩包的 SHA-512，创建用户级 `local.improve-learning.https` LaunchAgent，监听 8443 并反向代理至 127.0.0.1:8088。自动续签的本地 CA、私钥、代理二进制和 `site.json` 全部在仓库外 `~/learning-data/https/`，不会写入 Git；安装器不会修改任何设备的系统证书信任。Flask/Waitress 只信任回环代理的 HTTPS 协议头，局域网客户端不能通过伪造请求头切换安全会话。后续按原流程 `bash deploy/update.sh` 发布即可，代理独立运行。日志在 `~/learning-data/logs/https-error.log`。

## 本地开发

项目约定使用 Conda 环境 `alpha1`（Python 3.11），见 `environment.yml`。已有环境时：

```sh
conda run -n alpha1 python -m pip install -r requirements.txt
conda run -n alpha1 python -m pytest -q tests
MATH_HOST=127.0.0.1 conda run --no-capture-output -n alpha1 python -m mathsite.server
```

访问 `http://127.0.0.1:8088`。默认数据库为仓库内被忽略的 `var/learning.sqlite3`；服务器使用仓库外路径。运行环境为 Flask / Waitress / Pillow，SQLite 与 OpenAI HTTP 客户端使用 Python 标准库。开发测试使用 pytest（本机 alpha1 已安装）。服务由生产 WSGI 服务器 Waitress 承载，不使用 Flask 调试服务器。

| 配置 | 默认值 / 用途 |
| --- | --- |
| `MATH_DATA_DIR` | 本地 `./var`；包含 SQLite 和生成的持久会话密钥 |
| `MATH_MEDIA_DIR` | 本地 `docs/初中数学/lessons/pythagorean/media/videos` |
| `MATH_HOST` / `MATH_PORT` | `0.0.0.0` / `8088` |
| `MATH_SECRET_KEY` | 可选；未指定时在数据目录生成并持续复用，不能放进 Git |
| `MATH_HTTPS=1` | 在配置 HTTPS 反向代理后开启 Secure 会话 Cookie；当前为局域网 HTTP |

所有写请求有 CSRF 校验，密码采用 Werkzeug scrypt 哈希，账号间记录隔离，SQLite 使用 WAL 和忙等待。当前版本面向信任局域网、开放自助注册；没有教师管理后台或公网部署配置。

## train.local 部署

- 代码：`/Users/alpha/works/improve-learning`
- 数据库：`/Users/alpha/learning-data/learning.sqlite3`
- 视频：`/Users/alpha/learning-data/media/pythagorean/`
- 数据库备份：`/Users/alpha/learning-data/backups/`
- 日志：`/Users/alpha/learning-data/logs/`
- 后台服务：`~/Library/LaunchAgents/local.improve-learning.plist`
- Conda：`/Users/alpha/miniconda3/bin/conda`，环境 `alpha1`

**日常发布：先把改动 commit / push 到 GitHub，再登录服务器 pull 发布。**

```sh
ssh alpha@train.local
cd /Users/alpha/works/improve-learning
bash deploy/update.sh
```

`update.sh` 检查工作区干净 → SQLite 在线备份 → `git pull --ff-only origin main` → 安装依赖 → 核对视频清单 → 仅增量建表 → 更新并重启 launchd 服务 → 检查 `/healthz`。可直接一行执行：

```sh
ssh alpha@train.local 'cd /Users/alpha/works/improve-learning && bash deploy/update.sh'
```

首次安装（代码与视频就绪后）或仅重启当前代码：

```sh
/Users/alpha/miniconda3/bin/conda run -n alpha1 python deploy/manage.py install
```

这是 macOS 当前用户的 LaunchAgent，会在 alpha 登录时启动并在进程退出后重启；关机重启后需 alpha 登录。不更改其他网站或系统服务。

### 视频单独发布，绝不进入 Git

所有 MP4、WAV、AIFF、SQLite 数据库、密钥和本地完整离线包均已忽略。Git 中的 `index.html` **只引用视频路径，不内嵌 Base64 视频**。视频配音由作者本机预先生成；播放不调用 OpenAI。学生主动使用语音输入时，音频交由 OpenAI 转写；点击发送求助时，才发送提问、相关课程/题目上下文及勾选的作答附件。

新增或修改视频时，从制作机器单独上传：

```sh
rsync -av docs/初中数学/lessons/pythagorean/media/videos/ alpha@train.local:/Users/alpha/learning-data/media/pythagorean/
```

媒体清单 `data/video-manifest.json` 保留在 Git 中，部署时逐个校验 SHA256。只有视频改变才需要再次上传；普通代码发布只需 pull。不要使用 `git add -f` 强制添加媒体或本地数据。

静态讲义重新构建：

```sh
ruby docs/初中数学/lessons/pythagorean/tools/build.rb
```

新版课程使用 `data/lesson-script.json` 维护 12 节的 92 段旁白、动画提示和 26 个思考点。修改后依次执行 `tools/course-data.rb`、`tools/build-videos.rb`、`tools/build.rb` 和 `tools/check-video.rb`。OpenAI 逐段生成语音，`tools/timed-speech.rb` 按 WAV 实际采样长度生成时间轴，动画与暂停点共用这一时间轴；每段后保留 0.6 秒的停顿窗口。视频共约 21 分 38 秒，学生思考与反馈时间另计。

静态 `index.html` 保留自由探索几何演示，并链接到网站的互动视频课程。需要登录保存的选择、反馈、恢复与报告统一在 Python 网站完成，离线文件不提供这些功能。

### 备份与恢复

```sh
/Users/alpha/miniconda3/bin/conda run -n alpha1 python deploy/manage.py backup
```

脚本使用 SQLite backup API，兼容正在运行的 WAL 数据库。恢复时先停止本服务，保存当前数据库及 WAL/SHM 文件，将备份复制为 `learning.sqlite3`，再运行 `manage.py install`。发布不删除、重建或清空任何学生记录。备份需要自行定期归档到另一台机器。

## 代码结构与扩展

- `mathsite/__init__.py`：应用工厂、账号、课程、练习、报告、导出与媒体路由。
- `mathsite/db.py`：持久化表结构、版本标记、请求连接；只进行非破坏性初始化。增加字段应在这里新增明确的版本迁移。
- `mathsite/content.py`：26 道客观题、3 道手写题、13 个知识点、讲义对应关系；答案只由服务端在提交后返回。
- `mathsite/ink.py`：笔迹校验、锁定底图、SVG 快照与不可覆盖的提交版本；数据库版本 2 增量迁移保留已有作答。
- `mathsite/static/ink-model.js`、`ink.js`：坐标与撤销模型、画布交互、本机缓存和版本同步。
- `mathsite/analysis.py`：可解释的证据汇总与下一步规则。
- `mathsite/real_exams.py`：原卷题库导入、知识点与主章节筛选、实盘练习、原稿与反馈、独立统计；`templates/real_*.html` 为实盘界面。
- `mathsite/guided.py`、`static/guided-model.js`、`static/guided-player.js`：有顺序的推导选择、反馈确认、播放暂停与刷新恢复。数据库版本 4 只新增选择记录和完成记录；旧笔记、笔迹与练习保留。讲解中的选择单独出现在报告中，不并入独立练习得分率。
- `mathsite/assistant.py`、`openai_client.py`：上下文绑定、持久聊天、辅导规则、答案检查、证据线索与服务器 API 调用。
- `mathsite/templates/`、`static/`：响应式页面，KaTeX 使用仓库本地资源。
- `tests/test_site.py`：身份隔离、CSRF、持久化、重复提交、提示、加权统计、视频暂停解锁与媒体 Range 请求。
- `tests/test_real_exams.py`：795 题与来源逐条核对、关联与媒体完整性、幂等导入、筛选、答案保护、身份隔离、分值加权、手写恢复与订正、完整轮次及实盘 AI 上下文。
- `tests/test_guided.py`、`tests/guided-model-check.js`：26 个思考点的顺序、重复请求、反馈恢复、账号隔离、完成与导出；`tools/check-video.rb` 核对每段语音边界与暂停窗口。
- `tests/test_ink.py`：迁移保留旧记录、草稿版本冲突、原稿与订正隔离、待评阅统计、数据校验与导出；`tests/ink-model-check.js` 可用 macOS JavaScriptCore 的 `jsc` 运行，检查缩放坐标、撤销和橡皮模型。
- `tests/test_assistant.py`：上下文签名、账号隔离、答案防泄漏、提示记录、聊天恢复/重试、手写附件、证据引用、完整导出与密钥加载；默认使用模拟 API，不产生外部调用。
- `deploy/`：macOS 后台运行、校验、备份与 pull 发布。

当前单章路由明确标识 `pythagorean`，练习会话带章节字段。增加下一章时，可把内容注册为章节配置，再复用作答表、评阅规则和报告模板。网站不会对未开放章节伪造课程或学生表现。

## 多学科学习与 C++ 模块

网站现在以“知行学习”为学科入口。数学原有章节、视频、手写、实盘和学生记录保持兼容；C++ 通过独立 Blueprint 和增量数据库表加入。入口 `/cpp/`，编程报告 `/cpp/report`，数学空间 `/subjects/math`，原有数学 URL 继续有效。

CCF 三册教材整理为 **24 章、133 个小节**。每个小节直接提供站内视频、OpenAI 旁白、随讲解变化的演算图、完整文字推导和经过实际编译运行的 C++17 示例，无需学生先翻教材。入门篇每节安排 2–6 次选择预测，基础篇和提高篇每节两次：关键结论前暂停，提交后显示逐项反馈，确认阅读后继续。视频与逐步图解共用时间轴；支持倍速、回看已解锁步骤、刷新恢复。视频不可用时仍可使用完整的逐步图解。

SQLite 版本 7 增加 `cpp_video_answers` 和 `cpp_video_progress`，按学生、知识点和课程版本保存首次预测、题目快照、反馈确认和学习位置。报告按小节列出真实预测中的卡点；视频完成仅表示完成学习流程，不当作独立掌握。旧版 48 次章节预测及全部代码记录继续保留。小节 AI 助手关联具体课程上下文，对话继续存入 SQLite。

每章另有一道本站原创 Try 代码题（共 24 题）。入门篇另已逐项整理 223 项教材练习、实验与思考；基础篇和提高篇目前仍为每章配套题。一题通过不等同于全章掌握。原书 PDF 和例题/练习页入口作为可选参考；扫描版省略空白页造成的页码偏移已分段校准。

学生可编辑 C++17、输入 stdin、编译运行或提交服务端测试。编译诊断显示行列，可点击定位。草稿使用本地缓存与 SQLite 版本冲突检查；代码、输入、运行输出、测试结果、求助情况和反思分别保留不可变尝试记录。请求 token 防止网络重试重复执行，重启后过期任务标为中断，可重新运行。报告使用最近一次有效提交，排除系统故障；区分首次预测、试运行、独立通过与提示后通过。HTML 报告可下载，JSON 包含完整尝试及关联 AI 对话。

### 安装教材（文件不进 Git）

在开发机：

```sh
conda run -n alpha1 python scripts/install_cpp_books.py --source ~/Downloads/CCF
```

服务器将三个已校验文件放入 `/Users/alpha/learning-data/books/cpp/{intro,basic,advanced}.pdf`，默认与数据库同属 learning-data 目录。也可设置 `CPP_BOOK_DIR`。教材仅登录后可访问，更新脚本会核验 SHA-256。`scripts/build_cpp_catalog.py --source ~/Downloads/CCF` 可从源文件重新构建版本化目录与引导内容，需要 Poppler 的 `pdftotext`。教材及视频独立同步，日常仍在服务器执行 `bash deploy/update.sh` 拉取并发布代码。

### C++ 视频制作与发布

课程脚本及媒体校验清单为 `mathsite/data/cpp-course.json`。MP4、WAV、教材原文和生成中间文件仅存于 Git 忽略的 `var/`；服务器 MP4 位于 `/Users/alpha/learning-data/media/cpp/`，可通过 `CPP_MEDIA_DIR` 覆盖。发布前独立同步清单中的媒体，`deploy/update.sh` 会检查 133 个视频的 SHA-256，缺失时中止发布。

制作工具在 `scripts/cpp/`：`source_plan.py` 提取小节来源，`author_course.py` 编写原创讲解，`review_course.py` 核对来源覆盖、推导、动画、选择题并实际编译运行示例；`review_questions.py` 独立复算选择题及逐项反馈；`build_media.py` 缓存 OpenAI 配音并调用 macOS AVFoundation 渲染；`publish_course.py` 仅收录来源审核和媒体签名均匹配的课程。教材片段交给 OpenAI 前需要明确授权；制作请求设置 `store=false`，不发送学生记录。首次编译本地渲染器：

```sh
swiftc -parse-as-library scripts/cpp/render-video.swift -o /private/tmp/cpp-video-render
swiftc -parse-as-library scripts/cpp/render-code-video.swift -o /private/tmp/cpp-code-video-render
# 课程审核通过后制作；可以在命令后追加小节 ID，只重做指定小节。
conda run -n alpha1 python scripts/cpp/build_media.py
conda run -n alpha1 python scripts/cpp/publish_course.py
```

WAV 时长按实际 PCM 数据计算，避免流式音频头的占位长度使动画时间轴失真。`check_media.swift` 核验真实 MP4 的音轨、画面尺寸、时长和每段画面变化。生成内容虽经复核，仍应结合学生实际反馈持续校订。

入门篇全书按 **5 章、26 节、140 个编号例题** 组织，包含星号例题及附录 A/B/C。`code-walkthrough-v1` 逐帧展示代码高亮、变量变化、循环与数组中间状态，旁白与每帧准确同步；关键结论前暂停预测，提交并确认反馈后继续。每个例题的原始方法、安全修正版和实际输出均能在视频后查看；教材错误、平台限制和补充演示单独说明。

每章的 **课后练习** 有独立入口 `/cpp/exercises/<chapter-id>`，按小节分组，可筛选尚未提交、需要复习/核对和已提交；章节目录、视频和编辑器之间可互相跳转。练习与实验保留原题条件、代码与样例，版本化草稿、解释、编译/运行结果存入 SQLite，AI 上下文关联具体题目和知识点。唯一结果题自动核验；多解题、阅读预测和有歧义的教材实验记录过程并待核对。报告按章汇总逐题证据，不将试运行或故意制造的编译错误等同于知识缺口。全书清单为 `mathsite/data/cpp-textbook-intro.json`；第一章旧题 ID 和历史记录保持兼容，旧清单仍保留供版本核对。

完整入门篇制作流程（需先取得教材外传授权）：

```sh
conda run -n alpha1 python scripts/cpp/rebuild_intro.py inventory
conda run -n alpha1 python scripts/cpp/review_intro_inventory.py
conda run -n alpha1 python scripts/cpp/intro_pipeline.py
conda run -n alpha1 python scripts/cpp/assemble_intro.py
conda run -n alpha1 python scripts/cpp/publish_course.py
```

原文抽取保留跨页题目，目视校正记录在 `textbook_source.py`；逐例作者、逐项源文审核、隔离编译、逐帧讲解审核、选择题复算与媒体签名分别留存可恢复证据。审核未通过时停止该节发布，修订后重试；未经核验的参考解、原文及媒体都留在 Git 忽略的 `var/`。

基础篇已按 **9 章、44 节、102 个编号例题** 对照教材重制，包含 **44 项教材练习、192 次暂停预测、约 346 分钟讲解**，复用入门篇的逐帧代码演算、反馈确认和报告记录。制作与审核证据保存在 Git 忽略的 `var/cpp-course/basic-rebuild/`，组装前校验来源、程序、讲解、选择题和媒体签名。教材例题完整实现与实际输出可在视频后查看，章末练习独立进入 `/cpp/exercises/basic-01` 至 `/cpp/exercises/basic-09`；没有原书练习的章节保留明确标注的本站拓展题，不虚构教材题。各书已发布的练习清单由 `cpp_content.py` 统一加载，基础篇发布清单由组装命令生成到 `mathsite/data/cpp-textbook-basic.json`。

基础篇制作与核验（沿用已获得的三册教材外传授权）：

```sh
CCF_TEXTBOOK_BOOK=basic conda run -n alpha1 python scripts/cpp/textbook_pipeline.py
CCF_TEXTBOOK_BOOK=basic conda run -n alpha1 python scripts/cpp/assemble_textbook.py
conda run -n alpha1 python scripts/cpp/publish_course.py
```

`textbook_pipeline.py --ids basic-01-s01` 可按节恢复。清单、原文核对、隔离编译结果、讲解和思考题审核分别按内容签名缓存；完成事件会立即结束流式读取。基础篇源文按实际标题分界，保留章导言、同页上一节尾部及章末练习；图形的目视校正附在 `textbook_source.py`。旧版程序不兼容、未定义行为、文件准备和补充演示均应在课程里说明。字符柱状图题按行列位置核对，不能仅比较空白分割后的符号。媒体仍独立同步，不提交 Git。

### 编译运行环境与限制

当前执行后端针对现有 **macOS train.local + Apple Command Line Tools**，使用系统 Seatbelt (`sandbox-exec`) 同时限制编译器和生成程序，**不支持无隔离回退**。只允许读取工具链/系统库/本次工作目录；运行阶段只允许写本次 scratch 目录，禁止联网、派生进程和读取账号目录/数据库/密钥。编译器使用固定参数和净化环境，不接受学生编译选项。限制编译 15 秒/768 MB、单次运行 3 秒/256 MB、CPU、输出 64 KB、文件大小/数量、并发两项、每学生一个任务与五分钟 20 次；任务完成清理临时目录。进程监视由 psutil 实现，内存限制为采样终止，不是 VM 的硬隔离。

这是适用于当前内网教学部署的受限本机执行器；`sandbox-exec` 已被 Apple 标记 deprecated，不能描述成容器或虚拟机隔离。若改为公网陌生用户运行，应迁移至专用执行主机/容器或微虚拟机，不让编译服务与学习数据库共用主机。非 macOS 环境保留编辑和记录功能，运行返回明确的环境不可用。发布前会执行真实隔离编译与运行检查。

验证：

```sh
conda run -n alpha1 python -m pytest -q
CPP_RUNNER_TEST=1 conda run -n alpha1 python -m pytest -q tests/test_cpp_runner.py
```

第二组需要 macOS 编译沙箱，实际运行 24 题参考实现，并测试诊断、错误输出、死循环、输出上限、编译期私有文件读取和运行期文件/网络/fork 拒绝。参考实现仅用于服务端回归测试，页面和 AI 练习上下文不下发答案或隐藏测试。


## 读书中的学习方法

波利亚《怎样解题》已归入统一的 `/reading/` 书架，新导读入口为 `/reading/how-to-solve-it`。首页和顶部导航统一从“读书”进入；旧 `/methods` 会跳转到书架中的这本书，旧 `/methods/how-to-solve-it` 及其锚点和下载参数继续可用。收藏身份与按账号区分的浏览器草稿存储键保持不变，收藏中的入口指向新地址。沿用网站登录，包含四步解题流程、5 个原书例题、交互图示、分层提示、迁移练习与解题工作纸。在线阅读与离线下载共用 `docs/how-to-solve-it.html`，不需要同步教材 PDF 或视频。

工作纸沿用导读的浏览器本地保存，在线版以账号 ID 区分草稿；离线版使用独立的本地草稿。支持导出 JSON 和打印 PDF，暂不写入 SQLite、不计入学科报告。页面会明确提示保存范围；更换设备前请导出备份。


## 全站题目收藏

`/favorites/` 为“我的收藏”，通过首页或右上角的个人中心进入。实盘目录与作答/反馈、数学练习与手写题、数学和 C++ 视频思考题、编程教材练习/实验/配套题/例题、旧版章节预测，以及《怎样解题》例题和迁移练习均可收藏。按钮异步保存，不提交答案、不刷新答题纸；按课程、类型、章节与关键词筛选，支持分页、取消收藏和 JSON 导出。

SQLite 版本 9 增量新增 `question_favorites`，按 `(user_id, kind, target)` 唯一保存；各轮练习收藏同一道题不会重复。只保存服务端核验的题目标题、题干摘要和来源标识，不接受客户端指定链接、答案或归属账号；CSRF 和登录校验沿用全站规则。视频题关联课程指纹，旧版本失效时保留摘要并允许取消，不误指向新版题目。

从收藏启动数学或实盘练习会建立独立单题轮次，保留原有作答；编程题回到其原有编辑器和草稿。视频题仍遵守原有解锁与反馈流程。收藏不计入掌握度，清单可在 `/favorites/export` 单独导出，也包含在数学完整学习记录导出中。`mathsite/favorites.py` 集中维护各题目来源的解析与跳转规则；后续新增课程类型应在这里注册，并在题目界面调用统一收藏控件。

旧版 C++ 章节预测通过章节页的“打开旧版章节预测”或收藏链接访问，继续按顺序解锁；学习方法题只摘取标记的题干段落，不包含展开的提示与解答。切回页面会同步收藏状态，较早的查询不会覆盖刚完成的收藏操作；网络失败保留上次确认的状态，可再次点击重试。

收藏回归测试：`conda run -n alpha1 python -m pytest -q tests/test_favorites.py`。前端交互检查可在仓库根目录运行 `/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc tests/favorites-check.js`，覆盖收藏/取消、重复点击、旧查询覆盖、断网重试、登录过期、超时及视频切题。

## 个人中心与练习历史

全站右上角的“个人中心 · 学生代号”和首页入口指向 `/profile/`，内含“我的收藏”和“练习历史”，显示当前账号的收藏题数与练习记录数。个人中心、收藏与历史页面可互相切换；学习方法在线导读也提供相同的账号入口。

`/profile/history` 汇总当前账号的数学练习提交、真题实盘提交和 C++ 代码记录，按时间倒序排列，每页 20 条，可按类型筛选。每次重复练习均保留独立记录，题目标题取自当次快照，点击可回到当次作答与反馈。手写题标为待评阅，C++ 试运行与提交评测分别标注。未提交草稿及视频中的教学预测仍在原学习页面与报告中查看。页面只读取现有记录，无需增加数据库表，也不会重新评分。

`tests/test_profile.py` 覆盖登录保护、导航与空状态、账号隔离、三类记录与详情链接、时间排序、重复作答分页、历史题目快照及手写待评阅状态。

## 密码学专题与本地引用

`/reading/rsa-to-ecc` 收录用户提供的《从 RSA 到椭圆曲线加密到后量子加密》：保留 10 节正文，修复纯文本粘贴中的公式上下标，重绘 7 组图解，并补充 8 道解释与迁移自测。原始输入在 `docs/reading/rsa-to-ecc.txt`，生成脚本为 `scripts/reading/build_crypto_reader.py`，正文是独立 HTML，不依赖外部脚本、字体或图床。第 8 节单独注明 Chrome 公告 2026-12-11 的适用范围补充，不把原稿日期更新成已全面核查的日期。

67 条引用去重为 58 份：16 份 PDF、42 份 HTML。57 份原文件下载成功；NSA 官方网页直接请求返回 HTTP 403，以从官方页面提取的正文快照归档，清单明确标记 `extracted`，不冒充原始网页。HTML 另有移除脚本、表单和外部资源的正文阅读版，原始 HTML 仅作为附件下载。MathWorld 公式图片保留其替代文本；阅读版不保证原站所有图像与排版相同。进一步阅读链接保留来源地址，不递归下载整站。

- 版本控制：正文、原始输入、构建脚本、`docs/reading/rsa-to-ecc-sources.json`（来源、最终 URL、日期、大小和 SHA-256）。
- 本地归档：`var/reading/rsa-to-ecc/`；生产归档：`/Users/alpha/learning-data/reading/rsa-to-ecc/`。通过应用配置 `READING_ASSET_DIR` 可覆盖其父目录，默认取 `$MATH_DATA_DIR/reading`。
- `/reading/rsa-to-ecc/sources/<引用编号>` 读取本地文件，保留引用中的页码/章节片段；`?download=1` 下载原文件（提取页下载快照）。全部入口沿用网站登录。
- `/reading/rsa-to-ecc/bundle` 下载 ZIP，解压后打开 `index.html` 即可阅读正文和全部引用；站外的进一步阅读链接仍需联网。单独下载 HTML 只保证正文、图解和自测离线可用。
- 在归档文件就位后执行 `conda run -n alpha1 python scripts/reading/build_crypto_reader.py` 重建正文和 ZIP。若需从原始 HTML 重建正文快照，先运行 `scripts/reading/sanitize_crypto_sources.py`（构建环境需 `beautifulsoup4`，线上运行不依赖它）。发布时需同步 Git 代码，并单独同步归档目录；文件不进入 Git。

## 新增读书导读

- `/reading/investment-valuation`：《投资估值》第三版（2012）的中文主题导读。9 个主题覆盖估值基础、现金流、增长、终值、模型匹配、倍数与特殊资产，提供全部 34 章 PDF 页序索引、9 幅关系图、9 组自测，以及金额/年数/折现率可调整的现值演示。教学数值不对应现实证券。
- `/reading/wanli-1587`：《万历十五年》三联书店 1997 年版，按原书 7 章提供人物与制度导读、7 幅关系图、逐章自测、综合问题与读书工作纸。区分史实、作者解释和读者推测。

- `/reading/neftci-ch02-no-arbitrage`：Neftci《金融衍生品数学导论》第二版第二章重写读本，以 Synthetic Probabilities（合成概率）为主线。证明全景先介绍无套利原理、两状态支付表与符号，再陈述定理并展开七步完整演算。每步与后文详解双向链接。根据书页 19–23，从状态价格经银行方程推导 q=Rψ 与折现合成期望；区别真实概率、合成概率与状态价格。正文用两状态边界交易和复制组合完整证明两个方向，补充一般有限状态的零成本收益空间证明。用支付矩阵、增广矩阵的秩与 Stiemke 择一定理解释严格正解，用报价平面和零成本支付图对照套利条件。含 4 幅 SVG 图、3 个交互实验与 8 道自测，支持离线保存与打印。正文与来源索引分别为 `docs/reading/neftci-ch02-no-arbitrage.html`、`docs/reading/neftci-ch02-source.json`。

三页均为独立 HTML，在线阅读和下载沿用登录保护；自测不上传或记录成绩。原书版本、SHA-256 与页序记录在各自 `docs/reading/*-source.json`；原 PDF 不进入 Git 或服务器。导读为概念梳理，不是逐页翻译；历史扫描版的目录经图像核对，正文通过系统 OCR 辅助阅读。

# 知行数学 · 初中数学学习网站

Python / Flask + SQLite，当前开放 **勾股定理** 一章。复用仓库中 12 幕几何讲义与 24 段 OpenAI 配音视频，提供 26 道客观练习、3 道递进手写题、13 个知识点的证据汇总和学习报告。网站入口：**http://train.local:8088**（能访问 train.local 的局域网设备）。

## 学生使用

1. 创建自己的学生代号和密码，登录学习空间。
2. 进入知识讲解。视频结束后写下思路，或明确选择“暂时不会”，提交成功后继续推导；提示与回答保存到服务器。
3. 选择基础、应用、迁移，或针对一个知识点练习。每轮最多 6 题，优先未做题目。记录自己的关键步骤、信心和帮助情况。
4. 提交后查看客观结果与解题依据；打开学习报告，查看需要核对的地方、尚未测到的知识点和下一步练习。
5. 可下载报告 HTML 或导出全部作答 JSON。服务器数据库长期保留历史提交，不依赖浏览器 localStorage。

自动反馈核对的是选择题结果，**不自动评判自由回答或解题步骤**。分数按题目分值加权，同题汇总取最近一次；所有原始尝试仍保存。一次错误只标为待核对，未测不是不会，提示后的正确与看过反馈后的原题重做不会算作新的独立掌握证据。报告不会给出未经验证的“掌握度百分比”。题库为教学自编题，不代表官方考试量规；题库版本和题干快照随每次提交保存。

### iPad 手写与画图

- 练习和视频思考题均配答题纸，支持 Apple Pencil、鼠标和手指。触摸设备默认“笔写，手指移动”；也可切换为手指书写。支持双指缩放、展开答题纸、直线、整笔橡皮、撤销/重做、颜色与方格。题目底图锁定，清空只移除学生笔迹，且可以撤销。
- “开始三道手写题”依次练习求边计算、面积证明和辅助线。可直接在底图上标注，再在空白处列式。文字框仍可使用。
- 每次落笔结束先保存本机草稿，再自动同步服务器。浏览器 IndexedDB 与 localStorage 提供草稿恢复；也可下载/导入当前题目的 JSON 备份。断网后已打开的答题纸仍能书写，**正式提交和重新打开网站需要联网**。清理浏览器数据会删除未同步草稿，应先同步或下载备份。
- 同一题在多窗口或多设备同时编辑时，版本检查会阻止静默覆盖，提示先备份再选择本机或服务器版本。
- SQLite 保存原始笔迹坐标、题目与底图快照、文字和 SVG 图像快照；首次提交保持不变，查看参考后的订正另存版本。报告可以查看原稿与订正，下载的 HTML 内嵌图像，JSON 导出含全部版本。
- 手写题标为“待评阅”，不计入自动得分或当成错题；订正不作为新的独立掌握证据。本版没有手写识别或 AI 自动批改，记录可导出后进一步分析。

浏览器测试覆盖鼠标书写、刷新恢复、服务器断线后重连、提交和订正；Apple Pencil 的延迟、防误触与双指操作仍需在实际 iPad 上确认。

## 本地开发

项目约定使用 Conda 环境 `alpha1`（Python 3.11），见 `environment.yml`。已有环境时：

```sh
conda run -n alpha1 python -m pip install -r requirements.txt
conda run -n alpha1 python -m pytest -q tests
MATH_HOST=127.0.0.1 conda run --no-capture-output -n alpha1 python -m mathsite.server
```

访问 `http://127.0.0.1:8088`。默认数据库为仓库内被忽略的 `var/learning.sqlite3`；服务器使用仓库外路径。运行环境只需 Flask / Waitress，SQLite 来自 Python 标准库。开发测试使用 pytest（本机 alpha1 已安装）。服务由生产 WSGI 服务器 Waitress 承载，不使用 Flask 调试服务器。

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

所有 MP4、WAV、AIFF、SQLite 数据库、密钥和本地完整离线包均已忽略。Git 中的 `index.html` **只引用视频路径，不内嵌 Base64 视频**。音频由作者本机生成，不要求服务器配置 OpenAI 密钥；学生答案不发送给 OpenAI。

新增或修改视频时，从制作机器单独上传：

```sh
rsync -av docs/初中数学/lessons/pythagorean/media/videos/ alpha@train.local:/Users/alpha/learning-data/media/pythagorean/
```

媒体清单 `data/video-manifest.json` 保留在 Git 中，部署时逐个校验 SHA256。只有视频改变才需要再次上传；普通代码发布只需 pull。不要使用 `git add -f` 强制添加媒体或本地数据。

静态讲义重新构建：

```sh
ruby docs/初中数学/lessons/pythagorean/tools/build.rb
```

需要单文件离线视频讲义时，使用 `--embed-video` 生成被忽略的 `offline.html`，自行分发；不要提交该文件。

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
- `mathsite/templates/`、`static/`：响应式页面，KaTeX 使用仓库本地资源。
- `tests/test_site.py`：身份隔离、CSRF、持久化、重复提交、提示、加权统计、视频暂停解锁与媒体 Range 请求。
- `tests/test_ink.py`：迁移保留旧记录、草稿版本冲突、原稿与订正隔离、待评阅统计、数据校验与导出；`tests/ink-model-check.js` 可用 macOS JavaScriptCore 的 `jsc` 运行，检查缩放坐标、撤销和橡皮模型。
- `deploy/`：macOS 后台运行、校验、备份与 pull 发布。

当前单章路由明确标识 `pythagorean`，练习会话带章节字段。增加下一章时，可把内容注册为章节配置，再复用作答表、评阅规则和报告模板。网站不会对未开放章节伪造课程或学生表现。

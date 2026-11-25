# IDEAS：想法缓冲区

> 层级：L2 状态｜状态：🚧 待评估｜必读：否｜最后更新：2026-11-25
> 规则：看到不相关 bug / 异味 / 改进点，只记录 + 报告，不擅自开工（`CONVERSATION_RULES.md` R-Meta-11）。

## 待评估

### 1. ✅ `doctor` 的 `rag_model` 检查路径与 embedder 不一致（已修，2026-11-25）

- **现象**：`data/models/bge-m3`（2.2G）存在、`aiflow rag index/search/index-datasheet` 均成功（1024 维），但 `aiflow doctor --profile <p>` 仍报 `[!] rag_model 缺少 bge-m3 模型`。
- **证据**：`aiflow/doctor/checks.py:94` 检查 `Path.home()/".aiflow"/"models"/"bge-m3"`；`aiflow/cognition/rag/embedder.py:52` 使用 `<repo_root>/data/models/bge-m3`；`aiflow/core/paths.py:20` 定义 `MODELS_DIR = DATA_DIR / "models"`。
- **建议**：doctor 优先用 `MODELS_DIR`（工具侧 data/models），再回退 `~/.aiflow/models`；补一条契约测试（模型在 data/models 时 doctor 为 ok）。
- **修复（2026-11-25）**：`aiflow/doctor/checks.py` 新增 `_find_rag_model()`，按 `aiflow.core.paths.MODELS_DIR/bge-m3` → `~/.aiflow/models/bge-m3` 顺序查找；`tests/unit/test_doctor_rag_model.py` 2 条（工具侧命中 + 旧路径回退）；全量 1230 passed + 1 skipped。

### 2. ✅ `init` 生成 v1 profile，首次 `doctor` 对 qt-qmake 误报交叉编译器缺失（已修，2026-11-25）

- **现象**：`aiflow init` 对 qt-qmake 只生成 `version: 1` + `build.adapter: qmake`；随后 `doctor` 报 `build.toolchain.path (cross compiler bin dir)` 缺失，但本轮只想 host build，不需要交叉编译器。要跑 `build --host` 还必须手改为 v2。
- **证据**：`aiflow/tools/init.py:_render_yaml` 固定 `version: 1`；`aiflow/doctor/checks.py:414-423` 对 v1 `qt-qmake` 走 `build.toolchain.path` 分支；`aiflow/core/profile.py:select_build` 要求 v2 才支持 `--host/--target`。
- **建议**：init 对 `qt-qmake` 直接生成 v2 `build.host` 骨架（探测 qmake + pro_file + 工具侧 build_dir），或 doctor 的 v1 qt-qmake 分支区分"只做 host"；保持用户手填 board/deploy 的 unknown。
- **修复（2026-11-25）**：`aiflow/tools/init.py` 对 `qt-qmake` 输出 v2 `build.host`（`shutil.which("qmake")`、唯一根 `.pro`、工具侧 `<workspace>/build-host`），多个/缺失 `.pro` 或 qmake 不在 PATH 时写入 gaps；`tests/unit/test_init_qmake_v2.py` 2 条（v2 骨架 + doctor 不再要求交叉编译器）；真实验证 `test_camera_qt` init → doctor 仅缺 deploy.host/target_dir；全量 1232 passed + 1 skipped。

### 3. datasheet hybrid 检索对泛化中文 query 有跨手册偏置（2026-11-25 真实项目演练观察）

- **现象**：`rag search-datasheet "CE CSN 引脚控制"` 前三名全是 HC32L110 页面；改成 `"Si24R1 CE pin"` 后第一名命中 SI24R1 第 7 页 Pin Information。
- **证据**：两次检索的 `keyword_score` / `page` 输出（工具侧 `data/rag_db/test_camera_qt_datasheet`）。
- **建议**：不是 bug，但可评估"query 中的型号 token → 手册名加权"或按文件分组展示；等真实检索痛点再动。

### 4. `core/skill.py` 的 `prompt.md` 加载器在 LLM 退役后无调用方（2026-11-25 文档清理发现）

- **现象**：`load_skill_prompt` / `list_skills` 仍有单测，但 `aiflow/` 内无调用方；`skills/` 下只有 case 模板/症状词表，无 `prompt.md`。
- **建议**：评估删除或改造为确定性模板加载器；本轮只清理文档引用，不动代码。


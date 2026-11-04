# BOOTSTRAP：新对话接手必做清单

> 这是强制清单，不是参考。跳过任一项 → 后续工作不可信。

## 1. 读文档（按顺序）
- README.md（总纲）
- docs/PROGRESS.md（进度 + 待办 + 缺口）
- 本文件

## 2. 跑健康检查（必须全 PASS）
    cd ~/aiflow && source .venv/bin/activate
    ./scripts/health_check.sh

末尾输出必须是 `✅ 全部通过`。有 FAIL 就停下来问用户，不要自己修。

## 3. 验证 PROGRESS 说的是真的
PROGRESS 里每个 ✅ 都附了一条验证命令。逐条跑一遍。
跑不过就是 PROGRESS 和实际不符，立刻告诉用户。

## 4. 跟用户确认待办
复述 PROGRESS §3/§4/§5 的具体待办项，让用户选从哪开始。
不要自作主张选任务。

## 5. 就绪话术
"已读完文档，health_check 全 PASS，确认待办为 [...]，从 [用户指定项] 开始。"

## 严禁
- 不跑 health_check 就写代码
- PROGRESS 说 ✅ 就直接信任不验证
- 在 ~/aiflow 上跑 git reset --hard（演练去 ~/tmp/merge-demo）
- 一轮给 5+ 个文件让用户同时粘
- 跑完不 commit 就结束一轮

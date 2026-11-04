# BOOTSTRAP：新对话接手必做清单

> 这是强制清单，不是参考。跳过任一项 → 后续工作不可信。

## 第 0 步：读三份文档（严格按序）

1. `README.md` —— 项目定位、架构、契约。**500+ 行，分段 cat**：

   ```bash
   cat ~/aiflow/README.md | head -200
   cat ~/aiflow/README.md | sed -n '200,400p'
   cat ~/aiflow/README.md | sed -n '400,$p'
   ```

2. `docs/PROGRESS.md` —— 进度、待办、已知缺口（阶段 0-6 已完成部分可略读）
3. 本文件 `BOOTSTRAP.md`

## 第 1 步：跑 health_check（必须全 PASS）

```bash
cd ~/aiflow && source .venv/bin/activate && ./scripts/health_check.sh
```

末尾必须是 `✅ 全部通过`。有 FAIL 就停下来问用户，不要自己修。

**health_check 已覆盖的验证**（不需要单独跑）：

- PROGRESS 表格里“验证：xxx”那 7 条命令
- 全部单元测试
- 关键源码符号存在性
- 文档存在性

## 第 2 步：复述并确认待办

向用户复述：

- aiflow 是什么、完成到哪阶段、最近 commit
- PROGRESS §3（阶段 6 剩余）/ §4（阶段 7 MCU）/ §5（阶段 8 持续演进）**逐条列出**
- 问：从哪项开始？还是按阶段顺序？

**不要自作主张选任务。**

## 第 3 步：开发前必须知道的 5 条工作方式

本对话（前序）积累的硬规则，必须延续：

1. **一次只给 1-3 个相关文件**。用户是手动 `nano` + 粘贴。一次给 5 个文件必漏粘。
2. **完整覆盖，不要碎片修改**。给“整个文件覆盖”，不要说“把第 X 行改成 Y”。
3. **绝对不要用 `python - <<'PY'` 里嵌 `write_text('''...''')`**——转义会出 bug。给多个文件时用 `cat > file <<'EOF'`（单引号防解释）。
4. **每轮结束前必须让用户 commit**。对话随时可能被截断，commit 是唯一保险。
5. **`~/aiflow` 是源码仓库，禁止 `git reset --hard` / `git merge` 演练**。演练走 `~/tmp/merge-demo`。

## 第 4 步：沙盒重建（第一次演练前做）

```bash
rm -rf ~/tmp/merge-demo && mkdir -p ~/tmp/merge-demo/.aiflow
cd ~/tmp/merge-demo
git init -q -b master && git config user.email t@e && git config user.name T
cat > .aiflow/profile.yaml <<'EOF'
version: 1
project: {name: merge-demo, root: ..}
workspace: {write_paths: [.], readonly_paths: []}
EOF
echo ".aiflow/artifacts/" > .gitignore
echo "line1" > README.md
git add -A && git commit -qm init
```

## 严禁

- ❌ 不跑 health_check 就写代码
- ❌ 凭“我理解了 PROGRESS”跳过第 0 步
- ❌ 在 `~/aiflow` 上跑 `git reset --hard`
- ❌ 一轮给 5+ 个文件让用户同时粘
- ❌ 跑完不 commit 就结束一轮
- ❌ 用 `python - <<PY` 内嵌 `write_text` 写多文件

## 发现不一致怎么办

health_check PASS 但代码有问题（例如某功能没落地）？→ 修完更新 PROGRESS，把对应 ✅ 改成 🟡，注明“health_check 覆盖不到，手动发现”。

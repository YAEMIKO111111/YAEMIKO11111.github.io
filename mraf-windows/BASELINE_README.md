# 研导·美赛 / MRAF｜可运行试点
**用途：** 两名新手与一名老手练习人类主导、Agent 执行、以证据验收的研究流程。面向训练，不是两道历年题的完整解答，也不是正式比赛提交物。

## 目的
先验收最短可复现闭环，再让三位研究员带真实数据走一次流程。各自对完整子问题负责，以读题、测量、模型、实验和表达形成自己的论证，互相审核。

## 具体操作
1. 解压后在项目根目录使用 Python 3.10+。无需额外依赖。先运行测试：
   `python3 -m unittest discover -s tests -v`
2. 做一轮小样（每次选新文件名）：
   - `python3 mraf_cli.py run tourism --out trial.json`
   - `python3 mraf_cli.py review tourism --candidate trial.json`；正式交接演练时，把单独收到的候选文件摘要加到 `--expected-sha256 <摘要>`。摘要只核对内容，不能认证审批人。
   - 可将 tourism 换成 tennis 或 evaluation。review 输出的是复算通过建议，不是人类批准。不要改 research/raw/ 里的样例原件。
3. 三人试跑时，从 research/tasks/TASK_TEMPLATE.md 复制任务单。确定人类负责人、独立审核员、实际输入版本和权限，再安排执行。将不同实例放到独立目录，只交接固定版本和证据。
4. 需要用 Codex 时，从项目根目录打开项目，确认版本能识别 .codex/agents 下配置与 .agents/skills 下技能。优先验收 mathematical_modeler、experiment_runner、independent_reviewer。不要将整个工作目录授权为可写给独立审核者；本版不证明工作区信任已启用、Codex 子 Agent 已启动或 Mac 权限已验证。
5. AI 使用演练附录：`python3 mraf_cli.py disclosure evidence/ai_use_synthetic.jsonl`。里面是格式占位记录，不能当成真实日志或正式附件。队员按当届规则检查适用的引用、附录和匿名。
   
## 文件指路
- docs/：原始架构、治理 G01–G05、建设检查记录；STATUS.md：当前状态和授权证据。
- .codex/agents/：七类角色配置；.agents/skills/：八个按需加载的流程入口；仅有文件不代表所有 Skill 已长期验证。
- workflows/：预测、评价、优化；research/：原件、任务、决策与正式成果占位；evidence/v02/：当前云上执行输出；evidence/ 为测试结果和历史样例。
- tests/：十三项自动化检查，包含错误注入和重跑不覆盖。

## 尚未验收
真实三人交接及其用时；真实比赛数据泛化；Codex 中自定义角色在受控环境活体调用；Mac 识别与真实权限拒绝。不要把这份试点宣传为成熟部署。

## 一键交接演练
- `python3 mraf_trial.py run trial-01`：固定脚本和原件版本，运行三个样例，另起进程复算，输出候选、复核结果和一份交接摘要。目录必须不存在，旧结果不覆盖。
- 交接时将输出的 manifest_sha256 通过受信渠道单独发给接收人。接收人执行 `python3 mraf_trial.py check trial-01 --expected-manifest-sha256 <摘要>`。检查不会执行接到的包内脚本；它只核对字节，不能认证人类身份或代替复算。
- 新的整体样例见 evidence/v03_trial/。此前的单项历史结果不应覆盖新验收证据。

## Mac 已验证的独立角色入口
如果 Codex 的工具不能按项目角色名调度子 Agent，可用 Python 3.11+ 和已登录的 Codex CLI，从根目录执行：
- `python3 mraf_role.py independent_reviewer --dry-run`：核对本次将加载的角色、模型、Skill 和哈希，不请求模型。
- `python3 mraf_role.py mathematical_modeler --task '只用 research/tasks/tourism.md 和 research/raw/tourism.csv 推导基准最优人数，不读候选结果，不写文件。'`
- `python3 mraf_role.py independent_reviewer --task '复算 evidence/v03_trial/candidates/tourism.json；不得批准或修改文件。'`
每次调用都是独立的只读会话，供人类分配任务和审阅输出，任务只适用于已授权的合成训练材料。若未来需处理私有数据或写入工作区，需另行配置适当权限。本入口不修改 Codex 全局配置、不依赖原生子 Agent 自动发现。

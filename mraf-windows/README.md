# 研导·美赛（MRAF）Windows 版｜检查点 06

以研导·美赛的检查点 06 为基线。保留七个研究角色、八项 Skill、三个合成演练和 G01/G02 的人工审批规则。可单独复制整个 `mraf-windows` 文件夹使用，保留 `.agents` 和 `.codex`，无需依赖仓库中的 `mraf` 目录。

## 1. 在 PowerShell 离线自检

安装 [Python 3.11 或更新版本](https://www.python.org/downloads/windows/)。打开 `mraf-windows` 文件夹，在地址栏输入 `powershell` 并回车，然后运行：

```powershell
py -3 -X utf8 .\mraf_windows.py self-test
```

没有 `py` 命令时，将文中的 `py -3` 换成 `python`。看到 `SELF-TEST OK` 即完成离线检查。该命令不安装依赖、不启动 Codex、不请求模型。无需更改 PowerShell 执行策略或用管理员身份运行研导脚本。

## 2. 生成一份交接包

```powershell
py -3 -X utf8 .\mraf_trial.py run '.\trial-01'
```

在仓库目录下选一个尚不存在的输出路径，程序不会覆盖旧结果。将命令输出中的 `manifest_sha256` 通过可信渠道单独交给复核人，然后在本地使用可信版本的研导脚本核验：

```powershell
$digest = Read-Host 'Paste the manifest SHA-256'
py -3 -X utf8 .\mraf_trial.py check '.\trial-01' --expected-manifest-sha256 $digest
```

核验只读取交接包，不执行包内的脚本。请直接传 ZIP 或原件，不要经由会修改行尾的编辑器复制交接文件。程序复算和摘要检查不能替代研究员审批。

## 3. 在 Windows 上调用专业角色（需另行实机验收）

先用干跑查看角色、模型与 Skill 映射，不需要安装或登录 Codex：

```powershell
py -3 -X utf8 .\mraf_role.py independent_reviewer --dry-run
```

实时调用需有已登录的[官方 Windows Codex CLI](https://learn.chatgpt.com/docs/codex/cli)，并按[官方 Windows 沙箱指南](https://learn.chatgpt.com/docs/windows/windows-sandbox)配置受支持的原生沙箱。下面命令仅在已验证本机支持 MXC 时使用；如果本机配置的是官方旧版 elevated 沙箱，把 `mxc` 换成 `elevated`。这是单次调用的设置，不写全局配置。

```powershell
py -3 -X utf8 .\mraf_role.py independent_reviewer --windows-sandbox mxc --task '仅复算 evidence/v03_trial/candidates/tourism.json。不要修改文件，不得批准。'
```

若 PATH 里只有 npm 的 `codex.cmd` 或官方二进制使用带架构的文件名，请用 `--codex-exe` 指定可信的原生 EXE 绝对路径（带空格请用引号）。脚本直接启动 EXE，不把任务文本交给 CMD 或 PowerShell 解释。启动失败请检查安装、登录和沙箱状态；不要改为全权限模式。

此入口请求独立、临时、只读会话，默认模型沿用基线。建议先用合成数据验收有效沙箱、只读拒绝和输出；未验收前不要输入真实比赛材料或敏感数据。它不依赖也不证明同一会话内的原生子 Agent 调度。

## 验收与原版资料

- 已在云端执行离线自检，涵盖含中文及空格的路径、全部合成案例和摘要校验。Windows 真机上的 Python、PowerShell 和 Codex 实际沙箱仍待确认。
- [基线 README](BASELINE_README.md) 保留 Mac 版的背景；[Windows 状态](STATUS.md) 记录本版边界；`docs/` 保存原方案与治理文件。

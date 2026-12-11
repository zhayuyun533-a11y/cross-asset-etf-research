# 安装与使用

## 直接运行源码

下载或克隆仓库，使用 Python 3.11 或更新版本。在仓库根目录执行：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[test]"
python -m etf_backtest.demo runs/demo
```

Windows 使用 `.venv\Scripts\Activate.ps1`。安装依赖需要网络或准备好的本地安装包；合成示例运行时无需下载行情。输出目录必须是新目录。示例价格为虚构数据，不能作为市场结论。

## 安装 Codex Skill

1. 下载首页的 [Skill ZIP](../cross-asset-etf-research.zip)，完整解压。
2. 将其中的 `cross-asset-etf-research` 文件夹放到目标项目的 `.agents/skills/` 下。
3. 在 Codex 中使用 `$cross-asset-etf-research` 发出请求，先跑合成示例检查环境。

独立安装包带有本地引擎源码。需要新建 Python 环境时执行：

```bash
python3 "<skill-directory>/scripts/setup_runtime.py" "<new-environment-directory>"
```

随后使用脚本打印的解释器路径运行 `-m etf_backtest.demo` 或 `-m etf_backtest compare`。源码入口在 `src/etf_backtest/`；安装包的源码在 `assets/engine/`。详细说明见[环境参考](../.agents/skills/cross-asset-etf-research/references/runtime.md)。

## 自行打包

```bash
python tools/build_skill_bundle.py dist/skill-bundle
```

这会创建完整 Skill 文件夹和 ZIP。目录必须尚不存在；包内不包含历史行情、私人日志、Stata 软件或许可。可选 Stata 代码在源码的 `stata/` 或安装包的 `assets/stata/`，输入要求见 [Stata 指南](stata-guide.md)。

[返回首页](../README.md)

import argparse
from pathlib import Path
import subprocess
import sys
import shutil

from experiments import figures, study
from sim import run


def main():
    parser = argparse.ArgumentParser(description="重算街区实验和图表，按需运行专送与历史实验")
    parser.add_argument("--full", action="store_true", help="同时复盘 R34 四种制度和 R39 专送")
    parser.add_argument("--dedicated", action="store_true", help="同时计算 R39 专送，不重算历史部分")
    parser.add_argument("--jobs", type=int, default=4, help="完整复盘的并行进程数")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs 必须是正整数")
    if not shutil.which("node") or int(subprocess.check_output(["node", "-p",
            "process.versions.node.split('.')[0]"])) < 20:
        parser.error("命令行复算需要 Node.js 20 或更新版本。直接打开 website/index.html 无需安装。")
    root = Path(__file__).resolve().parent
    if args.full:
        subprocess.run([sys.executable, "-B", "experiments/audit.py", "--jobs", str(args.jobs)],
                       cwd=root, check=True)
    if args.full or args.dedicated:
        run.main(args.jobs)
    study.main()
    figures.main()
    print("已更新 results/ 与 figures/。交互网页可直接打开 website/index.html。")


if __name__ == "__main__":
    main()

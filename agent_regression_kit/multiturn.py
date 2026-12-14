import argparse
import getpass
import time
from datetime import datetime, timezone
from uuid import uuid4

from .live import load_live_config, run_case, save_report


def main():
    parser = argparse.ArgumentParser(description="执行三轮对话评测")
    parser.add_argument("--turns", nargs=3, required=True, metavar="CONFIG")
    parser.add_argument("--interval-seconds", type=int, default=30)
    args = parser.parse_args()

    if args.interval_seconds < 0:
        parser.error("--interval-seconds 必须大于等于 0")

    try:
        configs = [load_live_config(path) for path in args.turns]
    except (OSError, ValueError) as error:
        print("读取场景配置失败：", error)
        return 2

    if any(config.get("adapter", "spring_sse") != "spring_sse" for config in configs):
        parser.error("本轮用例要求三轮都使用 spring_sse")

    if len({config["endpoint"] for config in configs}) != 1:
        parser.error("三轮必须使用同一个 Agent 接口")

    token = getpass.getpass("请输入业务系统登录Token：").strip()
    if not token:
        parser.error("登录Token不能为空")

    conversation_id = str(uuid4())
    report = {
        "schema_version": 1,
        "mode": "live_multiturn",
        "run_id": str(uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "conversation_id": conversation_id,
        "planned_turns": len(args.turns),
        "completed": False,
        "status": "RUNNING",
        "turns": [],
    }

    for number, path in enumerate(args.turns, start=1):
        print(f"正在执行第 {number} 轮：{path}")
        result = run_case(path, token=token, conversation_id=conversation_id)
        status = result["status"]
        report["turns"].append({"turn": number, **result})

        last_turn = number == len(args.turns)
        report["completed"] = last_turn
        if status != "PASS" or last_turn:
            report["status"] = status

        try:
            output = save_report(report)
        except OSError as error:
            print("报告保存失败：", error)
            return 2

        print(f"第 {number} 轮：{status}，报告：{output}")

        if status != "PASS":
            return 1 if status == "FAIL" else 2
        if not last_turn:
            time.sleep(args.interval_seconds)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
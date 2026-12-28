import argparse
import csv
import json
from pathlib import Path
from analysis_engine import analyze


def main():
    parser = argparse.ArgumentParser(description="LoginWatch 离线登录分析")
    parser.add_argument('file', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.file.resolve() == args.out.resolve():
        parser.error('报告路径不能与输入相同')
    try:
        report = analyze(args.file.read_text(encoding='utf-8-sig'))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    print('有效 {valid} / 无效 {invalid} / 成功 {success} / 失败 {failure} / 告警 {alerts}'.format(**report['summary']))


if __name__ == '__main__':
    main()

r"""
一键导出脱敏公开静态快照脚本（供形态 4 静态只读站使用）。
默认输出到：E:\三角洲行动预测开发\src\frontend\public\data\public_snapshot.json
"""

import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "src" / "backend"
DEFAULT_OUTPUT = ROOT_DIR / "src" / "frontend" / "public" / "data" / "public_snapshot.json"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import SessionLocal, init_db  # noqa: E402
from app.services.exporter import export_public_snapshot  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="导出 DeltaBrief 脱敏公开静态快照 JSON")
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUTPUT, help="输出 JSON 文件路径")
    args = parser.parse_args()

    init_db()
    with SessionLocal() as db:
        stats = export_public_snapshot(db, args.output)

    print(f"导出成功：{args.output}")
    print(
        f"  已发布公告：{stats.exported_patches} 篇（跳过草稿/归档 {stats.skipped_patches} 篇）\n"
        f"  公开改动条目：{stats.exported_changes} 条（跳过隐藏噪音 {stats.skipped_hidden_changes} 条）\n"
        f"  研究批注：保留公开 {stats.public_notes} 条，已脱敏移除私密 {stats.masked_private_notes} 条"
    )


if __name__ == "__main__":
    main()

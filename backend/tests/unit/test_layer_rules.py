import subprocess
from pathlib import Path


def test_레이어_의존_규칙을_지킨다(backend_root: Path) -> None:
    result = subprocess.run(
        ["lint-imports", "--no-cache"], cwd=backend_root, capture_output=True, text=True
    )

    assert result.returncode == 0, result.stdout + result.stderr

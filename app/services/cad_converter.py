"""Cross-platform DWG <-> DXF conversion bridge (ODA File Converter / LibreDWG)."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from app.config import BASE_DIR, load_settings


def _find_oda_executable() -> Optional[str]:
    settings = load_settings()
    custom = settings.get("oda_converter_path", "").strip()
    if custom and Path(custom).exists():
        return custom

    env_path = os.environ.get("ODA_CONVERTER_PATH", "").strip()
    if env_path and Path(env_path).exists():
        return env_path

    in_path = shutil.which("ODAFileConverter") or shutil.which("ODAFileConverter.exe")
    if in_path:
        return in_path

    system = platform.system()
    candidates: list[Path] = []
    if system == "Windows":
        for prog in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
            oda_root = Path(prog) / "ODA"
            if oda_root.exists():
                for exe in oda_root.rglob("ODAFileConverter.exe"):
                    candidates.append(exe)
    elif system == "Darwin":
        candidates.extend([
            Path("/Applications/ODAFileConverter.app/Contents/MacOS/ODAFileConverter"),
            Path.home() / "Applications/ODAFileConverter.app/Contents/MacOS/ODAFileConverter",
        ])
    else:
        candidates.extend([
            Path("/usr/bin/ODAFileConverter"),
            Path("/usr/local/bin/ODAFileConverter"),
            Path("/opt/ODAFileConverter/ODAFileConverter"),
        ])

    for cand in candidates:
        if cand.exists():
            return str(cand)
    return None


def _resolve_libredwg_tool(name: str) -> Optional[str]:
    """Locate a LibreDWG CLI binary across env var, bundled tools, PATH, and standard Unix bins."""
    exe_names = (f"{name}.exe", name) if platform.system() == "Windows" else (name, f"{name}.exe")

    search_dirs: list[Path] = []
    env_dir = os.environ.get("LIBREDWG_DIR", "").strip()
    if env_dir:
        search_dirs.append(Path(env_dir))
    search_dirs.append(BASE_DIR / "tools" / "libredwg")

    for directory in search_dirs:
        for exe_name in exe_names:
            candidate = directory / exe_name
            if candidate.is_file():
                return str(candidate)

    in_path = shutil.which(name)
    if in_path:
        return in_path

    for sys_candidate in (Path(f"/usr/local/bin/{name}"), Path(f"/usr/bin/{name}")):
        if sys_candidate.is_file():
            return str(sys_candidate)

    return None


def _find_libredwg() -> tuple[Optional[str], Optional[str]]:
    return _resolve_libredwg_tool("dwg2dxf"), _resolve_libredwg_tool("dxf2dwg")


def _run_libredwg(
    tool: str,
    src_path: Path,
    dst_path: Path,
    in_suffix: str,
    out_suffix: str,
) -> tuple[bool, subprocess.CompletedProcess[str]]:
    """Invoke a LibreDWG binary with ASCII-only staged paths so non-ASCII filenames/warnings succeed."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_dir_path = Path(tmp_dir)
        staged_in = tmp_dir_path / f"input{in_suffix}"
        staged_out = tmp_dir_path / f"output{out_suffix}"
        shutil.copy2(src_path, staged_in)
        cmd = [tool, "-y", "-o", str(staged_out), str(staged_in)]
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
        if staged_out.exists() and staged_out.stat().st_size > 0:
            shutil.copy2(staged_out, dst_path)
            return True, res
        return False, res


def get_converter_status() -> dict:
    """Return available CAD conversion capabilities on this OS."""
    oda = _find_oda_executable()
    dwg2dxf, dxf2dwg = _find_libredwg()
    backend = "none"
    if oda:
        backend = "oda"
    elif dwg2dxf:
        backend = "libredwg"

    return {
        "dxf_supported": True,
        "dwg_read_supported": bool(oda or dwg2dxf),
        "dwg_write_supported": bool(oda or dxf2dwg),
        "backend": backend,
        "oda_path": oda or "",
        "dwg2dxf_path": dwg2dxf or "",
        "dxf2dwg_path": dxf2dwg or "",
        "os": platform.system(),
    }


def convert_dwg_to_dxf(dwg_path: Path, out_dir: Path) -> Path:
    """Convert a .dwg file into .dxf in out_dir using ODA, LibreDWG, or sibling .dxf fallback."""
    out_dir.mkdir(parents=True, exist_ok=True)
    target_dxf = out_dir / f"{dwg_path.stem}.dxf"

    # Sibling DXF fallback (useful if user saved a DXF copy next to DWG)
    sibling_dxf = dwg_path.with_suffix(".dxf")
    oda = _find_oda_executable()
    if oda:
        with tempfile.TemporaryDirectory() as tmp_in:
            tmp_in_path = Path(tmp_in)
            staged = tmp_in_path / dwg_path.name
            shutil.copy2(dwg_path, staged)
            cmd = [
                oda,
                str(tmp_in_path),
                str(out_dir),
                "ACAD2018",
                "DXF",
                "0",
                "1",
                dwg_path.name,
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
            if target_dxf.exists():
                return target_dxf
            raise RuntimeError(f"ODA File Converter завершился с ошибкой: {res.stderr or res.stdout}")

    dwg2dxf, _ = _find_libredwg()
    if dwg2dxf:
        ok, res = _run_libredwg(dwg2dxf, dwg_path, target_dxf, dwg_path.suffix.lower() or ".dwg", ".dxf")
        if ok:
            return target_dxf
        raise RuntimeError(f"LibreDWG dwg2dxf ошибка: {res.stderr or res.stdout}")

    if sibling_dxf.exists():
        shutil.copy2(sibling_dxf, target_dxf)
        return target_dxf

    raise RuntimeError(
        "Для прямого чтения .dwg установите бесплатный ODA File Converter "
        "(https://www.opendesign.com/guestfiles/oda_file_converter) или запустите TZ Studio в Docker с LibreDWG, "
        "либо сохраните чертёж в формате .dxf."
    )


def convert_dxf_to_dwg(dxf_path: Path, out_dir: Path) -> Optional[Path]:
    """Convert a .dxf file back to .dwg if ODA or LibreDWG dxf2dwg is available."""
    out_dir.mkdir(parents=True, exist_ok=True)
    target_dwg = out_dir / f"{dxf_path.stem}.dwg"

    oda = _find_oda_executable()
    if oda:
        with tempfile.TemporaryDirectory() as tmp_in:
            tmp_in_path = Path(tmp_in)
            staged = tmp_in_path / dxf_path.name
            shutil.copy2(dxf_path, staged)
            cmd = [
                oda,
                str(tmp_in_path),
                str(out_dir),
                "ACAD2018",
                "DWG",
                "0",
                "1",
                dxf_path.name,
            ]
            subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
            if target_dwg.exists():
                return target_dwg

    _, dxf2dwg = _find_libredwg()
    if dxf2dwg:
        ok, _ = _run_libredwg(dxf2dwg, dxf_path, target_dwg, dxf_path.suffix.lower() or ".dxf", ".dwg")
        if ok:
            return target_dwg

    return None

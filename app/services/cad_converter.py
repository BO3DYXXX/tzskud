"""Cross-platform DWG <-> DXF conversion bridge (ODA File Converter / LibreDWG)."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from app.config import load_settings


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


def _find_libredwg() -> tuple[Optional[str], Optional[str]]:
    return shutil.which("dwg2dxf"), shutil.which("dxf2dwg")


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
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            if target_dxf.exists():
                return target_dxf
            raise RuntimeError(f"ODA File Converter завершился с ошибкой: {res.stderr or res.stdout}")

    dwg2dxf, _ = _find_libredwg()
    if dwg2dxf:
        cmd = [dwg2dxf, "-o", str(target_dxf), str(dwg_path)]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if target_dxf.exists():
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
            subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            if target_dwg.exists():
                return target_dwg

    _, dxf2dwg = _find_libredwg()
    if dxf2dwg:
        cmd = [dxf2dwg, "-o", str(target_dwg), str(dxf_path)]
        subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if target_dwg.exists():
            return target_dwg

    return None

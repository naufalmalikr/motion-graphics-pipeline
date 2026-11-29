#!/usr/bin/env python3
"""model_kit.py — ambil, validasi, dan kreditkan model 3D open source.

Satu sumber metadata per produksi: `01-research/models.json`. File model
diunduh ke `02-blender/assets/models/<id>/` (tidak di-commit; regenerable).
`scene_kit.Kit.model()` mengimpor model dari cache itu, lalu finalisasi
menambahkan blok kredit ke `06-output/caption.txt`.

Lisensi yang diterima:
- CC0 1.0 (Poly Haven, ambientCG, Kenney, Quaternius, Smithsonian, ...)
- CC BY 4.0 / 3.0 / 2.5 (wajib atribusi + perubahan)
- Public Domain (NASA, dsb.)

Lisensi NC/ND/SA sengaja ditolak: kanal bisa dimonetisasi dan model diubah
(skala, material, potongan). Jangan memakai aset dengan lisensi yang tidak
jelas.

Contoh manifest:

    {
      "schema": 1,
      "models": [
        {
          "id": "kettle",
          "title": "Vintage Electric Kettle",
          "author": "SV Garip",
          "license": "CC0-1.0",
          "source": "https://polyhaven.com/a/vintage_electric_kettle",
          "url": "https://dl.polyhaven.org/.../vintage_electric_kettle_1k.gltf",
          "file": "vintage_electric_kettle_1k.gltf",
          "includes": {
            "vintage_electric_kettle.bin": "https://dl.polyhaven.org/.../vintage_electric_kettle.bin",
            "textures/vintage_electric_kettle_diff_1k.jpg": "https://.../diff.jpg"
          },
          "changes": "Diskalakan dan ditempatkan untuk komposisi film.",
          "usage": "Badan ketel di shot 1-3."
        }
      ]
    }

Perintah:

    python scripts/model_kit.py -p production/<slug> tambah-polyhaven \
        vintage_electric_kettle --id kettle
    python scripts/model_kit.py -p production/<slug> validasi
    python scripts/model_kit.py -p production/<slug> siapkan
    python scripts/model_kit.py -p production/<slug> kredit --caption \
        06-output/caption.txt
    python scripts/model_kit.py -p production/<slug> daftar

`includes` menerima `{path: url}`. Untuk glTF Poly Haven, include wajib
(bin + tekstur); untuk GLB biasanya cukup satu file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prodpaths import production_root  # noqa: E402

MANIFEST_REL = Path("01-research") / "models.json"
CACHE_REL = Path("02-blender") / "assets" / "models"
SCHEMA = 1
USER_AGENT = "motion-graphics-pipeline/1.0 (local render; model attribution)"
TIMEOUT = 120
EXT_DIIZINKAN = {".glb", ".gltf", ".obj", ".fbx", ".stl", ".usd", ".usdz"}

# Lisensi yang boleh dipakai. `atribusi` = wajib tampil di caption.
LISENSI: dict[str, dict[str, Any]] = {
    "CC0-1.0": {
        "nama": "CC0 1.0",
        "url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "atribusi": False,
    },
    "CC-BY-4.0": {
        "nama": "CC BY 4.0",
        "url": "https://creativecommons.org/licenses/by/4.0/",
        "atribusi": True,
    },
    "CC-BY-3.0": {
        "nama": "CC BY 3.0",
        "url": "https://creativecommons.org/licenses/by/3.0/",
        "atribusi": True,
    },
    "CC-BY-2.5": {
        "nama": "CC BY 2.5",
        "url": "https://creativecommons.org/licenses/by/2.5/",
        "atribusi": True,
    },
    "PUBLIC-DOMAIN": {
        "nama": "Public Domain",
        "url": "https://creativecommons.org/publicdomain/mark/1.0/",
        "atribusi": False,
    },
}

ALIAS_LISENSI = {
    "CC0": "CC0-1.0",
    "CC0-1": "CC0-1.0",
    "CC0 1.0": "CC0-1.0",
    "CC-ZERO": "CC0-1.0",
    "CC BY 4.0": "CC-BY-4.0",
    "CC-BY-4": "CC-BY-4.0",
    "CC BY 3.0": "CC-BY-3.0",
    "CC-BY-3": "CC-BY-3.0",
    "CC BY 2.5": "CC-BY-2.5",
    "CC-BY-2.5": "CC-BY-2.5",
    "PUBLIC DOMAIN": "PUBLIC-DOMAIN",
    "PD": "PUBLIC-DOMAIN",
    "PUBLIC-DOMAIN-1.0": "PUBLIC-DOMAIN",
}


class ModelError(Exception):
    """Manifest tidak valid, unduhan gagal, atau cache tidak siap."""


@dataclass(frozen=True)
class Model:
    """Satu model 3D yang dipakai produksi."""

    id: str
    title: str
    author: str
    license: str
    license_name: str
    license_url: str
    source: str
    url: str
    file: str
    sha256: str | None
    md5: str | None
    includes: dict[str, str]
    credit: bool
    changes: str
    usage: str
    index: int

    def cache_dir(self, production: Path) -> Path:
        return Path(production).resolve() / CACHE_REL / self.id

    def path(self, production: Path) -> Path:
        return self.cache_dir(production) / self.file

    def meta(self) -> dict[str, Any]:
        """Metadata untuk scene/dump/laporan (tanpa URL file internal)."""
        return {
            "id": self.id,
            "title": self.title,
            "author": self.author,
            "license": self.license,
            "license_name": self.license_name,
            "license_url": self.license_url,
            "source": self.source,
            "changes": self.changes,
            "usage": self.usage,
        }


# ------------------------------------------------------------
# Util file / URL
# ------------------------------------------------------------
def _path_aman(rel: str, konteks: str = "path") -> str:
    """Tolak path absolut atau yang keluar dari folder cache."""
    teks = str(rel).replace("\\", "/").strip()
    if not teks:
        raise ModelError(f"{konteks} kosong.")
    p = Path(teks)
    if p.is_absolute() or any(part == ".." for part in p.parts):
        raise ModelError(f"{konteks} tidak aman: {rel!r}")
    return "/".join(part for part in p.parts if part not in ("", "."))


def _basename_url(url: str) -> str:
    path = urllib.parse.urlparse(url).path
    nama = Path(urllib.parse.unquote(path)).name
    if not nama:
        raise ModelError(f"Tidak bisa mengambil nama file dari URL: {url}")
    return _path_aman(nama, "nama file")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for blok in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(blok)
    return h.hexdigest()


def _md5_file(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as fh:
        for blok in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(blok)
    return h.hexdigest()


def _cek_checksum(path: Path, sha256: str | None, md5: str | None) -> bool:
    if sha256 and _sha256_file(path).lower() != sha256.lower():
        return False
    if md5 and _md5_file(path).lower() != md5.lower():
        return False
    return True


def _salin_url(url: str, tujuan: Path, production: Path) -> None:
    """Unduh `url` ke `tujuan`; dukung https, file://, dan local:."""
    tujuan.parent.mkdir(parents=True, exist_ok=True)
    tmp = tujuan.with_name(tujuan.name + ".part")
    try:
        if url.startswith("local:"):
            rel = _path_aman(url[len("local:"):], "path local:")
            sumber = (Path(production).resolve() / rel).resolve()
            if not str(sumber).startswith(str(Path(production).resolve())):
                raise ModelError(f"local: keluar dari folder produksi: {rel!r}")
            if not sumber.is_file():
                raise ModelError(f"File local: tidak ada: {sumber}")
            shutil.copyfile(sumber, tmp)
        else:
            parsed = urllib.parse.urlparse(url)
            if parsed.scheme not in ("https", "file"):
                raise ModelError(
                    f"URL harus https:// (atau file:///local: untuk uji): {url}"
                )
            req = urllib.request.Request(
                url, headers={"User-Agent": USER_AGENT}
            )
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                with tmp.open("wb") as out:
                    shutil.copyfileobj(resp, out)
        os.replace(tmp, tujuan)
    except ModelError:
        tmp.unlink(missing_ok=True)
        raise
    except Exception as err:  # noqa: BLE001 - pesan harus jelas untuk operator
        tmp.unlink(missing_ok=True)
        raise ModelError(f"Gagal mengunduh {url}: {err}") from err


def _baca_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as err:
        raise ModelError(f"Tidak bisa membaca {path}: {err}") from err
    except ValueError as err:
        raise ModelError(f"JSON tidak valid di {path}: {err}") from err


def _tulis_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    teks = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(teks, encoding="utf-8")
    os.replace(tmp, path)


def manifest_path(production: Path) -> Path:
    return Path(production).resolve() / MANIFEST_REL


# ------------------------------------------------------------
# Manifest
# ------------------------------------------------------------
def _normalisasi_lisensi(mentah: str) -> str:
    teks = str(mentah).strip()
    if not teks:
        raise ModelError("license wajib diisi (mis. CC0-1.0, CC-BY-4.0).")
    kunci = ALIAS_LISENSI.get(teks.upper(), teks.upper())
    if kunci not in LISENSI:
        raise ModelError(
            f"Lisensi {mentah!r} tidak diizinkan. Pakai: "
            + ", ".join(sorted(LISENSI))
            + ". NC/ND/SA tidak dipakai karena kanal bisa dimonetisasi dan "
            "model diubah."
        )
    return kunci


def _normalisasi_url(mentah: str, konteks: str,
                     izinkan_local: bool = False,
                     https_saja: bool = False) -> str:
    url = str(mentah).strip()
    if not url:
        raise ModelError(f"{konteks} wajib diisi.")
    if url.startswith("local:"):
        if not izinkan_local:
            raise ModelError(f"{konteks} tidak boleh local: {url}")
        _path_aman(url[len("local:"):], konteks)
        return url
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("https", "file"):
        raise ModelError(f"{konteks} harus https://: {url}")
    if https_saja and parsed.scheme != "https":
        raise ModelError(f"{konteks} harus URL halaman https://: {url}")
    if parsed.scheme == "https" and not parsed.netloc:
        raise ModelError(f"{konteks} tidak lengkap: {url}")
    return url


def _normalisasi_includes(mentah: Any) -> dict[str, str]:
    if mentah in (None, ""):
        return {}
    if not isinstance(mentah, dict):
        raise ModelError("includes harus objek {path: url}.")
    hasil: dict[str, str] = {}
    for rel, nilai in mentah.items():
        rel_aman = _path_aman(str(rel), "includes")
        if isinstance(nilai, dict):
            url = nilai.get("url")
            if not url:
                raise ModelError(f"includes[{rel!r}] tidak punya url.")
        else:
            url = nilai
        hasil[rel_aman] = _normalisasi_url(
            str(url), f"includes[{rel!r}]", izinkan_local=True
        )
    return hasil


def _muat_satu(raw: Any, index: int) -> Model:
    if not isinstance(raw, dict):
        raise ModelError(f"models[{index}] harus objek.")
    model_id = str(raw.get("id", "")).strip()
    if not model_id or any(c not in "abcdefghijklmnopqrstuvwxyz"
                           "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-"
                           for c in model_id):
        raise ModelError(
            f"models[{index}].id harus unik dan hanya berisi huruf/angka/._-."
        )
    title = str(raw.get("title", "")).strip()
    author = str(raw.get("author", "")).strip()
    if not title:
        raise ModelError(f"models[{index}].title wajib diisi.")
    if not author:
        raise ModelError(f"models[{index}].author wajib diisi.")
    license_id = _normalisasi_lisensi(raw.get("license", ""))
    source = _normalisasi_url(
        raw.get("source", ""), f"models[{index}].source", https_saja=True
    )
    url = _normalisasi_url(raw.get("url", ""), f"models[{index}].url",
                           izinkan_local=True)
    file = raw.get("file") or _basename_url(url)
    file = _path_aman(str(file), f"models[{index}].file")
    ext = Path(file).suffix.lower()
    if ext not in EXT_DIIZINKAN:
        raise ModelError(
            f"models[{index}].file ekstensinya {ext or '(kosong)'} tidak didukung. "
            f"Pakai: {', '.join(sorted(EXT_DIIZINKAN))}."
        )
    sha256 = raw.get("sha256")
    md5 = raw.get("md5")
    if sha256 is not None:
        sha256 = str(sha256).strip().lower()
        if len(sha256) != 64 or any(c not in "0123456789abcdef" for c in sha256):
            raise ModelError(f"models[{index}].sha256 bukan 64 hex.")
    if md5 is not None:
        md5 = str(md5).strip().lower()
        if len(md5) != 32 or any(c not in "0123456789abcdef" for c in md5):
            raise ModelError(f"models[{index}].md5 bukan 32 hex.")

    credit = raw.get("credit", True)
    if not isinstance(credit, bool):
        raise ModelError(f"models[{index}].credit harus true/false.")
    if LISENSI[license_id]["atribusi"] and not credit:
        raise ModelError(
            f"models[{index}] berlisensi {license_id}; credit tidak boleh false."
        )
    return Model(
        id=model_id,
        title=title,
        author=author,
        license=license_id,
        license_name=LISENSI[license_id]["nama"],
        license_url=LISENSI[license_id]["url"],
        source=source,
        url=url,
        file=file,
        sha256=sha256,
        md5=md5,
        includes=_normalisasi_includes(raw.get("includes")),
        credit=credit,
        changes=str(raw.get("changes", "")).strip(),
        usage=str(raw.get("usage", "")).strip(),
        index=index,
    )


def muat(production: Path) -> list[Model]:
    """Baca dan validasi manifest; file tidak harus sudah diunduh."""
    path = manifest_path(production)
    if not path.is_file():
        return []
    data = _baca_json(path)
    if not isinstance(data, dict):
        raise ModelError(f"{path} harus objek JSON.")
    schema = data.get("schema", SCHEMA)
    if schema != SCHEMA:
        raise ModelError(f"schema {schema!r} tidak didukung (pakai {SCHEMA}).")
    raw_models = data.get("models", [])
    if not isinstance(raw_models, list):
        raise ModelError(f"{path}: 'models' harus array.")
    models = [_muat_satu(raw, i) for i, raw in enumerate(raw_models)]
    ids = [m.id for m in models]
    if len(ids) != len(set(ids)):
        raise ModelError(f"{path}: id model duplikat.")
    return models


def cari(production: Path, model_id: str) -> Model:
    for model in muat(production):
        if model.id == model_id:
            return model
    tersedia = ", ".join(m.id for m in muat(production)) or "(kosong)"
    raise ModelError(
        f"Model {model_id!r} tidak ada di {manifest_path(production)}. "
        f"Tersedia: {tersedia}."
    )


# ------------------------------------------------------------
# Unduh / siapkan
# ------------------------------------------------------------
def siapkan(production: Path, *, offline: bool = False,
            paksa: bool = False) -> list[Model]:
    """Unduh semua model ke cache produksi; verifikasi checksum kalau ada."""
    production = Path(production).resolve()
    if not manifest_path(production).is_file():
        return []
    models = muat(production)
    if not models:
        print(f"→ Model 3D: tidak ada entri di {manifest_path(production)}")
        return []

    cache_root = production / CACHE_REL
    cache_root.mkdir(parents=True, exist_ok=True)
    lock_models: list[dict[str, Any]] = []

    for model in models:
        folder = model.cache_dir(production)
        folder.mkdir(parents=True, exist_ok=True)
        berkas = [(model.file, model.url, model.sha256, model.md5)]
        berkas += [(rel, url, None, None)
                   for rel, url in model.includes.items()]

        for rel, url, sha256, md5 in berkas:
            tujuan = folder / rel
            cocok = tujuan.is_file() and _cek_checksum(tujuan, sha256, md5)
            if paksa or not cocok:
                if offline:
                    raise ModelError(
                        f"Model {model.id!r}: {rel} belum ada/checksum beda, "
                        "dan mode --offline aktif. Jalankan siapkan tanpa "
                        "--offline."
                    )
                print(f"→ Model 3D: unduh {model.id}/{rel}")
                _salin_url(url, tujuan, production)
                if not _cek_checksum(tujuan, sha256, md5):
                    tujuan.unlink(missing_ok=True)
                    raise ModelError(
                        f"Checksum tidak cocok untuk {model.id}/{rel}. "
                        "Periksa url/sha256 di models.json."
                    )
            else:
                print(f"  ✓ {model.id}/{rel}")

        lock_models.append({
            **model.meta(),
            "file": model.file,
            "files": {
                rel: {
                    "path": str(folder / rel),
                    "bytes": (folder / rel).stat().st_size,
                    "sha256": _sha256_file(folder / rel),
                }
                for rel, _url, _sha, _md5 in berkas
            },
        })

    lock = {
        "schema": SCHEMA,
        "prepared_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "manifest": str(manifest_path(production)),
        "manifest_sha256": _sha256_file(manifest_path(production)),
        "models": lock_models,
    }
    _tulis_json(cache_root / "manifest.lock.json", lock)
    print(f"✅ Model 3D siap: {len(models)} model → {cache_root}")
    return models


# ------------------------------------------------------------
# Kredit caption
# ------------------------------------------------------------
def kredit_teks(production: Path, models: list[Model] | None = None) -> str:
    """Blok kredit siap tempel, atau string kosong kalau tidak ada model."""
    models = muat(production) if models is None else models
    baris: list[str] = []
    for model in models:
        if not model.credit:
            continue
        perubahan = model.changes or "Diskalakan dan ditempatkan untuk komposisi film."
        baris.append(
            f'- "{model.title}" oleh {model.author}. '
            f"Lisensi: {model.license_name} ({model.license_url}). "
            f"Sumber: {model.source}. Diubah: {perubahan}"
        )
    if not baris:
        return ""
    return "Kredit model 3D:\n" + "\n".join(baris)


def _sisip_sebelum_hashtag(teks: str, blok: str) -> str:
    lines = teks.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    idx = None
    for i in range(len(lines) - 1, -1, -1):
        if lines[i].lstrip().startswith("#"):
            j = i
            while j > 0 and (lines[j - 1].lstrip().startswith("#")
                             or not lines[j - 1].strip()):
                j -= 1
            idx = j
            break

    blok_lines = blok.strip().splitlines()
    if idx is None:
        hasil = lines + ["", ""] + blok_lines
    else:
        hasil = lines[:idx] + [""] + blok_lines + [""] + lines[idx:]

    # Rapatkan baris kosong berlebih, pertahankan satu baris kosong.
    rapi: list[str] = []
    for line in hasil:
        if not line.strip() and rapi and not rapi[-1].strip():
            continue
        rapi.append(line.rstrip())
    while rapi and not rapi[-1].strip():
        rapi.pop()
    return "\n".join(rapi) + "\n"


def sisipkan_kredit(production: Path, caption_path: Path) -> bool:
    """Tambahkan blok kredit ke caption (sekali saja); True kalau berubah."""
    if not manifest_path(production).is_file():
        return False
    caption_path = Path(caption_path)
    if not caption_path.is_file():
        raise ModelError(f"Caption tidak ditemukan: {caption_path}")
    teks = caption_path.read_text(encoding="utf-8-sig")
    blok = kredit_teks(production)
    if not blok:
        print("→ Kredit model 3D: tidak ada model; caption tidak diubah.")
        return False
    if "Kredit model 3D:" in teks:
        print("→ Kredit model 3D: sudah ada di caption; tidak diduplikasi.")
        return False

    caption_path.write_text(_sisip_sebelum_hashtag(teks, blok),
                            encoding="utf-8")
    audit = caption_path.parent / "model-credits.txt"
    audit.write_text(blok + "\n", encoding="utf-8")
    print(f"→ Kredit model 3D ditambahkan ke {caption_path}")
    return True


# ------------------------------------------------------------
# Poly Haven helper
# ------------------------------------------------------------
def _get_json(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return json.load(resp)
    except Exception as err:  # noqa: BLE001
        raise ModelError(f"Gagal membaca API {url}: {err}") from err


def tambah_polyhaven(production: Path, slug: str, *,
                     model_id: str | None = None,
                     resolution: str = "1k",
                     changes: str = "",
                     usage: str = "") -> Model:
    """Tambah entri manifest dari aset Poly Haven (CC0)."""
    slug = str(slug).strip()
    if not slug or "/" in slug:
        raise ModelError("slug Poly Haven tidak valid.")
    if resolution not in ("1k", "2k", "4k"):
        raise ModelError("resolution harus 1k, 2k, atau 4k.")

    info = _get_json(f"https://api.polyhaven.com/info/{slug}")
    files = _get_json(f"https://api.polyhaven.com/files/{slug}")
    gltf_res = files.get("gltf", {}).get(resolution, {})
    if "gltf" not in gltf_res:
        tersedia = ", ".join(sorted(files.get("gltf", {}))) or "(tidak ada)"
        raise ModelError(
            f"Poly Haven {slug!r} tidak punya glTF {resolution}. "
            f"Resolusi tersedia: {tersedia}."
        )
    data = gltf_res["gltf"]
    url = data["url"]
    title = str(info.get("name") or slug)
    author = ", ".join((info.get("authors") or {}).keys()) or "Poly Haven"
    entry = {
        "id": model_id or slug,
        "title": title,
        "author": author,
        "license": "CC0-1.0",
        "source": f"https://polyhaven.com/a/{slug}",
        "url": url,
        "file": _basename_url(url),
        "md5": data.get("md5") or None,
        "includes": {
            _path_aman(rel, "includes Poly Haven"): item["url"]
            for rel, item in (data.get("include") or {}).items()
        },
        "changes": changes or "Diskalakan dan ditempatkan untuk komposisi film.",
        "usage": usage,
        "credit": True,
    }

    path = manifest_path(production)
    data_lama = _baca_json(path) if path.is_file() else {}
    if not isinstance(data_lama, dict):
        raise ModelError(f"{path} harus objek JSON.")
    models = data_lama.setdefault("models", [])
    if not isinstance(models, list):
        raise ModelError(f"{path}: 'models' harus array.")
    if any(isinstance(m, dict) and m.get("id") == entry["id"] for m in models):
        raise ModelError(f"id model {entry['id']!r} sudah ada di {path}.")
    # Validasi sebelum menyentuh file supaya manifest tidak setengah rusak.
    _muat_satu(entry, len(models))
    models.append(entry)
    data_lama["schema"] = SCHEMA
    _tulis_json(path, data_lama)
    print(f"→ Model 3D ditambahkan: {entry['id']} ({title}, CC0 1.0)")
    print("  Jalankan: python scripts/model_kit.py "
          f"-p {Path(production).resolve()} siapkan")
    return cari(Path(production), entry["id"])


# ------------------------------------------------------------
# CLI
# ------------------------------------------------------------
def _daftar(models: list[Model]) -> None:
    if not models:
        print("Belum ada model. Tambah entri ke 01-research/models.json.")
        return
    for m in models:
        print(f"  {m.id:<18} {m.title} — {m.author} ({m.license_name})")
        if m.source:
            print(f"  {'':<18} {m.source}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Kelola model 3D open source untuk satu produksi."
    )
    parser.add_argument(
        "-p", "--production", metavar="DIR",
        help="Folder produksi (default: MGP_PRODUCTION / folder aktif)",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validasi", help="Validasi 01-research/models.json")
    sub.add_parser("daftar", help="Tampilkan model yang terdaftar")

    p_siap = sub.add_parser("siapkan", help="Unduh model ke cache produksi")
    p_siap.add_argument("--offline", action="store_true",
                        help="Hanya pakai cache; gagal kalau ada yang belum ada")
    p_siap.add_argument("--ulang", action="store_true",
                        help="Unduh ulang semua file")

    p_kredit = sub.add_parser("kredit", help="Tulis blok kredit ke caption")
    p_kredit.add_argument("--caption", metavar="PATH",
                          help="Caption tujuan (mis. 06-output/caption.txt)")
    p_kredit.add_argument("--print", dest="cetak", action="store_true",
                          help="Cetak blok kredit ke stdout")

    p_ph = sub.add_parser("tambah-polyhaven",
                          help="Tambah aset CC0 Poly Haven ke manifest")
    p_ph.add_argument("slug", help="Slug aset, mis. vintage_electric_kettle")
    p_ph.add_argument("--id", dest="model_id", help="id manifest (default: slug)")
    p_ph.add_argument("--resolution", default="1k", choices=("1k", "2k", "4k"))
    p_ph.add_argument("--changes", default="",
                      help="Deskripsi perubahan untuk atribusi")
    p_ph.add_argument("--usage", default="", help="Catatan pemakaian di scene")

    args = parser.parse_args(argv)
    try:
        production = (Path(args.production).expanduser().resolve()
                      if args.production else production_root())
        if not (production / "01-research").is_dir():
            raise ModelError(
                f"{production} bukan folder produksi (01-research/ tidak ada)."
            )
        if args.command == "validasi":
            models = muat(production)
            print(f"✅ {len(models)} model valid di {manifest_path(production)}")
            _daftar(models)
        elif args.command == "daftar":
            _daftar(muat(production))
        elif args.command == "siapkan":
            siapkan(production, offline=args.offline, paksa=args.ulang)
        elif args.command == "kredit":
            blok = kredit_teks(production)
            if args.caption:
                sisipkan_kredit(production, Path(args.caption))
            if args.cetak or not args.caption:
                if blok:
                    print(blok)
                else:
                    print("Tidak ada model 3D dengan kredit.")
        elif args.command == "tambah-polyhaven":
            tambah_polyhaven(
                production, args.slug, model_id=args.model_id,
                resolution=args.resolution, changes=args.changes,
                usage=args.usage,
            )
        else:
            parser.error(f"perintah tidak dikenal: {args.command}")
    except ModelError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

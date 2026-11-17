#!/usr/bin/env python3
"""
run.py — orkestrator pipeline bedah produk (multi-produksi).

Satu video = satu folder di production/<judul>/. Script pipeline bersama
ada di scripts/, kerangka video baru ada di template/.

Pakai:
    python run.py --new "judul video baru"   # buat production/<slug> dari template
    python run.py --list                     # lihat daftar produksi
    python run.py                            # jalankan produksi satu-satunya
    python run.py --production <slug>        # pilih produksi
    python run.py <slug> --from 3            # mulai dari model 3D
    python run.py <slug> --only 6            # cuma build overlay
    python run.py <slug> --skip-tts          # narasi sudah ada, cuma realign
    python run.py <slug> --tts-engine openrouter

Tahap:
    1  riset & naskah     (manual / LLM — tidak otomatis)
    2  suara + align      python 04_tts_align.py
    3  model 3D           blender 01_scene_template.py
    4  render plat        blender -a
    5  encode plat        ffmpeg
    6  build overlay      python 05_build_overlay.py
    7  render final       hyperframes render
    8  finalisasi         ffmpeg mux + cover + caption

Audio sengaja dijalankan SEBELUM render 3D. Dengan begitu panjang plat
otomatis mengikuti durasi narasi, jadi tidak ada video freeze di akhir.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT / "scripts"
TEMPLATE = ROOT / "template"
PRODUCTIONS = ROOT / "production"
VENV_DIR = ROOT / ".venv"
VENV_PY = VENV_DIR / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def pakai_venv() -> None:
    """Jalankan ulang dengan .venv kalau dependensi Python belum ada."""
    if not VENV_PY.exists():
        return
    if Path(sys.prefix).resolve() == VENV_DIR.resolve():
        return
    try:
        import edge_tts  # noqa: F401
        import faster_whisper  # noqa: F401
        return
    except ImportError:
        pass

    print(f"→ Beralih ke Python venv: {VENV_PY}", flush=True)
    os.execv(str(VENV_PY), [str(VENV_PY), str(ROOT / "run.py"), *sys.argv[1:]])


def slugify(nama: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", nama.casefold()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)[:80].strip("-")
    if not slug:
        sys.exit(f"ERROR: nama produksi tidak menghasilkan slug: {nama!r}")
    return slug


def daftar_produksi() -> list[Path]:
    if not PRODUCTIONS.is_dir():
        return []
    return sorted(
        p for p in PRODUCTIONS.iterdir()
        if p.is_dir() and not p.name.startswith(".")
    )


def buat_produksi(nama: str) -> Path:
    slug = slugify(nama)
    tujuan = PRODUCTIONS / slug

    if tujuan.exists():
        sys.exit(f"ERROR: {tujuan} sudah ada. Pilih nama lain.")
    if not TEMPLATE.is_dir():
        sys.exit(f"ERROR: template tidak ada di {TEMPLATE}")

    PRODUCTIONS.mkdir(exist_ok=True)
    # README template menjelaskan folder template, bukan produksi baru.
    shutil.copytree(
        TEMPLATE, tujuan,
        ignore=shutil.ignore_patterns("README.md"),
    )

    # naskah.txt.example → naskah.txt, fakta.md.example → fakta.md, dst.
    for file in sorted(tujuan.rglob("*.example")):
        file.rename(file.with_name(file.name[:-len(".example")]))

    print(f"✅ Produksi dibuat: {tujuan.relative_to(ROOT)}")
    print("")
    print("Isi dulu file sumbernya:")
    print(f"  {tujuan.relative_to(ROOT)}/01-riset/naskah.txt")
    print(f"  {tujuan.relative_to(ROOT)}/01-riset/fakta.md")
    print(f"  {tujuan.relative_to(ROOT)}/01-riset/caption.txt")
    print("")
    print("Lalu jalankan:")
    print(f"  python run.py --production {slug}")
    return tujuan


def resolve_produksi(target: str) -> Path:
    kandidat = [Path(target).expanduser(), PRODUCTIONS / target]

    for p in kandidat:
        if not p.is_dir():
            continue
        p = p.resolve()
        if not (p / "01-riset").is_dir() or not (p / "05-overlay").is_dir():
            sys.exit(
                f"ERROR: {p} bukan folder produksi "
                "(harus punya 01-riset/ dan 05-overlay/)."
            )
        return p

    ada = daftar_produksi()
    daftar = "\n".join(f"  - {p.name}" for p in ada) or "  (belum ada)"
    sys.exit(f"ERROR: produksi {target!r} tidak ditemukan.\n{daftar}")


def pilih_produksi(args: argparse.Namespace) -> Path:
    target = args.production or args.produksi
    if target:
        return resolve_produksi(target)

    # Kalau dijalankan dari dalam folder produksi, pakai itu.
    cwd = Path.cwd().resolve()
    for p in [cwd, *cwd.parents]:
        if p.parent == PRODUCTIONS.resolve() and (p / "01-riset").is_dir():
            return p

    ada = daftar_produksi()
    if len(ada) == 1:
        return ada[0]
    if not ada:
        sys.exit(
            "ERROR: belum ada produksi.\n"
            'Buat dulu: python run.py --new "judul video"'
        )

    daftar = "\n".join(f"  - {p.name}" for p in ada)
    sys.exit(
        "ERROR: ada lebih dari satu produksi. Pilih salah satu:\n"
        f"{daftar}\n\n"
        "Contoh: python run.py --production <slug>"
    )


def pastikan_aset_overlay(production: Path) -> None:
    """Salin aset overlay wajib dari template kalau belum ada."""
    overlay = production / "05-overlay"
    overlay.mkdir(parents=True, exist_ok=True)

    for rel in ("hyperframes.json", "assets/vendor/gsap.min.js"):
        sumber = TEMPLATE / "05-overlay" / rel
        tujuan = overlay / rel
        if not tujuan.exists() and sumber.exists():
            tujuan.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(sumber, tujuan)
            print(f"→ Aset overlay disalin dari template: {rel}")

    (overlay / "assets" / "sfx").mkdir(parents=True, exist_ok=True)


def jalankan(nama: str, cmd: list[str], cwd: Path,
             env: dict[str, str]) -> None:
    print("")
    print("=" * 64)
    print(f"  TAHAP: {nama}")
    print("=" * 64)

    mulai = time.time()
    hasil = subprocess.run(cmd, cwd=cwd, env=env)

    if hasil.returncode != 0:
        print("")
        print(f"❌ GAGAL di tahap: {nama}")
        print(f"   Command: {' '.join(cmd)}")
        sys.exit(hasil.returncode)

    durasi = time.time() - mulai
    print(f"✅ {nama} — {durasi:.1f} detik")


def cek_prasyarat(production: Path, urutan: list[int],
                  skip_tts: bool) -> None:
    """Pastikan file input & tool yang dibutuhkan tahap terpilih tersedia."""
    naskah = production / "01-riset" / "naskah.txt"
    narasi = production / "04-audio" / "narasi.wav"
    narasi_rapi = production / "04-audio" / "narasi-rapi.wav"
    words_json = production / "04-audio" / "words.json"
    scene_blend = production / "02-blender" / "scene.blend"
    plate_mp4 = production / "05-overlay" / "assets" / "plate.mp4"
    index_html = production / "05-overlay" / "index.html"
    film_silent = production / "06-output" / "film-silent.mp4"
    film_legacy = production / "06-output" / "film.mp4"
    film_final = production / "06-output" / "film-final.mp4"

    masalah = []
    peringatan = []

    def butuh(nomor: int) -> bool:
        return nomor in urutan

    if butuh(2):
        if skip_tts:
            if not narasi_rapi.exists() and not narasi.exists():
                masalah.append(
                    "  - --skip-tts butuh 04-audio/narasi-rapi.wav "
                    "(atau narasi.wav)"
                )
        elif not naskah.exists():
            masalah.append(f"  - {naskah} (naskah 95-130 kata)")

    if butuh(3):
        if not shutil.which("blender"):
            masalah.append("  - blender tidak ada di PATH")
        if not words_json.exists() and not narasi_rapi.exists():
            peringatan.append(
                "  - Narasi belum ada: durasi plat jatuh ke default 8 detik.\n"
                "    Jalankan tahap 2 dulu supaya durasi ikut narasi."
            )

    if butuh(4):
        if not shutil.which("blender"):
            masalah.append("  - blender tidak ada di PATH")
        if not scene_blend.exists() and not butuh(3):
            masalah.append(
                f"  - {scene_blend} (jalankan tahap 3 / "
                "blender -b --python ../../scripts/01_scene_template.py)"
            )

    if butuh(6):
        if not butuh(2) and not words_json.exists():
            masalah.append(f"  - {words_json} (jalankan tahap 2)")
        if not naskah.exists():
            masalah.append(f"  - {naskah}")

    if butuh(7):
        if not index_html.exists() and not butuh(6):
            masalah.append(f"  - {index_html} (jalankan tahap 6)")
        if not plate_mp4.exists() and not butuh(5):
            masalah.append(f"  - {plate_mp4} (jalankan tahap 4–5)")
        if not shutil.which("hyperframes") and not shutil.which("npx"):
            masalah.append("  - hyperframes / npx tidak ada di PATH")
        if not (production / "05-overlay" / "hyperframes.json").exists():
            masalah.append("  - 05-overlay/hyperframes.json tidak ada")

    if butuh(8) and not butuh(7) \
            and not film_silent.exists() and not film_legacy.exists() \
            and not film_final.exists():
        masalah.append(
            f"  - {film_silent} (jalankan tahap 7 / render HyperFrames)"
        )

    if shutil.which("ffmpeg") is None and any(butuh(n) for n in (2, 5, 7, 8)):
        masalah.append("  - ffmpeg tidak ada di PATH")

    for pesan in peringatan:
        print(f"⚠️  {pesan}")

    if masalah:
        print("❌ Prasyarat belum lengkap:")
        print("\n".join(masalah))
        print("")
        print("Lihat TUTORIAL.md bagian 3 (Instalasi).")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "produksi", nargs="?", metavar="SLUG",
        help="slug produksi (mis. kenapa-layar-rgb-printer-cmy)",
    )
    parser.add_argument(
        "-p", "--production", dest="production", metavar="SLUG",
        help="sama dengan argumen posisional SLUG",
    )
    parser.add_argument(
        "--new", metavar="JUDUL",
        help="buat production/<slug> baru dari template, lalu keluar",
    )
    parser.add_argument(
        "--list", action="store_true",
        help="tampilkan daftar produksi",
    )
    parser.add_argument("--from", dest="dari", type=int, default=2,
                        choices=range(1, 9), metavar="N",
                        help="mulai dari tahap N (default: 2)")
    parser.add_argument("--only", type=int, default=None,
                        choices=range(2, 9), metavar="N",
                        help="jalankan hanya tahap N")
    parser.add_argument("--skip-tts", action="store_true",
                        help="lewati TTS (narasi sudah ada), tetap realign")
    parser.add_argument("--tts-engine", default="edge",
                        choices=["edge", "google", "piper", "openrouter"])
    parser.add_argument("--openrouter-model",
                        default="heygen/heygen-voice-1-turbo",
                        help="model OpenRouter (default: HeyGen free)")
    parser.add_argument("--openrouter-voice", default="bram")
    parser.add_argument("--openrouter-key",
                        default=str(ROOT / "tts" / "openrouter" / "api-key"))
    parser.add_argument("--openrouter-language", default="id")
    args = parser.parse_args()

    if args.list:
        ada = daftar_produksi()
        if not ada:
            print("Belum ada produksi. Buat: python run.py --new \"judul\"")
        else:
            for p in ada:
                final = p / "06-output" / "film-final.mp4"
                status = "✅ final" if final.exists() else "…  draft"
                print(f"  {status}  {p.name}")
        return

    if args.new:
        buat_produksi(args.new)
        return

    pakai_venv()

    production = pilih_produksi(args)
    slug = production.name

    if args.only:
        urutan = [args.only]
    else:
        urutan = list(range(max(2, args.dari), 9))

    pastikan_aset_overlay(production)
    cek_prasyarat(production, urutan, args.skip_tts)

    py = str(VENV_PY) if VENV_PY.exists() else sys.executable

    tts_cmd = [
        py, str(SCRIPTS / "04_tts_align.py"),
        "--engine", args.tts_engine,
    ]
    if args.tts_engine == "openrouter":
        tts_cmd += [
            "--openrouter-model", args.openrouter_model,
            "--openrouter-voice", args.openrouter_voice,
            "--openrouter-key", args.openrouter_key,
        ]
        if args.openrouter_language:
            tts_cmd += ["--openrouter-language", args.openrouter_language]
    if args.skip_tts:
        tts_cmd.append("--skip-tts")

    hyperframes = shutil.which("hyperframes")
    # Render HyperFrames selalu tanpa audio; 06_finalize.sh yang menambahkan
    # narasi. Nama "silent" supaya tidak ada yang mengira ini hasil final.
    render_cmd = (
        [hyperframes, "render", "-o", "../06-output/film-silent.mp4"]
        if hyperframes else
        ["npx", "hyperframes", "render", "-o", "../06-output/film-silent.mp4"]
    )

    tahap = {
        2: ("Suara + alignment", tts_cmd),
        3: ("Model 3D", [
            "blender", "-b", "--python",
            str(SCRIPTS / "01_scene_template.py"),
        ]),
        4: ("Render plat", [
            "bash", str(SCRIPTS / "02_render_plate.sh"),
        ]),
        5: ("Encode plat", [
            "bash", str(SCRIPTS / "03_encode_plate.sh"),
        ]),
        6: ("Build overlay", [
            py, str(SCRIPTS / "05_build_overlay.py"),
        ]),
        7: ("Render final", render_cmd),
        8: ("Finalisasi", [
            "bash", str(SCRIPTS / "06_finalize.sh"),
        ]),
    }

    (production / "02-blender").mkdir(exist_ok=True)

    env = os.environ.copy()
    env["MGP_PRODUCTION"] = str(production)

    print(f"→ Produksi: {slug}")
    print(f"→ Menjalankan tahap: {', '.join(map(str, urutan))}")

    for nomor in urutan:
        nama, cmd = tahap[nomor]
        cwd = production / "05-overlay" if nomor == 7 else production
        jalankan(f"{nomor}. {nama}", cmd, cwd=cwd, env=env)

    film_final = production / "06-output" / "film-final.mp4"
    film_silent = production / "06-output" / "film-silent.mp4"
    cover = production / "06-output" / "cover.jpg"

    print("")
    print("=" * 64)
    print("  SELESAI")
    print("=" * 64)
    if 8 in urutan and film_final.exists():
        print(f"  Film: {film_final.relative_to(ROOT)}  (dengan audio)")
    elif 7 in urutan and film_silent.exists():
        print(f"  Render senyap: {film_silent.relative_to(ROOT)}")
        print("  Belum ada audio — jalankan tahap 8 untuk mux narasi.")
    elif film_final.exists():
        print(f"  Film: {film_final.relative_to(ROOT)}  (dengan audio)")
    else:
        print("  Belum ada film final.")
    print(f"  Cover: {cover.relative_to(ROOT)}")
    print("")
    print("  Sebelum posting: tonton 2x, cek angka, minta AI juri nilai.")


if __name__ == "__main__":
    main()

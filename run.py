#!/usr/bin/env python3
"""
run.py — orkestrator pipeline (multi-produksi).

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
    python run.py <slug> --skip-cek-naskah   # lewati lint naskah (Gate 0)
    python run.py <slug> --skip-cek-adegan   # lewati cek rencana adegan (Gate 0)
    python run.py <slug> --skip-qa           # lewati QA frame sebelum encode
    python run.py <slug> --skip-cek-label    # lewati cek labels.json
    python run.py <slug> --skip-qa-scene     # lewati QA scene (Gate 2)
    python run.py <slug> --only 4 --range 100-200   # render sebagian frame
    python run.py <slug> --tts-engine openrouter
    python run.py <slug> --pause 2,3,6,8     # berhenti di titik periksa
    python run.py <slug> --pause none        # tanpa titik periksa
    python run.py <slug> --yes               # lewati semua titik periksa

Tahap:
    1  riset & naskah     (manual / LLM — tidak otomatis)
    2  suara + align      python 04_tts_align.py
    3  model 3D           blender 02-blender/scene.py
    4  render plat        blender -a
    5  encode plat        ffmpeg
    6  build overlay      python 05-overlay/build.py
    7  render final       hyperframes render
    8  finalisasi         ffmpeg mux + cover + caption

Audio sengaja dijalankan SEBELUM render 3D. Dengan begitu panjang plat
otomatis mengikuti durasi narasi, jadi tidak ada video freeze di akhir.
"""

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT / "scripts"
TEMPLATE = ROOT / "template"
PRODUCTIONS = ROOT / "production"
VENV_DIR = ROOT / ".venv"
VENV_PY = VENV_DIR / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

sys.path.insert(0, str(SCRIPTS))
from check_brand import check as check_brand  # noqa: E402
from jobcfg import JOB_KEYS as ORDER_JOBCFG  # noqa: E402
from jobcfg import load as load_jobcfg  # noqa: E402
from jobcfg import last_version  # noqa: E402
from model_kit import ModelError, prepare as prepare_model_3d  # noqa: E402
import sfx_default  # noqa: E402

# Tahap yang punya gate manusia (lihat template/CHECKPOINTS.md.example).
PAUSE_GATE = (2, 3, 6, 8)
GATE_FOR_STAGE = {2: 1, 3: 2, 6: 3, 8: 4}

# Dipakai kalau production/<slug>/CHECKPOINTS.md belum ada.
CHECKLIST_BAWAAN = {
    2: [
        "- [ ] Dengarkan narasi di HP, bukan speaker laptop.",
        "- [ ] Pace dan jeda terasa wajar.",
        "- [ ] Ejaan istilah sesuai spelling.json.",
        "- [ ] Jumlah kata words.json cocok dengan naskah.",
    ],
    3: [
        "- [ ] Buka 02-blender/preview.png dan 3–5 still.",
        "- [ ] Komposisi dan kamera pas; tidak ada bagian terpotong.",
        "- [ ] Label tidak masuk top 10% / bottom 20%.",
        "- [ ] qa_scene.py sudah dijalankan (kalau tersedia).",
    ],
    4: [
        "- [ ] Cek 3–5 frame 03-plate/f_*.png.",
        "- [ ] Resolusi 1080×1920 dan tidak ada frame hitam/kosong.",
    ],
    5: [
        "- [ ] plate.mp4 bisa diputar sampai akhir.",
        "- [ ] Durasi plat cocok dengan narasi.",
        "- [ ] Guard f_{N+1}.png ada; frame 1 vs N+1 sudah dicek (cek_loop).",
    ],
    6: [
        "- [ ] Buka overlay/preview di HyperFrames.",
        "- [ ] Label muncul tepat saat kata anchor diucapkan.",
        "- [ ] Caption maks 6 kata / 34 karakter, tidak overlap.",
        "- [ ] Tes render 3 detik: caption dan label ikut bergerak.",
    ],
    7: [
        "- [ ] film-silent.mp4 bisa diputar sampai akhir.",
        "- [ ] Gerak overlay dan caption sinkron dengan narasi.",
        "- [ ] Tidak ada frame hitam di akhir.",
    ],
    8: [
        "- [ ] Tonton film-final.mp4 dua kali sampai habis.",
        "- [ ] Loop: kalimat akhir menyambung ke hook.",
        "- [ ] Loudness −16 LUFS ±1, true peak ≤ −1,5 dBTP.",
        "- [ ] Semua angka di layar ada di facts.md.",
        "- [ ] Cover dan caption posting sudah dicek di ukuran kecil.",
    ],
}


def now_iso() -> str:
    """Waktu lokal sebagai ISO 8601 (contoh: 2026-11-26T10:00:00+07:00)."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def parse_pause(nilai: str) -> set[int]:
    """Ubah '2,3,6,8' / 'all' / 'none' jadi himpunan nomor tahap."""
    teks = nilai.strip().lower()
    if teks in ("", "none"):
        return set()
    if teks == "all":
        return set(range(2, 9))

    hasil: set[int] = set()
    for bagian in teks.split(","):
        bagian = bagian.strip()
        if not bagian:
            raise ValueError(
                f"--pause {nilai!r} punya bagian kosong; "
                "contoh yang benar: 2,3,6,8"
            )
        if not bagian.isdigit():
            raise ValueError(
                f"--pause {nilai!r} bukan nomor tahap; "
                "pakai 2,3,6,8, all, atau none"
            )
        nomor = int(bagian)
        if not 2 <= nomor <= 8:
            raise ValueError(
                f"--pause {nilai!r}: tahap {nomor} di luar 2–8"
            )
        hasil.add(nomor)
    return hasil


def resolve_pause_stages(nilai: str | None, ya: bool,
                   stdin_tty: bool) -> set[int]:
    """Tentukan tahap yang berhenti untuk titik periksa.

    Default: 2,3,6,8 kalau stdin TTY; none kalau bukan TTY. --yes menang.
    """
    if ya:
        if nilai is not None:
            try:
                parse_pause(nilai)
            except ValueError as e:
                sys.exit(f"ERROR: {e}")
        return set()

    if nilai is None:
        return set(PAUSE_GATE) if stdin_tty else set()

    try:
        daftar = parse_pause(nilai)
    except ValueError as e:
        sys.exit(f"ERROR: {e}")

    if not stdin_tty and daftar:
        sys.exit(
            "ERROR: --pause butuh stdin interaktif, tapi stdin bukan TTY.\n"
            "Untuk mode non-interaktif pakai --yes (lewati semua titik "
            "periksa) atau --pause none."
        )
    return daftar


def write_json_atomic(path: Path, data: dict) -> None:
    """Tulis JSON lewat .tmp lalu os.replace, supaya file tidak setengah jadi."""
    path.parent.mkdir(parents=True, exist_ok=True)
    sementara = path.with_name(path.name + ".tmp")
    sementara.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(sementara, path)


def gate_for_stage(nomor: int) -> int | None:
    return GATE_FOR_STAGE.get(nomor)


def read_gate_checklist(production: Path, nomor: int) -> list[str] | None:
    """Ambil baris '- [ ]' dari bagian Gate yang cocok untuk tahap nomor.

    Gate dipetakan lewat GATE_UNTUK_TAHAP (tahap 2 → Gate 1, dst). Judul yang
    menyebut 'setelah tahap N' juga diterima, jadi file boleh diberi keterangan
    tambahan. 'sebelum tahap N' sengaja tidak cocok (itu Gate 0).
    """
    path = production / "CHECKPOINTS.md"
    if not path.exists():
        return None

    gate = gate_for_stage(nomor)
    teks = path.read_text(encoding="utf-8")
    for blok in re.split(r"(?m)^##\s+", teks)[1:]:
        judul, _, isi = blok.partition("\n")
        cocok_judul = re.match(
            r"Gate\s+(\d+)\b(.*)$", judul.strip(), re.IGNORECASE
        )
        if not cocok_judul:
            continue
        nomor_gate = int(cocok_judul.group(1))
        keterangan = cocok_judul.group(2).casefold()
        cocok = (
            (gate is not None and nomor_gate == gate)
            or f"setelah tahap {nomor}" in keterangan
        )
        if not cocok:
            continue
        baris: list[str] = []
        for b in isi.splitlines():
            bersih = b.strip()
            if bersih.startswith(("- [ ]", "- [x]", "- [X]")):
                baris.append(bersih)
            elif baris and bersih and b[:1].isspace():
                # Lanjutan bullet yang terlipat ke baris berikutnya.
                baris[-1] += " " + bersih
        return baris or None
    return None


def default_checklist(nomor: int) -> list[str]:
    return CHECKLIST_BAWAAN.get(
        nomor,
        [
            f"- [ ] Periksa hasil tahap {nomor} sebelum lanjut.",
            "- [ ] Tidak ada error di log tahap ini.",
        ],
    )


def write_checkpoint(production: Path, nomor: int, nama: str,
                     mulai_tahap: str, finished: str, tunggu: float,
                     keputusan: str, catatan: str = "") -> Path:
    """Tulis 06-output/.checkpoint-N.json (atomik)."""
    data = {
        "stage": nomor,
        "name": nama,
        "started_at": mulai_tahap,
        "finished_at": finished,
        "wait_seconds": round(tunggu, 1),
        "decision": keputusan,
        "note": catatan,
    }
    path = production / "06-output" / f".checkpoint-{nomor}.json"
    write_json_atomic(path, data)
    return path


def wait_at_checkpoint(nomor: int, nama: str, production: Path,
                      rekaman: "Recording", mulai_tahap: str,
                      input_fn=input, cetak=print) -> None:
    """Cetak checklist gate, tunggu keputusan manusia, tulis checkpoint."""
    gate = gate_for_stage(nomor)
    asal = "CHECKPOINTS.md" if (production / "CHECKPOINTS.md").exists() \
        else "checklist bawaan"

    cetak("")
    cetak("─" * 64)
    label_gate = f"Gate {gate}" if gate is not None else f"tahap {nomor}"
    cetak(f"  TITIK PERIKSA — {label_gate} setelah tahap {nomor}: {nama}")
    cetak(f"  Checklist: {asal}")
    cetak("─" * 64)

    daftar = read_gate_checklist(production, nomor) or default_checklist(nomor)
    for baris in daftar:
        cetak(f"  {baris}")
    cetak("")
    cetak("  AI tidak bisa mendengar/menonton. Keputusan ada di manusia.")

    mulai_tunggu = time.monotonic()
    while True:
        try:
            jawab = input_fn(
                "  Lanjut? [Enter/y = lanjut, n/q = batal] "
            )
        except EOFError:
            jawab = "q"
            cetak("  ⚠️  stdin habis; dianggap batal.")
        jawab = jawab.strip().casefold()
        if jawab in ("", "y", "ya", "yes"):
            keputusan = "lanjut"
            break
        if jawab in ("n", "no", "tidak", "q", "quit", "batal"):
            keputusan = "batal"
            break
        cetak("  ⚠️  Jawaban tidak dikenal. Ketik Enter/y, atau n/q untuk batal.")

    tunggu = time.monotonic() - mulai_tunggu
    path = write_checkpoint(
        production, nomor, nama, mulai_tahap, now_iso(), tunggu, keputusan,
    )
    rekaman.add_checkpoint(nomor, tunggu, keputusan)

    cetak("")
    if keputusan == "lanjut":
        cetak(f"  ✅ Lanjut (menunggu {tunggu:.1f} detik).")
        cetak(f"  → Checkpoint: {path.name}")
        return

    cetak(f"  ❌ Dibatalkan di titik periksa setelah tahap {nomor}.")
    cetak("     Tahap yang sudah selesai tetap tercatat di 06-output/timing.json.")
    raise SystemExit(130)


def use_venv() -> None:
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


def list_productions() -> list[Path]:
    if not PRODUCTIONS.is_dir():
        return []
    return sorted(
        p for p in PRODUCTIONS.iterdir()
        if p.is_dir() and not p.name.startswith(".")
    )


def summarize_output(production: Path) -> tuple[str, str, str]:
    """Status --list: (status, label versi, daftar output).

    Versi terakhir dibaca dari `history.md` (P2-1), bukan dari nama file,
    supaya output lama yang belum ber-versi tidak dianggap versi 1.
    """
    out = production / "06-output"
    slug = production.name
    versi = last_version(production)

    final = (out / "film-final.mp4").is_file()
    status = "✅ final" if final else "...  draft"

    daftar = []
    if final:
        daftar.append("final")
    if versi:
        if (out / f"{slug}-v{versi}.mp4").is_file():
            daftar.append(f"v{versi}")
        if (out / f"{slug}-v{versi}-phone.mp4").is_file():
            daftar.append("phone")
        if (out / f"{slug}-v{versi}-nomusic.mp4").is_file():
            daftar.append("nomusic")
    if (out / "cover.jpg").is_file():
        daftar.append("cover")
    if (out / "caption.txt").is_file():
        daftar.append("caption")
    if not daftar:
        daftar.append("belum ada output")

    label = f"v{versi}" if versi else "-"
    return status, label, ", ".join(daftar)


def create_production(nama: str) -> Path:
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

    # narration.txt.example → narration.txt, facts.md.example → facts.md, dst.
    # music.json.example sengaja TETAP contoh: kalau di-rename, setiap
    # produksi baru langsung "punya musik" dengan aset yang tidak ada.
    for file in sorted(tujuan.rglob("*.example")):
        if file.name == "music.json.example":
            continue
        file.rename(file.with_name(file.name[:-len(".example")]))

    # NAME di template masih "judul-produksi". Ganti hanya baris itu supaya
    # label film sama dengan slug; nilai job.env lain tidak boleh berubah.
    job_env = tujuan / "job.env"
    if job_env.exists():
        baris = job_env.read_text(encoding="utf-8").splitlines(keepends=True)
        for i, b in enumerate(baris):
            if b.strip() == "NAME=judul-produksi":
                akhir = b[len(b.rstrip("\r\n")):]
                baris[i] = f"NAME={slug}{akhir}"
                break
        job_env.write_text("".join(baris), encoding="utf-8")

    print(f"✅ Produksi dibuat: {tujuan.relative_to(ROOT)}")
    print("")
    print("Isi dulu file sumbernya:")
    print(f"  {tujuan.relative_to(ROOT)}/01-research/narration.txt")
    print(f"  {tujuan.relative_to(ROOT)}/01-research/facts.md")
    print(f"  {tujuan.relative_to(ROOT)}/01-research/caption.txt")
    print(f"  {tujuan.relative_to(ROOT)}/01-research/models.json")
    print("")
    print("Tambahkan model 3D open source (opsional, tapi utamakan):")
    print(f"  python scripts/model_kit.py -p {tujuan.relative_to(ROOT)} "
          "tambah-polyhaven <slug> --id <id>")
    print("")
    print("Audio: tanpa musik, SFX default aktif (tick label + thump "
          "punchline).")
    print("Ubah cue di 05-overlay/music.json; SFX_DEFAULT=0 mencegah "
          "pembuatan otomatis.")
    print("")
    print("Lalu jalankan:")
    print(f"  python run.py --production {slug}")
    return tujuan


def resolve_production(target: str) -> Path:
    kandidat = [Path(target).expanduser(), PRODUCTIONS / target]

    for p in kandidat:
        if not p.is_dir():
            continue
        p = p.resolve()
        if not (p / "01-research").is_dir() or not (p / "05-overlay").is_dir():
            sys.exit(
                f"ERROR: {p} bukan folder produksi "
                "(harus punya 01-research/ dan 05-overlay/)."
            )
        return p

    ada = list_productions()
    daftar = "\n".join(f"  - {p.name}" for p in ada) or "  (belum ada)"
    sys.exit(f"ERROR: produksi {target!r} tidak ditemukan.\n{daftar}")


def select_production(args: argparse.Namespace) -> Path:
    target = args.production or args.produksi
    if target:
        return resolve_production(target)

    # Kalau dijalankan dari dalam folder produksi, pakai itu.
    cwd = Path.cwd().resolve()
    for p in [cwd, *cwd.parents]:
        if p.parent == PRODUCTIONS.resolve() and (p / "01-research").is_dir():
            return p

    ada = list_productions()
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


def ensure_overlay_assets(production: Path) -> None:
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
    (overlay / "assets" / "music").mkdir(parents=True, exist_ok=True)


def prepare_default_sfx(production: Path, cfg: dict) -> None:
    """Tulis music.json default (tick label + thump punchline) sekali.

    Dipanggil setelah tahap 2 (words.json siap) dan sebelum build overlay
    supaya preview HyperFrames ikut memuat SFX. Kalau music.json sudah ada,
    cue manusia tidak pernah ditimpa. Kegagalan di sini tidak menghentikan
    render: SFX adalah lapisan tambahan, bukan prasyarat.
    """
    if str(cfg.get("SFX_DEFAULT", "1")) != "1":
        return
    music = production / "05-overlay" / "music.json"
    if music.exists():
        return
    try:
        cue = sfx_default.build_cues(production)
        if cue:
            sfx_default.write(production, cue)
    except (OSError, ValueError, KeyError, SystemExit) as e:
        print(f"⚠️  SFX default gagal dibuat: {e}. Lanjut tanpa SFX.")


class Recording:
    """Catatan waktu mesin + manusia untuk satu run, ditulis ke timing.json."""

    def __init__(self, production: Path, slug: str):
        self.production = production
        self.slug = slug
        self.started_at = now_iso()
        self.finished_at: str | None = None
        self.path = production / "06-output" / "timing.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)

        # `timing.json` adalah catatan akumulatif: `--only N` dan render ulang
        # tidak boleh menghapus tahap lain. Tahap dengan nomor sama diganti
        # (hasil run terbaru), bukan diduplikasi.
        lama_tahap: dict[int, dict] = {}
        lama_checkpoint: dict[int, dict] = {}
        try:
            lama = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            lama = {}
        for item in lama.get("stages", []):
            if isinstance(item, dict) and isinstance(item.get("stage"), int):
                lama_tahap[item["stage"]] = item
        for item in lama.get("checkpoints", []):
            if isinstance(item, dict) and isinstance(item.get("stage"), int):
                lama_checkpoint[item["stage"]] = item
        self.stages: list[dict] = [lama_tahap[k] for k in sorted(lama_tahap)]
        self.checkpoints: list[dict] = [
            lama_checkpoint[k] for k in sorted(lama_checkpoint)
        ]

    def add_stage(self, nomor: int, nama: str, command: list[str],
                     mulai: str, finished: str, detik: float,
                     status: str = "selesai") -> dict:
        catatan = {
            "stage": nomor,
            "name": nama,
            "seconds": round(detik, 2),
            "command": shlex.join(command),
            "started_at": mulai,
            "finished_at": finished,
            "status": status,
        }
        self.stages = [s for s in self.stages if s.get("stage") != nomor]
        self.stages.append(catatan)
        self.stages.sort(key=lambda s: s.get("stage", 0))
        self.write()
        return catatan

    def add_checkpoint(self, nomor: int, tunggu: float,
                          keputusan: str) -> None:
        self.checkpoints = [
            c for c in self.checkpoints if c.get("stage") != nomor
        ]
        self.checkpoints.append({
            "stage": nomor,
            "wait_seconds": round(tunggu, 1),
            "decision": keputusan,
        })
        self.checkpoints.sort(key=lambda c: c.get("stage", 0))
        self.write()

    def finished(self) -> None:
        if self.finished_at is None:
            self.finished_at = now_iso()

    def data(self) -> dict:
        return {
            "production": self.slug,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "stages": self.stages,
            "checkpoints": self.checkpoints,
            "total_machine_seconds": round(
                sum(float(s["seconds"]) for s in self.stages), 2
            ),
            "total_human_seconds": round(
                sum(float(c["wait_seconds"]) for c in self.checkpoints), 1
            ),
        }

    def write(self) -> None:
        write_json_atomic(self.path, self.data())


def run(nomor: int, nama: str, cmd: list[str], cwd: Path,
             env: dict[str, str], rekaman: Recording) -> dict:
    print("")
    print("=" * 64)
    print(f"  TAHAP {nomor}: {nama}")
    print("=" * 64)

    mulai_iso = now_iso()
    mulai = time.monotonic()
    hasil = subprocess.run(cmd, cwd=cwd, env=env)
    durasi = time.monotonic() - mulai
    selesai_iso = now_iso()

    status = "selesai" if hasil.returncode == 0 else "gagal"
    catatan = rekaman.add_stage(
        nomor, nama, cmd, mulai_iso, selesai_iso, durasi, status=status,
    )

    if hasil.returncode != 0:
        print("")
        print(f"❌ GAGAL di tahap: {nama}")
        print(f"   Command: {' '.join(cmd)}")
        sys.exit(hasil.returncode)

    print(f"✅ {nama} — {durasi:.1f} detik")
    return catatan


def check_production_brand(production: Path) -> None:
    """Hentikan produksi kalau ada kata brand terlarang di konten."""
    temuan = check_brand(production)
    if not temuan:
        print("→ Brand guard: bersih")
        return
    print("❌ Kata brand terlarang ditemukan:")
    for item in temuan:
        print(f"   {item['path']}:{item['line']}: {item['text']}")
    sys.exit(
        "ERROR: ganti kata terlarang dengan kata netral "
        "(mis. dibongkar, dibuka, dijelaskan)."
    )


def prepare_production_models(production: Path) -> None:
    """Unduh model 3D open source sebelum scene Blender dijalankan."""
    try:
        prepare_model_3d(production)
    except ModelError as err:
        sys.exit(f"ERROR: model 3D: {err}")


def check_prerequisites(production: Path, urutan: list[int],
                  skip_tts: bool,
                  scene_rel: str = "02-blender/scene.py",
                  overlay_rel: str = "05-overlay/build.py") -> None:
    """Pastikan file input & tool yang dibutuhkan tahap terpilih tersedia."""
    narration = production / "01-research" / "narration.txt"
    narasi = production / "04-audio" / "narration.wav"
    narasi_rapi = production / "04-audio" / "narration-clean.wav"
    words_json = production / "04-audio" / "words.json"
    scene_blend = production / "02-blender" / "scene.blend"
    plate_mp4 = production / "05-overlay" / "assets" / "plate.mp4"
    index_html = production / "05-overlay" / "index.html"
    film_silent = production / "06-output" / "film-silent.mp4"
    film_final = production / "06-output" / "film-final.mp4"

    masalah = []
    peringatan = []

    def butuh(nomor: int) -> bool:
        return nomor in urutan

    if butuh(2):
        if skip_tts:
            if not narasi_rapi.exists() and not narasi.exists():
                masalah.append(
                    "  - --skip-tts butuh 04-audio/narration-clean.wav "
                    "(atau narration.wav)"
                )
        elif not narration.exists():
            masalah.append(f"  - {narration} (naskah 150-158 kata)")

    if butuh(3):
        if not shutil.which("blender"):
            masalah.append("  - blender tidak ada di PATH")
        if not (production / scene_rel).is_file():
            masalah.append(
                f"  - {production / scene_rel} (scene per produksi wajib ada)"
            )
        if not words_json.exists() and not narasi_rapi.exists():
            peringatan.append(
                "  - Narasi belum ada: durasi plat memakai TARGET_DUR dari "
                "job.env, bukan durasi narasi.\n"
                "    Jalankan tahap 2 dulu supaya durasi ikut narasi."
            )

    if butuh(4):
        if not shutil.which("blender"):
            masalah.append("  - blender tidak ada di PATH")
        if not scene_blend.exists() and not butuh(3):
            masalah.append(
                f"  - {scene_blend} (jalankan tahap 3 / "
                f"blender -b --python {scene_rel}, dari folder produksi)"
            )

    if butuh(6):
        if not (production / overlay_rel).is_file():
            masalah.append(
                f"  - {production / overlay_rel} (build overlay wajib ada)"
            )
        if not butuh(2) and not words_json.exists():
            masalah.append(f"  - {words_json} (jalankan tahap 2)")
        if not narration.exists():
            masalah.append(f"  - {narration}")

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
            and not film_silent.exists() and not film_final.exists():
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
        print("Lihat TUTORIAL.md bagian 2 (Prasyarat & instalasi).")
        sys.exit(1)


def run_check_narration(production: Path, py: str) -> None:
    """Gate 0: lint naskah sebelum TTS. Gagal = hentikan pipeline."""
    skrip = SCRIPTS / "check_narration.py"
    if not skrip.exists():
        print("⚠️  scripts/check_narration.py tidak ada; Gate 0 dilewati.")
        return

    cmd = [py, str(skrip), "--production", str(production)]

    print("")
    print("=" * 64)
    print("  GATE 0: cek naskah (sebelum TTS)")
    print("=" * 64)

    hasil = subprocess.run(cmd, cwd=ROOT)
    if hasil.returncode != 0:
        print("")
        print("❌ Gate 0 gagal: naskah belum lolos lint.")
        print("   Perbaiki naskah, atau pakai --skip-cek-naskah.")
        sys.exit(hasil.returncode)


def check_production_storyboard(production: Path, py: str) -> None:
    """Gate 0: rencana adegan wajib ada, detail, SID cocok, objek hook kembali.

    `storyboard.md` hilang = FAIL (bukan dilewati diam-diam): tanpa rencana,
    tidak ada dasar untuk menilai loop visual di Gate 2/4.
    """
    skrip = SCRIPTS / "check_storyboard.py"
    adegan = production / "01-research" / "storyboard.md"

    if not skrip.exists():
        print("⚠️  scripts/check_storyboard.py tidak ada; cek adegan dilewati "
              "(alat repo hilang).")
        return

    print("")
    print("=" * 64)
    print("  GATE 0: cek rencana adegan (sebelum TTS)")
    print("=" * 64)

    if not adegan.exists():
        print("❌ 01-research/storyboard.md tidak ada: rencana adegan wajib.")
        print("   Salin template/01-research/storyboard.md.example, isi satu baris "
              "per beat,")
        print("   dengan detail benda, gerakan, ilustrasi, bagian yang "
              "bergerak,")
        print("   kamera, dan objek sekitar.")
        print("   Lalu jalankan scripts/check_storyboard.py --strict.")
        sys.exit(1)

    hasil = subprocess.run(
        [py, str(skrip), "--production", str(production), "--strict"],
        cwd=ROOT,
    )
    if hasil.returncode != 0:
        print("❌ cek_adegan gagal: perbaiki rencana adegan, "
              "atau pakai --skip-cek-adegan.")
        sys.exit(hasil.returncode)


def check_qa_frames(production: Path, py: str) -> None:
    """QA frame sebelum encode: tolak suspect dan plate campuran."""
    plate = production / "03-plate"
    if not plate.is_dir() or not any(plate.glob("f_*.png")):
        print("⚠️  03-plate kosong; QA frame dilewati.")
        return

    skrip = SCRIPTS / "qa_frames.py"
    if not skrip.exists():
        print("⚠️  scripts/qa_frames.py tidak ada; QA frame dilewati.")
        return

    print("")
    print("=" * 64)
    print("  QA FRAME: scan sebelum encode")
    print("=" * 64)

    hasil = subprocess.run(
        [py, str(skrip), "--production", str(production)], cwd=ROOT
    )
    if hasil.returncode != 0:
        print("❌ qa_frames gagal dijalankan.")
        sys.exit(hasil.returncode)

    skrip_seam = SCRIPTS / "check_loop.py"
    if skrip_seam.exists():
        print("")
        print("=" * 64)
        print("  CEK SEAM: frame 1 vs guard N+1")
        print("=" * 64)
        hasil = subprocess.run(
            [py, str(skrip_seam), "--production", str(production)],
            cwd=ROOT,
        )
        if hasil.returncode != 0:
            print("❌ cek seam gagal: guard N+1 tidak identik dengan frame 1 "
                  "atau tidak ada. Perbaiki scene, jangan encode.")
            sys.exit(hasil.returncode)
    else:
        print("⚠️  scripts/check_loop.py tidak ada; cek seam dilewati.")

    laporan = production / "06-output" / "qa" / "scan.json"
    try:
        data = json.loads(laporan.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print("⚠️  scan.json tidak terbaca; QA frame dilewati.")
        return

    suspect = int(data.get("suspect_count", 0))
    if "critical_count" in data:
        critical = int(data.get("critical_count", 0) or 0)
        advisory = int(data.get("advisory_count", 0) or 0)
    else:
        # scan.json lama belum punya severity: semua suspect dianggap kritis.
        critical, advisory = suspect, 0

    if critical:
        print(f"❌ {critical} frame suspect kritis (near-black). "
              f"Lihat {laporan.relative_to(ROOT)}")
        kritis = [item for item in data.get("suspects", [])
                  if item.get("severity", "critical") == "critical"]
        for item in kritis[:10]:
            print(f"   - {item.get('frame')} "
                  f"({item.get('kind', 'delta')}, skor {item.get('score')})")
        print("   Perbaiki dengan scripts/rerender_plate.sh, "
              "atau pakai --skip-qa.")
        sys.exit(1)

    if advisory:
        print(f"⚠️  {advisory} frame beda dari tetangga (advisory, bukan "
              f"near-black): lihat {laporan.relative_to(ROOT)}")
        beda = [item for item in data.get("suspects", [])
                if item.get("severity") == "advisory"]
        for item in beda[:5]:
            print(f"   - {item.get('frame')} (skor {item.get('score')})")
        if len(beda) > 5:
            print(f"   … {len(beda) - 5} lagi tidak ditampilkan")

    manifest = plate / "manifest.json"
    partial = False
    if manifest.exists():
        try:
            partial = bool(json.loads(
                manifest.read_text(encoding="utf-8")).get("partial", False)
            )
        except (OSError, ValueError):
            partial = False
    if partial:
        print("❌ manifest menandai render parsial (partial=true): "
              "plate campuran scene lama/baru. Render ulang penuh.")
        sys.exit(1)

    print(f"✅ QA frame: 0 critical, {advisory} advisory, partial={partial}")


def check_overlay_labels(production: Path, py: str) -> None:
    """Pastikan label punya anchor valid sebelum overlay dibangun."""
    labels = production / "01-research" / "labels.json"
    skrip = SCRIPTS / "check_labels.py"

    if not skrip.exists():
        print("⚠️  scripts/check_labels.py tidak ada; cek label dilewati "
              "(alat repo hilang).")
        return

    if not labels.exists():
        print("❌ labels.json tidak ada: 01-research/labels.json wajib.\n"
              "   Buat labels.json, lalu jalankan "
              "scripts/check_labels.py --production <slug> --strict.\n"
              "   Build overlay tidak punya label cadangan.")
        sys.exit(1)

    print("")
    print("=" * 64)
    print("  CEK LABEL: anchor & timing sebelum build overlay")
    print("=" * 64)

    hasil = subprocess.run(
        [py, str(skrip), "--production", str(production), "--strict"],
        cwd=ROOT,
    )
    if hasil.returncode != 0:
        print("❌ cek_label gagal: perbaiki labels.json/anchor, "
              "atau pakai --skip-cek-label.")
        sys.exit(hasil.returncode)


def check_qa_scene(production: Path, py: str, strict: bool) -> None:
    """Gate 2: QA scene + preview ladder setelah tahap 3."""
    skrip = SCRIPTS / "qa_scene.py"
    if not skrip.exists():
        print("⚠️  scripts/qa_scene.py tidak ada; Gate 2 dilewati.")
        return

    cmd = [py, str(skrip), "--production", str(production)]
    if strict:
        cmd.append("--strict")

    print("")
    print("=" * 64)
    print("  GATE 2: QA scene + preview (sebelum render mahal)")
    print("=" * 64)

    hasil = subprocess.run(cmd, cwd=ROOT)
    if hasil.returncode == 2:
        print("⚠️  QA scene tidak tersedia (blender gagal/tidak ada). "
              "Gate 2 harus diperiksa manusia; jangan anggap lulus.")
        return
    if hasil.returncode != 0:
        print("❌ Gate 2 gagal: defect scene kritis. "
              "Perbaiki scene, atau pakai --skip-qa-scene.")
        sys.exit(hasil.returncode)

    preview = SCRIPTS / "preview_cues.py"
    if preview.exists():
        subprocess.run(
            [py, str(preview), "--production", str(production)],
            cwd=ROOT,
        )


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "produksi", nargs="?", metavar="SLUG",
        help="slug produksi (mis. video-baru)",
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
    parser.add_argument(
        "--skip-cek-naskah", action="store_true",
        help="lewati Gate 0 (lint naskah) sebelum tahap 2",
    )
    parser.add_argument(
        "--skip-cek-adegan", action="store_true",
        help="lewati Gate 0 (cek rencana adegan) sebelum tahap 2",
    )
    parser.add_argument(
        "--skip-qa", action="store_true",
        help="lewati QA frame sebelum encode (tahap 5)",
    )
    parser.add_argument(
        "--skip-cek-label", action="store_true",
        help="lewati cek labels.json sebelum build overlay (tahap 6)",
    )
    parser.add_argument(
        "--skip-qa-scene", action="store_true",
        help="lewati QA scene + preview setelah tahap 3 (Gate 2)",
    )
    parser.add_argument(
        "--strict-qa-scene", action="store_true",
        help="jadikan warning QA scene sebagai kegagalan",
    )
    parser.add_argument(
        "--range", dest="rentang", metavar="A-B", default=None,
        help="render hanya rentang frame A-B (dipakai dengan --only 4)",
    )
    parser.add_argument(
        "--pause", dest="pause", metavar="N,N,...", default=None,
        help="berhenti di titik periksa setelah tahap N "
             "(contoh: 2,3,6,8; all = semua tahap 2–8; none = tanpa pause). "
             "Default: 2,3,6,8 kalau stdin TTY, none kalau bukan TTY",
    )
    parser.add_argument(
        "-y", "--yes", action="store_true",
        help="lewati semua titik periksa (mode non-interaktif)",
    )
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
        ada = list_productions()
        if not ada:
            print("Belum ada produksi. Buat: python run.py --new \"judul\"")
        else:
            for p in ada:
                status, versi, output = summarize_output(p)
                print(f"  {status}  {versi:<4} {p.name}")
                print(f"           output: {output}")
        return

    if args.new:
        create_production(args.new)
        return

    use_venv()

    daftar_pause = resolve_pause_stages(
        args.pause, args.yes, sys.stdin.isatty()
    )

    production = select_production(args)
    slug = production.name

    # Baca job.env sebelum tahap apa pun berjalan. SCENE/OVERLAY wajib
    # menunjuk file per produksi; tidak ada konten cadangan.
    cfg = load_jobcfg(production)
    scene_rel = cfg["SCENE"]
    overlay_rel = cfg["OVERLAY"]
    scene_file = production / scene_rel
    overlay_file = production / overlay_rel

    if args.only:
        urutan = [args.only]
    else:
        urutan = list(range(max(2, args.dari), 9))

    if daftar_pause:
        tidak_jalan = sorted(daftar_pause - set(urutan))
        if tidak_jalan:
            print(
                "⚠️  --pause diabaikan untuk tahap yang tidak dijalankan: "
                f"{', '.join(map(str, tidak_jalan))}"
            )

    if args.rentang and args.only != 4:
        print("⚠️  --range hanya dipakai dengan --only 4; diabaikan.")
        args.rentang = None

    rekaman = Recording(production, slug)

    try:
        ensure_overlay_assets(production)
        check_prerequisites(production, urutan, args.skip_tts,
                      scene_rel=scene_rel, overlay_rel=overlay_rel)
        if str(cfg.get("BRAND_GUARD", "1")) == "1":
            check_production_brand(production)

        py = str(VENV_PY) if VENV_PY.exists() else sys.executable

        if 2 in urutan:
            if not args.skip_cek_naskah:
                run_check_narration(production, py)
            if not args.skip_cek_adegan:
                check_production_storyboard(production, py)

        if 3 in urutan:
            prepare_production_models(production)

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

        build_cmd = [py, str(overlay_file)]

        tahap = {
            2: ("Suara + alignment", tts_cmd),
            3: ("Model 3D", [
                "blender", "-b", "--python", str(scene_file),
            ]),
            4: ("Render plat", [
                "bash", str(SCRIPTS / "02_render_plate.sh"),
                "--resume", "--force",
            ]),
            5: ("Encode plat", [
                "bash", str(SCRIPTS / "03_encode_plate.sh"),
            ]),
            6: ("Build overlay", build_cmd),
            7: ("Render final", render_cmd),
            8: ("Finalisasi", [
                "bash", str(SCRIPTS / "06_finalize.sh"),
            ]),
        }

        if args.rentang:
            tahap[4][1].extend(["--range", args.rentang])

        (production / "02-blender").mkdir(exist_ok=True)

        env = os.environ.copy()
        env["MGP_PRODUCTION"] = str(production)
        # Teruskan angka job.env yang sudah digabung ke script tahap. Script
        # yang membaca environment (mis. FPS di 03_encode_plate.sh) ikut
        # konsisten tanpa perlu sumber angka kedua.
        for kunci in ORDER_JOBCFG:
            env[kunci] = str(cfg[kunci])

        print(f"→ Produksi: {slug}")
        asal_cfg = "job.env" if (production / "job.env").exists() else "default"
        asal_dur = "" if cfg["words"] else " (TARGET_DUR, words.json belum ada)"
        print(f"→ Konfigurasi: {asal_cfg} (FPS {cfg['FPS']}, "
              f"DUR {cfg['DUR']:.2f}s{asal_dur}, {cfg['FRAMES']} frame video "
              f"+ guard = {cfg['RENDER_FRAMES']} render)")
        print(f"→ Menjalankan tahap: {', '.join(map(str, urutan))}")
        if daftar_pause:
            aktif = sorted(daftar_pause & set(urutan))
            if aktif:
                print(
                    "→ Titik periksa setelah tahap: "
                    f"{', '.join(map(str, aktif))}"
                )
            else:
                print("→ Tidak ada titik periksa di urutan ini.")
        else:
            print("→ Titik periksa: tidak aktif")

        for nomor in urutan:
            # Preview HyperFrames (tahap 6) membaca music.json saat build;
            # buat cue default sebelum build kalau --only 6 melewati tahap 2.
            if nomor == 6:
                prepare_default_sfx(production, cfg)
            if nomor == 5 and not args.skip_qa:
                check_qa_frames(production, py)
            if nomor == 6 and not args.skip_cek_label:
                check_overlay_labels(production, py)
            nama, cmd = tahap[nomor]
            cwd = production / "05-overlay" if nomor == 7 else production
            catatan = run(nomor, nama, cmd, cwd=cwd, env=env,
                               rekaman=rekaman)
            if nomor == 2:
                prepare_default_sfx(production, cfg)
            if nomor == 3 and not args.skip_qa_scene:
                check_qa_scene(production, py, args.strict_qa_scene)
            if nomor in daftar_pause:
                wait_at_checkpoint(
                    nomor, nama, production, rekaman,
                    mulai_tahap=catatan["started_at"],
                )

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
        print("  Sebelum posting: tonton 2x, cek angka, simpan penilaian "
              "juri v4, lalu Gate 4 diputuskan manusia.")
        print("  AI tidak bisa menyetujui tayang.")
    finally:
        rekaman.finished()
        rekaman.write()
        try:
            label_waktu = rekaman.path.relative_to(ROOT)
        except ValueError:
            label_waktu = rekaman.path
        print("")
        print(f"→ Waktu mesin/manusia: {label_waktu}")


if __name__ == "__main__":
    main()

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
    python run.py <slug> --skip-check-narration  # skip narration lint (Gate 0)
    python run.py <slug> --skip-check-storyboard # skip storyboard check (Gate 0)
    python run.py <slug> --skip-qa           # lewati QA frame sebelum encode
    python run.py <slug> --skip-check-labels  # skip the labels.json check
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


def parse_pause(value: str) -> set[int]:
    """Ubah '2,3,6,8' / 'all' / 'none' jadi himpunan nomor tahap."""
    text = value.strip().lower()
    if text in ("", "none"):
        return set()
    if text == "all":
        return set(range(2, 9))

    result: set[int] = set()
    for part in text.split(","):
        part = part.strip()
        if not part:
            raise ValueError(
                f"--pause {value!r} punya bagian kosong; "
                "contoh yang benar: 2,3,6,8"
            )
        if not part.isdigit():
            raise ValueError(
                f"--pause {value!r} bukan nomor tahap; "
                "pakai 2,3,6,8, all, atau none"
            )
        number = int(part)
        if not 2 <= number <= 8:
            raise ValueError(
                f"--pause {value!r}: tahap {number} di luar 2–8"
            )
        result.add(number)
    return result


def resolve_pause_stages(value: str | None, ya: bool,
                   stdin_tty: bool) -> set[int]:
    """Tentukan tahap yang berhenti untuk titik periksa.

    Default: 2,3,6,8 kalau stdin TTY; none kalau bukan TTY. --yes menang.
    """
    if ya:
        if value is not None:
            try:
                parse_pause(value)
            except ValueError as e:
                sys.exit(f"ERROR: {e}")
        return set()

    if value is None:
        return set(PAUSE_GATE) if stdin_tty else set()

    try:
        daftar = parse_pause(value)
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
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def gate_for_stage(number: int) -> int | None:
    return GATE_FOR_STAGE.get(number)


def read_gate_checklist(production: Path, number: int) -> list[str] | None:
    """Ambil baris '- [ ]' dari bagian Gate yang cocok untuk tahap nomor.

    Gate dipetakan lewat GATE_UNTUK_TAHAP (tahap 2 → Gate 1, dst). Judul yang
    menyebut 'setelah tahap N' juga diterima, jadi file boleh diberi keterangan
    tambahan. 'sebelum tahap N' sengaja tidak cocok (itu Gate 0).
    """
    path = production / "CHECKPOINTS.md"
    if not path.exists():
        return None

    gate = gate_for_stage(number)
    text = path.read_text(encoding="utf-8")
    for block in re.split(r"(?m)^##\s+", text)[1:]:
        title, _, content = block.partition("\n")
        cocok_title = re.match(
            r"Gate\s+(\d+)\b(.*)$", title.strip(), re.IGNORECASE
        )
        if not cocok_title:
            continue
        number_gate = int(cocok_title.group(1))
        description = cocok_title.group(2).casefold()
        cocok = (
            (gate is not None and number_gate == gate)
            or f"setelah tahap {number}" in description
        )
        if not cocok:
            continue
        line: list[str] = []
        for b in content.splitlines():
            clean = b.strip()
            if clean.startswith(("- [ ]", "- [x]", "- [X]")):
                line.append(clean)
            elif line and clean and b[:1].isspace():
                # Lanjutan bullet yang terlipat ke baris berikutnya.
                line[-1] += " " + clean
        return line or None
    return None


def default_checklist(number: int) -> list[str]:
    return CHECKLIST_BAWAAN.get(
        number,
        [
            f"- [ ] Periksa hasil tahap {number} sebelum lanjut.",
            "- [ ] Tidak ada error di log tahap ini.",
        ],
    )


def write_checkpoint(production: Path, number: int, name: str,
                     start_stage: str, finished: str, wait: float,
                     decision: str, note: str = "") -> Path:
    """Tulis 06-output/.checkpoint-N.json (atomik)."""
    data = {
        "stage": number,
        "name": name,
        "started_at": start_stage,
        "finished_at": finished,
        "wait_seconds": round(wait, 1),
        "decision": decision,
        "note": note,
    }
    path = production / "06-output" / f".checkpoint-{number}.json"
    write_json_atomic(path, data)
    return path


def wait_at_checkpoint(number: int, name: str, production: Path,
                      recording: "Recording", stage_start: str,
                      input_fn=input, cetak=print) -> None:
    """Cetak checklist gate, tunggu keputusan manusia, tulis checkpoint."""
    gate = gate_for_stage(number)
    origin = "CHECKPOINTS.md" if (production / "CHECKPOINTS.md").exists() \
        else "checklist bawaan"

    cetak("")
    cetak("─" * 64)
    label_gate = f"Gate {gate}" if gate is not None else f"tahap {number}"
    cetak(f"  TITIK PERIKSA — {label_gate} setelah tahap {number}: {name}")
    cetak(f"  Checklist: {origin}")
    cetak("─" * 64)

    daftar = read_gate_checklist(production, number) or default_checklist(number)
    for line in daftar:
        cetak(f"  {line}")
    cetak("")
    cetak("  AI tidak bisa mendengar/menonton. Keputusan ada di manusia.")

    start_wait = time.monotonic()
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
            decision = "lanjut"
            break
        if jawab in ("n", "no", "tidak", "q", "quit", "batal"):
            decision = "batal"
            break
        cetak("  ⚠️  Jawaban tidak dikenal. Ketik Enter/y, atau n/q untuk batal.")

    wait = time.monotonic() - start_wait
    path = write_checkpoint(
        production, number, name, stage_start, now_iso(), wait, decision,
    )
    recording.add_checkpoint(number, wait, decision)

    cetak("")
    if decision == "lanjut":
        cetak(f"  ✅ Lanjut (menunggu {wait:.1f} detik).")
        cetak(f"  → Checkpoint: {path.name}")
        return

    cetak(f"  ❌ Dibatalkan di titik periksa setelah tahap {number}.")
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


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)[:80].strip("-")
    if not slug:
        sys.exit(f"ERROR: nama produksi tidak menghasilkan slug: {name!r}")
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
    version = last_version(production)

    final = (out / "film-final.mp4").is_file()
    status = "✅ final" if final else "...  draft"

    daftar = []
    if final:
        daftar.append("final")
    if version:
        if (out / f"{slug}-v{version}.mp4").is_file():
            daftar.append(f"v{version}")
        if (out / f"{slug}-v{version}-phone.mp4").is_file():
            daftar.append("phone")
        if (out / f"{slug}-v{version}-nomusic.mp4").is_file():
            daftar.append("nomusic")
    if (out / "cover.jpg").is_file():
        daftar.append("cover")
    if (out / "caption.txt").is_file():
        daftar.append("caption")
    if not daftar:
        daftar.append("belum ada output")

    label = f"v{version}" if version else "-"
    return status, label, ", ".join(daftar)


def create_production(name: str) -> Path:
    slug = slugify(name)
    target_2 = PRODUCTIONS / slug

    if target_2.exists():
        sys.exit(f"ERROR: {target_2} sudah ada. Pilih nama lain.")
    if not TEMPLATE.is_dir():
        sys.exit(f"ERROR: template tidak ada di {TEMPLATE}")

    PRODUCTIONS.mkdir(exist_ok=True)
    # README template menjelaskan folder template, bukan produksi baru.
    shutil.copytree(
        TEMPLATE, target_2,
        ignore=shutil.ignore_patterns("README.md"),
    )

    # narration.txt.example → narration.txt, facts.md.example → facts.md, dst.
    # music.json.example sengaja TETAP contoh: kalau di-rename, setiap
    # produksi baru langsung "punya musik" dengan aset yang tidak ada.
    for file in sorted(target_2.rglob("*.example")):
        if file.name == "music.json.example":
            continue
        file.rename(file.with_name(file.name[:-len(".example")]))

    # NAME di template masih "judul-produksi". Ganti hanya baris itu supaya
    # label film sama dengan slug; nilai job.env lain tidak boleh berubah.
    job_env = target_2 / "job.env"
    if job_env.exists():
        line = job_env.read_text(encoding="utf-8").splitlines(keepends=True)
        for i, b in enumerate(line):
            if b.strip() == "NAME=judul-produksi":
                end = b[len(b.rstrip("\r\n")):]
                line[i] = f"NAME={slug}{end}"
                break
        job_env.write_text("".join(line), encoding="utf-8")

    print(f"✅ Produksi dibuat: {target_2.relative_to(ROOT)}")
    print("")
    print("Isi dulu file sumbernya:")
    print(f"  {target_2.relative_to(ROOT)}/01-research/narration.txt")
    print(f"  {target_2.relative_to(ROOT)}/01-research/facts.md")
    print(f"  {target_2.relative_to(ROOT)}/01-research/caption.txt")
    print(f"  {target_2.relative_to(ROOT)}/01-research/models.json")
    print("")
    print("Tambahkan model 3D open source (opsional, tapi utamakan):")
    print(f"  python scripts/model_kit.py -p {target_2.relative_to(ROOT)} "
          "tambah-polyhaven <slug> --id <id>")
    print("")
    print("Audio: tanpa musik, SFX default aktif (tick label + thump "
          "punchline).")
    print("Ubah cue di 05-overlay/music.json; SFX_DEFAULT=0 mencegah "
          "pembuatan otomatis.")
    print("")
    print("Lalu jalankan:")
    print(f"  python run.py --production {slug}")
    return target_2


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
    target = args.production or args.slug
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
        source = TEMPLATE / "05-overlay" / rel
        target_2 = overlay / rel
        if not target_2.exists() and source.exists():
            target_2.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target_2)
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
        old_stage: dict[int, dict] = {}
        old_checkpoint: dict[int, dict] = {}
        try:
            old = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            old = {}
        for item in old.get("stages", []):
            if isinstance(item, dict) and isinstance(item.get("stage"), int):
                old_stage[item["stage"]] = item
        for item in old.get("checkpoints", []):
            if isinstance(item, dict) and isinstance(item.get("stage"), int):
                old_checkpoint[item["stage"]] = item
        self.stages: list[dict] = [old_stage[k] for k in sorted(old_stage)]
        self.checkpoints: list[dict] = [
            old_checkpoint[k] for k in sorted(old_checkpoint)
        ]

    def add_stage(self, number: int, name: str, command: list[str],
                     start: str, finished: str, seconds: float,
                     status: str = "selesai") -> dict:
        note = {
            "stage": number,
            "name": name,
            "seconds": round(seconds, 2),
            "command": shlex.join(command),
            "started_at": start,
            "finished_at": finished,
            "status": status,
        }
        self.stages = [s for s in self.stages if s.get("stage") != number]
        self.stages.append(note)
        self.stages.sort(key=lambda s: s.get("stage", 0))
        self.write()
        return note

    def add_checkpoint(self, number: int, wait: float,
                          decision: str) -> None:
        self.checkpoints = [
            c for c in self.checkpoints if c.get("stage") != number
        ]
        self.checkpoints.append({
            "stage": number,
            "wait_seconds": round(wait, 1),
            "decision": decision,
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


def run(number: int, name: str, cmd: list[str], cwd: Path,
             env: dict[str, str], recording: Recording) -> dict:
    print("")
    print("=" * 64)
    print(f"  TAHAP {number}: {name}")
    print("=" * 64)

    start_iso = now_iso()
    start = time.monotonic()
    result = subprocess.run(cmd, cwd=cwd, env=env)
    duration = time.monotonic() - start
    finished_iso = now_iso()

    status = "selesai" if result.returncode == 0 else "gagal"
    note = recording.add_stage(
        number, name, cmd, start_iso, finished_iso, duration, status=status,
    )

    if result.returncode != 0:
        print("")
        print(f"❌ GAGAL di tahap: {name}")
        print(f"   Command: {' '.join(cmd)}")
        sys.exit(result.returncode)

    print(f"✅ {name} — {duration:.1f} detik")
    return note


def check_production_brand(production: Path) -> None:
    """Hentikan produksi kalau ada kata brand terlarang di konten."""
    finding = check_brand(production)
    if not finding:
        print("→ Brand guard: bersih")
        return
    print("❌ Kata brand terlarang ditemukan:")
    for item in finding:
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


def check_prerequisites(production: Path, order: list[int],
                  skip_tts: bool,
                  scene_rel: str = "02-blender/scene.py",
                  overlay_rel: str = "05-overlay/build.py") -> None:
    """Pastikan file input & tool yang dibutuhkan tahap terpilih tersedia."""
    narration = production / "01-research" / "narration.txt"
    narasi = production / "04-audio" / "narration.wav"
    narration_clean = production / "04-audio" / "narration-clean.wav"
    words_json = production / "04-audio" / "words.json"
    scene_blend = production / "02-blender" / "scene.blend"
    plate_mp4 = production / "05-overlay" / "assets" / "plate.mp4"
    index_html = production / "05-overlay" / "index.html"
    film_silent = production / "06-output" / "film-silent.mp4"
    film_final = production / "06-output" / "film-final.mp4"

    problem = []
    warning = []

    def butuh(number: int) -> bool:
        return number in order

    if butuh(2):
        if skip_tts:
            if not narration_clean.exists() and not narasi.exists():
                problem.append(
                    "  - --skip-tts butuh 04-audio/narration-clean.wav "
                    "(atau narration.wav)"
                )
        elif not narration.exists():
            problem.append(f"  - {narration} (naskah 150-158 kata)")

    if butuh(3):
        if not shutil.which("blender"):
            problem.append("  - blender tidak ada di PATH")
        if not (production / scene_rel).is_file():
            problem.append(
                f"  - {production / scene_rel} (scene per produksi wajib ada)"
            )
        if not words_json.exists() and not narration_clean.exists():
            warning.append(
                "  - Narasi belum ada: durasi plat memakai TARGET_DUR dari "
                "job.env, bukan durasi narasi.\n"
                "    Jalankan tahap 2 dulu supaya durasi ikut narasi."
            )

    if butuh(4):
        if not shutil.which("blender"):
            problem.append("  - blender tidak ada di PATH")
        if not scene_blend.exists() and not butuh(3):
            problem.append(
                f"  - {scene_blend} (jalankan tahap 3 / "
                f"blender -b --python {scene_rel}, dari folder produksi)"
            )

    if butuh(6):
        if not (production / overlay_rel).is_file():
            problem.append(
                f"  - {production / overlay_rel} (build overlay wajib ada)"
            )
        if not butuh(2) and not words_json.exists():
            problem.append(f"  - {words_json} (jalankan tahap 2)")
        if not narration.exists():
            problem.append(f"  - {narration}")

    if butuh(7):
        if not index_html.exists() and not butuh(6):
            problem.append(f"  - {index_html} (jalankan tahap 6)")
        if not plate_mp4.exists() and not butuh(5):
            problem.append(f"  - {plate_mp4} (jalankan tahap 4–5)")
        if not shutil.which("hyperframes") and not shutil.which("npx"):
            problem.append("  - hyperframes / npx tidak ada di PATH")
        if not (production / "05-overlay" / "hyperframes.json").exists():
            problem.append("  - 05-overlay/hyperframes.json tidak ada")

    if butuh(8) and not butuh(7) \
            and not film_silent.exists() and not film_final.exists():
        problem.append(
            f"  - {film_silent} (jalankan tahap 7 / render HyperFrames)"
        )

    if shutil.which("ffmpeg") is None and any(butuh(n) for n in (2, 5, 7, 8)):
        problem.append("  - ffmpeg tidak ada di PATH")

    for message in warning:
        print(f"⚠️  {message}")

    if problem:
        print("❌ Prasyarat belum lengkap:")
        print("\n".join(problem))
        print("")
        print("Lihat TUTORIAL.md bagian 2 (Prasyarat & instalasi).")
        sys.exit(1)


def run_check_narration(production: Path, py: str) -> None:
    """Gate 0: lint naskah sebelum TTS. Gagal = hentikan pipeline."""
    script = SCRIPTS / "check_narration.py"
    if not script.exists():
        print("⚠️  scripts/check_narration.py tidak ada; Gate 0 dilewati.")
        return

    cmd = [py, str(script), "--production", str(production)]

    print("")
    print("=" * 64)
    print("  GATE 0: cek naskah (sebelum TTS)")
    print("=" * 64)

    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode != 0:
        print("")
        print("❌ Gate 0 gagal: naskah belum lolos lint.")
        print("   Fix the narration, or use --skip-check-narration.")
        sys.exit(result.returncode)


def check_production_storyboard(production: Path, py: str) -> None:
    """Gate 0: rencana adegan wajib ada, detail, SID cocok, objek hook kembali.

    `storyboard.md` hilang = FAIL (bukan dilewati diam-diam): tanpa rencana,
    tidak ada dasar untuk menilai loop visual di Gate 2/4.
    """
    script = SCRIPTS / "check_storyboard.py"
    storyboard = production / "01-research" / "storyboard.md"

    if not script.exists():
        print("⚠️  scripts/check_storyboard.py tidak ada; cek adegan dilewati "
              "(alat repo hilang).")
        return

    print("")
    print("=" * 64)
    print("  GATE 0: cek rencana adegan (sebelum TTS)")
    print("=" * 64)

    if not storyboard.exists():
        print("❌ 01-research/storyboard.md tidak ada: rencana adegan wajib.")
        print("   Salin template/01-research/storyboard.md.example, isi satu baris "
              "per beat,")
        print("   dengan detail benda, gerakan, ilustrasi, bagian yang "
              "bergerak,")
        print("   kamera, dan objek sekitar.")
        print("   Lalu jalankan scripts/check_storyboard.py --strict.")
        sys.exit(1)

    result = subprocess.run(
        [py, str(script), "--production", str(production), "--strict"],
        cwd=ROOT,
    )
    if result.returncode != 0:
        print("❌ cek_adegan gagal: perbaiki rencana adegan, "
              "or use --skip-check-storyboard.")
        sys.exit(result.returncode)


def check_qa_frames(production: Path, py: str) -> None:
    """QA frame sebelum encode: tolak suspect dan plate campuran."""
    plate = production / "03-plate"
    if not plate.is_dir() or not any(plate.glob("f_*.png")):
        print("⚠️  03-plate kosong; QA frame dilewati.")
        return

    script = SCRIPTS / "qa_frames.py"
    if not script.exists():
        print("⚠️  scripts/qa_frames.py tidak ada; QA frame dilewati.")
        return

    print("")
    print("=" * 64)
    print("  QA FRAME: scan sebelum encode")
    print("=" * 64)

    result = subprocess.run(
        [py, str(script), "--production", str(production)], cwd=ROOT
    )
    if result.returncode != 0:
        print("❌ qa_frames gagal dijalankan.")
        sys.exit(result.returncode)

    script_seam = SCRIPTS / "check_loop.py"
    if script_seam.exists():
        print("")
        print("=" * 64)
        print("  CEK SEAM: frame 1 vs guard N+1")
        print("=" * 64)
        result = subprocess.run(
            [py, str(script_seam), "--production", str(production)],
            cwd=ROOT,
        )
        if result.returncode != 0:
            print("❌ cek seam gagal: guard N+1 tidak identik dengan frame 1 "
                  "atau tidak ada. Perbaiki scene, jangan encode.")
            sys.exit(result.returncode)
    else:
        print("⚠️  scripts/check_loop.py tidak ada; cek seam dilewati.")

    report = production / "06-output" / "qa" / "scan.json"
    try:
        data = json.loads(report.read_text(encoding="utf-8"))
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
              f"Lihat {report.relative_to(ROOT)}")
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
              f"near-black): lihat {report.relative_to(ROOT)}")
        diff = [item for item in data.get("suspects", [])
                if item.get("severity") == "advisory"]
        for item in diff[:5]:
            print(f"   - {item.get('frame')} (skor {item.get('score')})")
        if len(diff) > 5:
            print(f"   … {len(diff) - 5} lagi tidak ditampilkan")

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
    script = SCRIPTS / "check_labels.py"

    if not script.exists():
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

    result = subprocess.run(
        [py, str(script), "--production", str(production), "--strict"],
        cwd=ROOT,
    )
    if result.returncode != 0:
        print("❌ cek_label gagal: perbaiki labels.json/anchor, "
              "or use --skip-check-labels.")
        sys.exit(result.returncode)


def check_qa_scene(production: Path, py: str, strict: bool) -> None:
    """Gate 2: QA scene + preview ladder setelah tahap 3."""
    script = SCRIPTS / "qa_scene.py"
    if not script.exists():
        print("⚠️  scripts/qa_scene.py tidak ada; Gate 2 dilewati.")
        return

    cmd = [py, str(script), "--production", str(production)]
    if strict:
        cmd.append("--strict")

    print("")
    print("=" * 64)
    print("  GATE 2: QA scene + preview (sebelum render mahal)")
    print("=" * 64)

    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode == 2:
        print("⚠️  QA scene tidak tersedia (blender gagal/tidak ada). "
              "Gate 2 harus diperiksa manusia; jangan anggap lulus.")
        return
    if result.returncode != 0:
        print("❌ Gate 2 gagal: defect scene kritis. "
              "Perbaiki scene, atau pakai --skip-qa-scene.")
        sys.exit(result.returncode)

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
        "slug", nargs="?", metavar="SLUG",
        help="production slug (e.g. video-baru)",
    )
    parser.add_argument(
        "-p", "--production", dest="production", metavar="SLUG",
        help="sama dengan argumen posisional SLUG",
    )
    parser.add_argument(
        "--new", metavar="TITLE",
        help="create a new production/<slug> from the template, then exit",
    )
    parser.add_argument(
        "--list", action="store_true",
        help="list productions",
    )
    parser.add_argument("--from", dest="start", type=int, default=2,
                        choices=range(1, 9), metavar="N",
                        help="start from stage N (default: 2)")
    parser.add_argument("--only", type=int, default=None,
                        choices=range(2, 9), metavar="N",
                        help="run only stage N")
    parser.add_argument("--skip-tts", action="store_true",
                        help="skip TTS (narration already exists), still realign")
    parser.add_argument(
        "--skip-check-narration", action="store_true",
        help="skip Gate 0 (narration lint) before stage 2",
    )
    parser.add_argument(
        "--skip-check-storyboard", action="store_true",
        help="skip Gate 0 (storyboard check) before stage 2",
    )
    parser.add_argument(
        "--skip-qa", action="store_true",
        help="skip frame QA before encoding (stage 5)",
    )
    parser.add_argument(
        "--skip-check-labels", action="store_true",
        help="skip the labels.json check before the overlay build (stage 6)",
    )
    parser.add_argument(
        "--skip-qa-scene", action="store_true",
        help="skip scene QA + preview after stage 3 (Gate 2)",
    )
    parser.add_argument(
        "--strict-qa-scene", action="store_true",
        help="treat a scene QA warning as a failure",
    )
    parser.add_argument(
        "--range", dest="frame_range", metavar="A-B", default=None,
        help="render only the frame range A-B (used with --only 4)",
    )
    parser.add_argument(
        "--pause", dest="pause", metavar="N,N,...", default=None,
        help="stop at the checkpoint after stage N "
             "(e.g. 2,3,6,8; all = every stage 2-8; none = no pause). "
             "Default: 2,3,6,8 kalau stdin TTY, none kalau bukan TTY",
    )
    parser.add_argument(
        "-y", "--yes", action="store_true",
        help="skip all checkpoints (non-interactive mode)",
    )
    parser.add_argument("--tts-engine", default="edge",
                        choices=["edge", "google", "piper", "openrouter"])
    parser.add_argument("--openrouter-model",
                        default="heygen/heygen-voice-1-turbo",
                        help="OpenRouter model (default: HeyGen free)")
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
                status, version, output = summarize_output(p)
                print(f"  {status}  {version:<4} {p.name}")
                print(f"           output: {output}")
        return

    if args.new:
        create_production(args.new)
        return

    use_venv()

    list_pause = resolve_pause_stages(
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
        order = [args.only]
    else:
        order = list(range(max(2, args.start), 9))

    if list_pause:
        tidak_jalan = sorted(list_pause - set(order))
        if tidak_jalan:
            print(
                "⚠️  --pause diabaikan untuk tahap yang tidak dijalankan: "
                f"{', '.join(map(str, tidak_jalan))}"
            )

    if args.frame_range and args.only != 4:
        print("⚠️  --range hanya dipakai dengan --only 4; diabaikan.")
        args.frame_range = None

    recording = Recording(production, slug)

    try:
        ensure_overlay_assets(production)
        check_prerequisites(production, order, args.skip_tts,
                      scene_rel=scene_rel, overlay_rel=overlay_rel)
        if str(cfg.get("BRAND_GUARD", "1")) == "1":
            check_production_brand(production)

        py = str(VENV_PY) if VENV_PY.exists() else sys.executable

        if 2 in order:
            if not args.skip_check_narration:
                run_check_narration(production, py)
            if not args.skip_check_storyboard:
                check_production_storyboard(production, py)

        if 3 in order:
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

        stage = {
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

        if args.frame_range:
            stage[4][1].extend(["--range", args.frame_range])

        (production / "02-blender").mkdir(exist_ok=True)

        env = os.environ.copy()
        env["MGP_PRODUCTION"] = str(production)
        # Teruskan angka job.env yang sudah digabung ke script tahap. Script
        # yang membaca environment (mis. FPS di 03_encode_plate.sh) ikut
        # konsisten tanpa perlu sumber angka kedua.
        for key in ORDER_JOBCFG:
            env[key] = str(cfg[key])

        print(f"→ Produksi: {slug}")
        origin_cfg = "job.env" if (production / "job.env").exists() else "default"
        origin_dur = "" if cfg["words"] else " (TARGET_DUR, words.json belum ada)"
        print(f"→ Konfigurasi: {origin_cfg} (FPS {cfg['FPS']}, "
              f"DUR {cfg['DUR']:.2f}s{origin_dur}, {cfg['FRAMES']} frame video "
              f"+ guard = {cfg['RENDER_FRAMES']} render)")
        print(f"→ Menjalankan tahap: {', '.join(map(str, order))}")
        if list_pause:
            active = sorted(list_pause & set(order))
            if active:
                print(
                    "→ Titik periksa setelah tahap: "
                    f"{', '.join(map(str, active))}"
                )
            else:
                print("→ Tidak ada titik periksa di urutan ini.")
        else:
            print("→ Titik periksa: tidak aktif")

        for number in order:
            # Preview HyperFrames (tahap 6) membaca music.json saat build;
            # buat cue default sebelum build kalau --only 6 melewati tahap 2.
            if number == 6:
                prepare_default_sfx(production, cfg)
            if number == 5 and not args.skip_qa:
                check_qa_frames(production, py)
            if number == 6 and not args.skip_check_labels:
                check_overlay_labels(production, py)
            name, cmd = stage[number]
            cwd = production / "05-overlay" if number == 7 else production
            note = run(number, name, cmd, cwd=cwd, env=env,
                               recording=recording)
            if number == 2:
                prepare_default_sfx(production, cfg)
            if number == 3 and not args.skip_qa_scene:
                check_qa_scene(production, py, args.strict_qa_scene)
            if number in list_pause:
                wait_at_checkpoint(
                    number, name, production, recording,
                    stage_start=note["started_at"],
                )

        film_final = production / "06-output" / "film-final.mp4"
        film_silent = production / "06-output" / "film-silent.mp4"
        cover = production / "06-output" / "cover.jpg"

        print("")
        print("=" * 64)
        print("  SELESAI")
        print("=" * 64)
        if 8 in order and film_final.exists():
            print(f"  Film: {film_final.relative_to(ROOT)}  (dengan audio)")
        elif 7 in order and film_silent.exists():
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
        recording.finished()
        recording.write()
        try:
            label_time = recording.path.relative_to(ROOT)
        except ValueError:
            label_time = recording.path
        print("")
        print(f"→ Waktu mesin/manusia: {label_time}")


if __name__ == "__main__":
    main()

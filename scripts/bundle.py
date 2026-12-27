"""Build only from tracked HEAD paths. Repeating on the same toolchain is byte-stable."""
from hashlib import sha256
from pathlib import Path
import subprocess
import tarfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ["rescue", "web", "fixtures", "scripts", "tests", "requirements.txt", "LICENSE"]
SOURCE = RUNTIME + ["docs", "README.md", ".gitignore", ".gitattributes",
                    "REMEDIATION-REPORT.md", "FINDINGS-RESOLUTION.json", "TEST-REPORT.md",
                    "LIVE-VALIDATION-CHECKLIST.md"]


def main():
    out = ROOT / "data/release"
    out.mkdir(parents=True, exist_ok=True)
    lines = []
    for suffix, paths in [("tar.gz", RUNTIME), ("zip", SOURCE)]:
        target = out / ("return-rescue." + suffix)
        subprocess.run(["git", "archive", "--format=" + suffix, "-o", str(target), "HEAD",
                        *paths], cwd=ROOT, check=True)
        if suffix == "zip":
            with ZipFile(target) as z:
                names = z.namelist()
        else:
            with tarfile.open(target) as tar:
                names = tar.getnames()
                for f in tar.getmembers():
                    if f.name.endswith(".sh") and b"\r" in tar.extractfile(f).read():
                        raise ValueError("Script has CRLF")
        if any(n.startswith(("data/", ".tmp/", ".venv/")) or
               n.endswith((".sqlite", ".local.json", ".env")) for n in names):
            raise ValueError("Unexpected local artifact")
        lines.append(f"{sha256(target.read_bytes()).hexdigest()}  {target.name}")
    (out / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")
    print(*lines, sep="\n")


if __name__ == "__main__":
    main()

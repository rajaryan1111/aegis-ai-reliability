"""Fetch six verified archive members using bounded HTTP ranges and curl."""

import argparse
import hashlib
import io
import json
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path


class ArchiveRangeReader(io.RawIOBase):
    """A seekable HTTP reader for Python's ZIP central-directory parser."""

    def __init__(self, url):
        self.url = url
        self.size = self.position = self.transferred = 0
        self.fetch(0, 0)

    def fetch(self, first, last):
        length = last - first + 1
        if self.transferred + length > 9_000_000:
            raise ValueError("Compressed-byte budget exceeded")
        with tempfile.NamedTemporaryFile() as headers:
            result = subprocess.run(
                [
                    "curl",
                    "--fail",
                    "--silent",
                    "--show-error",
                    "--location",
                    "--retry",
                    "2",
                    "--max-time",
                    "35",
                    "--range",
                    f"{first}-{last}",
                    "--max-filesize",
                    str(length),
                    "--dump-header",
                    headers.name,
                    self.url + f"?download=1&range={first}-{last}",
                ],
                check=True,
                capture_output=True,
            )
            received = re.findall(
                rb"(?im)^content-range:\s*bytes (\d+)-(\d+)/(\d+)", headers.read()
            )
        if not received or tuple(map(int, received[-1][:2])) != (first, last):
            raise OSError("Server did not return the requested byte range")
        size = int(received[-1][2])
        if len(result.stdout) != length or (self.size and size != self.size):
            raise OSError("Source size changed or range was truncated")
        self.transferred += length
        self.size = size
        return result.stdout

    def tell(self):
        return self.position

    def seek(self, offset, whence=0):
        self.position = (0, self.position, self.size)[whence] + offset
        return self.position

    def seekable(self):
        return True

    def read(self, size=-1):
        end = self.size if size < 0 else min(self.size, self.position + size)
        if end <= self.position:
            return b""
        data = self.fetch(self.position, end - 1)
        self.position = end
        return data


def fetch(output):
    manifest = json.loads(Path(__file__).with_name("manifest.json").read_text())
    for sample in manifest["samples"]:
        members = sample["members"]
        reader = ArchiveRangeReader(members[0]["archive"])
        with zipfile.ZipFile(reader) as archive:
            for member in members:
                info = archive.getinfo(member["member"])
                if (info.file_size, info.compress_size) != (
                    member["extracted"],
                    member["compressed"],
                ):
                    raise ValueError("Archive metadata changed")
                raw = archive.read(info)  # Also validates ZIP CRC-32.
                if hashlib.sha256(raw).hexdigest() != member["sha256"]:
                    raise ValueError("Member SHA-256 mismatch")
                path = output / member["member"]
                path.parent.mkdir(parents=True, exist_ok=True)
                if path.exists() and path.read_bytes() != raw:
                    raise FileExistsError(path)
                path.write_bytes(raw)
        print(
            f"{sample['case']} verified, {reader.transferred} compressed/network bytes"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_root", type=Path)
    fetch(parser.parse_args().data_root)

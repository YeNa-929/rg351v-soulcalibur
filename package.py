"""Build the installation ZIP from the committed release tree."""
import hashlib
from pathlib import Path
import subprocess
import zipfile
import sys

output = Path(sys.argv[1] if len(sys.argv)>1 else ".")
output.mkdir(parents=True, exist_ok=True)
target = output / "RG351V-PilasTube-v1.0.6.zip"
tools = {
    "yt-dlp": "13bfe554bc33a4c476a57f95484ddc3003a67d57381002ce2193005b84cbb81a",
    "ffmpeg-linux-arm64": "6bb182d0d75d23028db82e9e4f723ca69b853d055698486e6984ddb2c06fb8ce",
    "qjs": "2c005c7171424a598d31c53c8dc4a0ae2e4958eb6fbb37908c885a307c78187c",
}
files = subprocess.check_output(["git","ls-tree","-r","--name-only","HEAD","pilastube","ROSA TUBE.sh","README.md","LICENSE"]).decode().splitlines()
with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
    for name in files:
        if name == "pilastube/rosa.png":
            continue  # source art stays in git
        path = Path(name)
        if path.suffix in (".json",".pyc") or ".thumb_cache" in name or path.name in ("device.txt","u_preferences.txt"):
            raise ValueError(name)
        content = subprocess.check_output(["git","show","HEAD:"+name])
        if name in ("README.md","LICENSE"):
            name = "pilastube/" + name
        entry = zipfile.ZipInfo(name,(2026,12,16,0,0,0))
        entry.create_system = 3
        entry.external_attr = (0o100755 if path.name in tools or name.endswith(".sh") else 0o100644) << 16
        z.writestr(entry, content, compress_type=zipfile.ZIP_DEFLATED)
with zipfile.ZipFile(target) as z:
    assert z.testzip() is None
    assert [n for n in z.namelist() if n.endswith(".sh")] == ["ROSA TUBE.sh"]
    assert (z.getinfo("ROSA TUBE.sh").external_attr >> 16) & 0o111
    for name,digest in tools.items():
        b=z.read("pilastube/"+name)
        assert b[:5]==b"\x7fELF\x02" and b[18:20]==bytes([183,0])
        assert hashlib.sha256(b).hexdigest()==digest
    assert b"\r" not in z.read("ROSA TUBE.sh")
    assert b"ROSA " in z.read("pilastube/ui.py")
    assert len(z.read("pilastube/rosa.bgra")) == 38*38*4
    print(len(z.namelist()),"files verified")
checksum = hashlib.sha256(target.read_bytes()).hexdigest()
(target.parent/(target.name+".sha256")).write_bytes((checksum+"  "+target.name+"\n").encode())
print(checksum)

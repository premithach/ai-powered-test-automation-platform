"""Fetch the local Apache-2.0 MiniLM tokenizer and quantized ONNX weights."""
from pathlib import Path
import hashlib
import json
import urllib.request

base = "https://huggingface.co/"
repo = "Xenova/all-MiniLM-L6-v2"
directory = Path(__file__).parent / "data" / "minilm"


def main():
    with urllib.request.urlopen(base+"api/models/"+repo+"/revision/751bff37182d3f1213fa05d7196b954e230abad9?blobs=true", timeout=30) as response:
        metadata = json.load(response)
    directory.mkdir(parents=True, exist_ok=True)
    for name in ["tokenizer.json", "onnx/model_quantized.onnx", "README.md"]:
        record = next(item for item in metadata["siblings"] if item["rfilename"] == name)
        with urllib.request.urlopen(base+repo+"/resolve/"+metadata["sha"]+"/"+name, timeout=90) as response:
            data = response.read(40_000_000)
        if len(data) != record["size"]:
            raise ValueError("Invalid download length")
        if "lfs" in record:
            if hashlib.sha256(data).hexdigest() != record["lfs"]["sha256"]:
                raise ValueError("Invalid model checksum")
        elif hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest() != record["blobId"]:
            raise ValueError("Invalid file checksum")
        (directory / Path(name).name).write_bytes(data)
        print("Verified", name, metadata["sha"])


if __name__ == "__main__":
    main()

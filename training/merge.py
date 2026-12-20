"""Scalić adapter q/v z wagami bazowymi po kawałku, bez ładowania 9 GB do RAM."""
import argparse
import json
from pathlib import Path
from shutil import copy2

import torch
from huggingface_hub import snapshot_download
from safetensors import safe_open
from safetensors.torch import load_file, save_file

from training.train import MODEL, ARTIFACTS


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="pilot")
    args = parser.parse_args()
    if not args.name.isidentifier():
        parser.error("Niepoprawna nazwa treningu.")
    run = ARTIFACTS / args.name
    adapter = run / "adapter"
    destination = run / "merged"
    if destination.exists():
        raise FileExistsError(destination)
    settings = json.loads((adapter / "adapter_config.json").read_text(encoding="utf-8"))
    if (settings.get("base_model_name_or_path") != MODEL or settings.get("use_rslora") or
            settings.get("use_dora") or settings.get("bias") != "none" or
            settings.get("rank_pattern") or settings.get("alpha_pattern")):
        raise ValueError("Nieobsługiwany adapter; należy użyć adaptera z training.train.")
    weights = load_file(adapter / "adapter_model.safetensors")
    prefix = "base_model.model."
    suffix = ".lora_A.weight"
    changes = {key[len(prefix):-len(suffix)] + ".weight": key[:-len(suffix)]
               for key in weights if key.startswith(prefix) and key.endswith(suffix)}
    if not changes or len(weights) != 2 * len(changes):
        raise ValueError("Niekompletny adapter LoRA.")
    scale = settings["lora_alpha"] / settings["r"]
    source = Path(snapshot_download(MODEL, allow_patterns=["*.json", "*.safetensors", "*.model", "*.txt"]))
    destination.mkdir()
    for path in source.iterdir():
        if path.is_file() and path.suffix in {".json", ".model", ".txt"} and path.name != "model.safetensors.index.json":
            copy2(path, destination / path.name)
    index, shard, size, total = {}, {}, 0, 0
    applied = set()

    def flush():
        nonlocal size
        if not shard:
            return
        filename = f"model-{len(set(index.values())) + 1:05d}.safetensors"
        save_file(shard, destination / filename, metadata={"format": "pt"})
        index.update({key: filename for key in shard})
        shard.clear()
        size = 0

    for path in sorted(source.glob("model*.safetensors")):
        with safe_open(path, framework="pt", device="cpu") as original:
            for key in original.keys():
                tensor = original.get_tensor(key)
                if key in changes:
                    stem = changes[key]
                    delta = weights[stem + ".lora_B.weight"].float() @ weights[stem + suffix].float()
                    if delta.shape != tensor.shape:
                        raise ValueError(f"Nieprawidłowy wymiar adaptera: {key}")
                    tensor = (tensor.float() + scale * delta).to(tensor.dtype)
                    applied.add(key)
                bytes_count = tensor.numel() * tensor.element_size()
                if size + bytes_count > 512 * 1024**2:
                    flush()
                shard[key] = tensor.contiguous().clone()
                size += bytes_count
                total += bytes_count
    flush()
    if applied != set(changes):
        raise ValueError("Nie wszystkie wagi adaptera pasują do modelu bazowego.")
    (destination / "model.safetensors.index.json").write_text(json.dumps({"metadata": {"total_size": total}, "weight_map": index}, indent=2), encoding="utf-8")
    modelfile = Path(__file__).with_name("Modelfile.base").read_text(encoding="utf-8")
    (run / "Modelfile.gguf").write_text("FROM ./bielik-patient-q4_k_m.gguf\n" + modelfile.split("\n", 1)[1], encoding="utf-8")
    print(f"Scalono {len(applied)} macierzy. Model: {destination}")


if __name__ == "__main__":
    main()

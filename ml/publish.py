"""Copy a trained model into models/ where the web app looks for it.

Writes models/fishid.onnx and models/fishid_labels.json (class list, normalisation, temperature,
the confidence needed to name one species, and the inference variant chosen by ml.improve if it ran).
models/ is not in git; upload the two files to the server (see docs/DEPLOY.md).

Run: python -m ml.publish
"""
from __future__ import annotations

import json
import shutil

from ml.train import DATA, RESULTS
from pipeline.common import ROOT

OUT = ROOT / "models"


def main() -> None:
    labels = json.loads((RESULTS / "labels.json").read_text(encoding="utf-8"))
    run = DATA / "runs" / labels.get("tag", labels["arch"])
    OUT.mkdir(exist_ok=True)
    shutil.copy2(run / "model.onnx", OUT / "fishid.onnx")
    inference = RESULTS / "inference.json"
    if inference.exists():
        chosen = json.loads(inference.read_text(encoding="utf-8")).get("chosen_config")
        if chosen:
            labels["inference"] = chosen
    (OUT / "fishid_labels.json").write_text(json.dumps(labels, indent=1), encoding="utf-8")
    mb = (OUT / "fishid.onnx").stat().st_size / 1e6
    print(f"published {labels.get('tag', labels['arch'])}: {len(labels['classes'])} species, {mb:.0f} MB, "
          f"answer threshold {labels.get('answer_threshold')}, inference {labels.get('inference', 'single view')}")


if __name__ == "__main__":
    main()

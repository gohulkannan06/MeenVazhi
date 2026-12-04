"""Copy a trained model into models/ where the web app looks for it.

Writes models/fishid.onnx and models/fishid_labels.json (class list, normalisation, temperature,
the confidence needed to name one species, and the inference variant chosen by ml.improve if it ran).
models/ is not in git; upload the two files to the server (see docs/DEPLOY.md).

Run: python -m ml.publish
"""
from __future__ import annotations

import json

import torch

from ml.train import DATA, RESULTS, build
from pipeline.common import ROOT

OUT = ROOT / "models"


def main() -> None:
    labels = json.loads((RESULTS / "labels.json").read_text(encoding="utf-8"))
    run = DATA / "runs" / labels.get("tag", labels["arch"])
    OUT.mkdir(exist_ok=True)
    # export again from the best checkpoint with any image size allowed: the app also looks at 1.2x-size views
    net, size = build(labels["arch"], len(labels["classes"]))
    net.load_state_dict(torch.load(run / "best.pt", weights_only=True))
    net.eval()
    torch.onnx.export(net, torch.zeros(1, 3, size, size), OUT / "fishid.onnx", input_names=["image"],
                      output_names=["logits"], dynamic_axes={"image": {0: "n", 2: "h", 3: "w"}, "logits": {0: "n"}},
                      opset_version=17, dynamo=False)
    import numpy as np
    import onnxruntime as ort
    sess = ort.InferenceSession(str(OUT / "fishid.onnx"), providers=["CPUExecutionProvider"])
    for side in (size, int(round(size * 1.2 / 4) * 4)):  # the model must agree with PyTorch at every size we use
        x = torch.randn(2, 3, side, side)
        with torch.no_grad():
            ref = net(x).numpy()
        diff = float(np.abs(sess.run(None, {"image": x.numpy()})[0] - ref).max())
        assert diff < 1e-3, f"ONNX differs from PyTorch at {side}px by {diff}"
        print(f"ONNX matches PyTorch at {side}px (max difference {diff:.1e})")
    inference = RESULTS / "inference.json"
    if inference.exists():
        chosen = json.loads(inference.read_text(encoding="utf-8")).get("chosen_config")
        if chosen:
            labels["inference"] = {k: v for k, v in chosen.items() if k != "answer_threshold"}
            labels["answer_threshold"] = chosen["answer_threshold"]  # measured for this recipe
    (OUT / "fishid_labels.json").write_text(json.dumps(labels, indent=1), encoding="utf-8")
    mb = (OUT / "fishid.onnx").stat().st_size / 1e6
    print(f"published {labels.get('tag', labels['arch'])}: {len(labels['classes'])} species, {mb:.0f} MB, "
          f"answer threshold {labels.get('answer_threshold')}, inference {labels.get('inference', 'single view')}")


if __name__ == "__main__":
    main()

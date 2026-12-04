"""Try cheap accuracy gains on an already trained model: look at each photo more than once.

Variants (flipped copy, larger input size) are compared on the validation set only. The winner is
then scored on the test set, next to the plain model, so the test set never influences the choice.

Output: ml/results/inference.json and a section appended to docs/MODEL_CARD.md
Run: python -m ml.improve          (after python -m ml.train)
"""
from __future__ import annotations

import json

import torch
from torch.utils.data import DataLoader
from torchvision import transforms as T

from ml.train import CARD, DATA, MEAN, RESULTS, STD, Photos, build, drop_duplicates, scores, split_of
from pipeline.common import read_csv

VARIANTS = {  # name: (input size multiplier(s), also use the mirrored photo)
    "single view": ([1.0], False),
    "with mirrored view": ([1.0], True),
    "larger input + mirrored": ([1.2], True),
    "two sizes + mirrored": ([1.0, 1.2], True),
}


def main() -> None:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    labels = json.loads((RESULTS / "labels.json").read_text(encoding="utf-8"))
    classes = read_csv(DATA / "classes.csv")
    index = {c["aphia_id"]: i for i, c in enumerate(classes)}
    rows = drop_duplicates(read_csv(DATA / "manifest.csv"))
    net, size = build(labels["arch"], len(classes))
    net.load_state_dict(torch.load(DATA / "runs" / labels.get("tag", labels["arch"]) / "best.pt", weights_only=True))
    net.to(device).eval()

    @torch.no_grad()
    def probabilities(part: str, mults: list[float], mirror: bool):
        total, ys = 0, None
        for m in mults:
            side = int(round(size * m / 4) * 4)
            tf = T.Compose([T.Resize((side, side)), T.ToTensor(), T.Normalize(MEAN, STD)])
            dl = DataLoader(Photos([r for r in rows if split_of(r["observer"]) == part], index, tf),
                            batch_size=24, num_workers=4)
            probs, ys = [], []
            for x, y in dl:
                x = x.to(device)
                with torch.autocast(device, enabled=device == "cuda"):
                    p = net(x).float().softmax(1)
                    if mirror:
                        p = (p + net(x.flip(-1)).float().softmax(1)) / 2
                probs.append(p.cpu())
                ys.append(y)
            total = total + torch.cat(probs) / len(mults)
            ys = torch.cat(ys)
        return total, ys

    val = {name: scores(*probabilities("val", *v)) for name, v in VARIANTS.items()}
    for name, s in val.items():
        print(f"val  {name:26s} top1 {s['top1']:.4f}  top5 {s['top5']:.4f}", flush=True)
    winner = max(val, key=lambda n: val[n]["top1"])
    test_plain = scores(*probabilities("test", *VARIANTS["single view"]))
    test_best = scores(*probabilities("test", *VARIANTS[winner]))
    print(f"chosen on validation: {winner}\ntest plain  top1 {test_plain['top1']:.4f}\n"
          f"test chosen top1 {test_best['top1']:.4f}  top5 {test_best['top5']:.4f}")

    (RESULTS / "inference.json").write_text(json.dumps(
        {"variants_on_validation": val, "chosen": winner,
         "chosen_config": {"mults": VARIANTS[winner][0], "mirror": VARIANTS[winner][1]}, "test_single_view": test_plain,
         "test_chosen": test_best}, indent=1), encoding="utf-8")
    card = CARD.read_text(encoding="utf-8").split("\n## Looking at each photo more than once")[0].rstrip()
    card += ("\n\n## Looking at each photo more than once\n\n"
             f"Chosen on validation photos: **{winner}**.\n\n"
             "| Test result | First answer | In first five |\n|---|---:|---:|\n"
             f"| Single view | {test_plain['top1']:.1%} | {test_plain['top5']:.1%} |\n"
             f"| {winner} | {test_best['top1']:.1%} | {test_best['top5']:.1%} |\n")
    CARD.write_text(card, encoding="utf-8")


if __name__ == "__main__":
    main()

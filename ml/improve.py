"""Try cheap accuracy gains on an already trained model: look at each photo more than once.

Variants (flipped copy, larger input size) are compared on the validation set only. The winner is
then scored on the test set, next to the plain model, so the test set never influences the choice.
The confidence needed before the app names a single species is also measured here, on validation,
for exactly the recipe the app will run (temperature-scaled softmax averaged over the views).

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
SECTION = "\n## Looking at each photo more than once"


def main() -> None:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    labels = json.loads((RESULTS / "labels.json").read_text(encoding="utf-8"))
    temperature = labels["temperature"]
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
                    # same recipe as app/services/photoid.py: temperature-scaled softmax, averaged over views
                    p = (net(x).float() / temperature).softmax(1)
                    if mirror:
                        p = (p + (net(x.flip(-1)).float() / temperature).softmax(1)) / 2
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
    test_probs, test_y = probabilities("test", *VARIANTS[winner])
    test_best = scores(test_probs, test_y)

    # confidence needed to name one species: the lowest value that is 95% right on VALIDATION photos
    vp, vy = probabilities("val", *VARIANTS[winner])
    vconf, vpred = vp.max(1)
    threshold = 0.99
    for t in range(30, 100):
        keep = vconf >= t / 100
        if keep.any() and (vpred[keep] == vy[keep]).float().mean() >= 0.95:
            threshold = t / 100
            break
    tconf, tpred = test_probs.max(1)
    keep = tconf >= threshold
    at_threshold = {"threshold": threshold, "answered": keep.float().mean().item(),
                    "accuracy": (tpred[keep] == test_y[keep]).float().mean().item() if keep.any() else None}
    print(f"chosen on validation: {winner}\ntest single view top1 {test_plain['top1']:.4f}\n"
          f"test chosen top1 {test_best['top1']:.4f}  top5 {test_best['top5']:.4f}\n"
          f"answer threshold {threshold:.2f}: test answered {at_threshold['answered']:.1%}, "
          f"accuracy on those {at_threshold['accuracy']:.1%}")

    (RESULTS / "inference.json").write_text(json.dumps(
        {"variants_on_validation": val, "chosen": winner,
         "chosen_config": {"mults": VARIANTS[winner][0], "mirror": VARIANTS[winner][1],
                           "answer_threshold": threshold},
         "test_single_view": test_plain, "test_chosen": test_best, "test_at_threshold": at_threshold},
        indent=1), encoding="utf-8")

    card = CARD.read_text(encoding="utf-8").split(SECTION)[0].rstrip()
    card += (f"\n{SECTION}\n\n"
             f"Chosen on validation photos: **{winner}**.\n\n"
             "| Test result | First answer | In first five |\n|---|---:|---:|\n"
             f"| Single view | {test_plain['top1']:.1%} | {test_plain['top5']:.1%} |\n"
             f"| {winner} | {test_best['top1']:.1%} | {test_best['top5']:.1%} |\n\n"
             f"With this recipe the app names one species only at confidence **{threshold:.0%}** or more "
             f"(the lowest level that was 95% right on validation photos). On test photos that is "
             f"{at_threshold['answered']:.0%} of photos, and {at_threshold['accuracy']:.1%} of those answers are "
             "correct. The rest get a list of candidates.\n")
    CARD.write_text(card, encoding="utf-8")


if __name__ == "__main__":
    main()

"""Fine-tune an ImageNet-pretrained network to identify fish species from a photo.

Split is by iNaturalist observer (about 70 / 15 / 15), so the test photos come from people whose
photos the model never saw. The epoch is chosen on validation accuracy; test is scored once.

Output (not in git): data/raw/mlfish/runs/<arch>/{best.pt, model.onnx}
Output (in git):     ml/results/labels.json, ml/results/metrics.json, docs/MODEL_CARD.md

Run: python -m ml.train            (needs: python -m ml.dataset, and torch with CUDA)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import time
from collections import Counter, defaultdict
from datetime import date

import torch
from PIL import Image
from torch.utils.data import DataLoader, Dataset
from torchvision import models, transforms as T
from torchvision.transforms import v2

from pipeline.common import RAW, ROOT, read_csv

DATA = RAW / "mlfish"
RESULTS = ROOT / "ml" / "results"
CARD = ROOT / "docs" / "MODEL_CARD.md"
MEAN, STD = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]
ARCHS = {
    "efficientnet_b2": (models.efficientnet_b2, models.EfficientNet_B2_Weights.DEFAULT, 260),
    "efficientnet_v2_s": (models.efficientnet_v2_s, models.EfficientNet_V2_S_Weights.DEFAULT, 300),
}


def split_of(observer: str) -> str:
    bucket = int(hashlib.sha1(observer.encode()).hexdigest(), 16) % 100
    return "train" if bucket < 70 else "val" if bucket < 85 else "test"


def drop_duplicates(rows: list[dict]) -> list[dict]:
    """Byte-identical photos: keep one copy, or none if they carry different species labels."""
    groups = defaultdict(list)
    for r in rows:
        groups[hashlib.sha1((DATA / r["file"]).read_bytes()).hexdigest()].append(r)
    return [g[0] for g in groups.values() if len({r["aphia_id"] for r in g}) == 1]


class Photos(Dataset):
    def __init__(self, rows, index, tf):
        self.rows, self.index, self.tf = rows, index, tf

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        r = self.rows[i]
        return self.tf(Image.open(DATA / r["file"]).convert("RGB")), self.index[r["aphia_id"]]


def build(arch: str, n_classes: int):
    maker, weights, size = ARCHS[arch]
    net = maker(weights=weights)
    net.classifier[-1] = torch.nn.Linear(net.classifier[-1].in_features, n_classes)
    return net, size


@torch.no_grad()
def predict(net, loader, device):
    net.eval()
    out, ys = [], []
    for x, y in loader:
        with torch.autocast(device, enabled=device == "cuda"):
            logits = net(x.to(device)).float()
        out.append(logits.cpu())
        ys.append(y)
    return torch.cat(out), torch.cat(ys)


def scores(logits, y) -> dict:
    top5 = logits.topk(min(5, logits.shape[1]), 1).indices
    hit1 = (top5[:, 0] == y)
    per_class = defaultdict(list)
    for label, h in zip(y.tolist(), hit1.tolist()):
        per_class[label].append(h)
    return {"top1": hit1.float().mean().item(),
            "top5": (top5 == y[:, None]).any(1).float().mean().item(),
            "mean_class_top1": sum(sum(v) / len(v) for v in per_class.values()) / len(per_class),
            "n": len(y)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arch", default="efficientnet_v2_s", choices=ARCHS)
    ap.add_argument("--epochs", type=int, default=15)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--tag", default="regularised", help="name of this run (folder under runs/)")
    ap.add_argument("--mix", type=float, default=0.5, help="share of batches that use CutMix/MixUp")
    ap.add_argument("--dropout", type=float, default=0.3)
    ap.add_argument("--patience", type=int, default=5, help="stop after this many epochs without a better validation score")
    ap.add_argument("--resume", action="store_true", help="continue an interrupted run from last.pt")
    args = ap.parse_args()

    torch.manual_seed(42)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    classes = read_csv(DATA / "classes.csv")
    index = {c["aphia_id"]: i for i, c in enumerate(classes)}
    all_rows = read_csv(DATA / "manifest.csv")
    rows = drop_duplicates(all_rows)
    print(f"dropped {len(all_rows) - len(rows)} duplicate photos", flush=True)
    parts = {k: [r for r in rows if split_of(r["observer"]) == k] for k in ("train", "val", "test")}
    print({k: len(v) for k, v in parts.items()}, "classes", len(classes), "device", device, flush=True)

    net, size = build(args.arch, len(classes))
    net.classifier[0].p = args.dropout
    net.to(device)
    train_tf = T.Compose([T.RandomResizedCrop(size, scale=(0.5, 1.0)), T.RandomHorizontalFlip(),
                          T.RandAugment(2, 9), T.ToTensor(), T.Normalize(MEAN, STD), T.RandomErasing(0.2)])
    eval_tf = T.Compose([T.Resize((size, size)), T.ToTensor(), T.Normalize(MEAN, STD)])

    def loader(part, tf, train=False):
        return DataLoader(Photos(parts[part], index, tf), batch_size=args.batch, shuffle=train,
                          drop_last=train, num_workers=args.workers, pin_memory=True,
                          persistent_workers=args.workers > 0)

    train_dl, val_dl, test_dl = loader("train", train_tf, True), loader("val", eval_tf), loader("test", eval_tf)

    counts = Counter(index[r["aphia_id"]] for r in parts["train"])
    weight = torch.tensor([1 / math.sqrt(max(counts[i], 1)) for i in range(len(classes))])
    loss_fn = torch.nn.CrossEntropyLoss(weight=(weight / weight.mean()).to(device), label_smoothing=0.1)

    head = list(net.classifier.parameters())
    body = list(net.features.parameters())
    opt = torch.optim.AdamW([{"params": body, "lr": args.lr / 3}, {"params": head, "lr": args.lr * 3}],
                            weight_decay=0.05, fused=device == "cuda")
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, [args.lr / 3, args.lr * 3], epochs=args.epochs,
                                                steps_per_epoch=len(train_dl), pct_start=0.15)
    scaler = torch.amp.GradScaler(device, enabled=device == "cuda")
    mixer = v2.RandomChoice([v2.CutMix(num_classes=len(classes)), v2.MixUp(alpha=0.2, num_classes=len(classes))])

    run = DATA / "runs" / args.tag
    run.mkdir(parents=True, exist_ok=True)
    best, history, start = -1.0, [], 1
    if args.resume and (run / "last.pt").exists():
        ck = torch.load(run / "last.pt", weights_only=True)
        if ck["epochs"] != args.epochs:
            raise SystemExit(f"last.pt belongs to a {ck['epochs']}-epoch run; pass --epochs {ck['epochs']}")
        net.load_state_dict(ck["net"])
        opt.load_state_dict(ck["opt"])
        sched.load_state_dict(ck["sched"])
        scaler.load_state_dict(ck["scaler"])
        best, history, start = ck["best"], ck["history"], ck["epoch"] + 1
        print(f"resuming at epoch {start}", flush=True)
    for epoch in range(start, args.epochs + 1):
        net.train()
        t0, total = time.time(), 0.0
        for x, y in train_dl:
            x, y = x.to(device, non_blocking=True), y.to(device, non_blocking=True)
            if random.random() < args.mix:  # blended photos and labels: the model cannot just memorise photos
                x, y = mixer(x, y)
            opt.zero_grad(set_to_none=True)
            with torch.autocast(device, enabled=device == "cuda"):
                loss = loss_fn(net(x), y)
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            sched.step()
            total += loss.item()
        val = scores(*predict(net, val_dl, device))
        history.append({"epoch": epoch, "train_loss": total / len(train_dl), **val})
        print(f"epoch {epoch:2d}  loss {total / len(train_dl):.3f}  val top1 {val['top1']:.3f}  "
              f"top5 {val['top5']:.3f}  {time.time() - t0:.0f}s", flush=True)
        if val["top1"] > best:
            best = val["top1"]
            torch.save(net.state_dict(), run / "best.pt")
        torch.save({"net": net.state_dict(), "opt": opt.state_dict(), "sched": sched.state_dict(),
                    "scaler": scaler.state_dict(), "best": best, "history": history, "epoch": epoch,
                    "epochs": args.epochs}, run / "last.tmp")
        (run / "last.tmp").replace(run / "last.pt")  # atomic: a power cut cannot leave half a checkpoint
        best_epoch = max(range(len(history)), key=lambda k: (history[k]["top1"], k))
        since_best = len(history) - 1 - best_epoch
        if since_best >= args.patience:
            print(f"early stop: no better validation score for {args.patience} epochs", flush=True)
            break

    net.load_state_dict(torch.load(run / "best.pt", weights_only=True))
    val_logits, val_y = predict(net, val_dl, device)
    logits, y = predict(net, test_dl, device)
    test = scores(logits, y)
    # overfit check: the same model on photos it trained on (no augmentation) against photos it has not seen
    sample = random.Random(0).sample(parts["train"], min(2500, len(parts["train"])))
    train_dl_eval = DataLoader(Photos(sample, index, eval_tf), batch_size=args.batch, num_workers=args.workers)
    train_seen = scores(*predict(net, train_dl_eval, device))

    # temperature scaling on validation, so the shown percentages mean something
    temps = [0.5 + 0.05 * i for i in range(51)]
    temp = min(temps, key=lambda t: torch.nn.functional.cross_entropy(val_logits / t, val_y).item())
    conf, pred = (logits / temp).softmax(1).max(1)
    # the confidence needed before the app names one species: lowest value that is 95% right on VALIDATION
    vconf, vpred = (val_logits / temp).softmax(1).max(1)
    answer_threshold = next((th / 100 for th in range(30, 100)
                             if (vconf >= th / 100).any()
                             and (vpred[vconf >= th / 100] == val_y[vconf >= th / 100]).float().mean() >= 0.95), 0.99)
    thresholds = []
    for th in sorted({0.3, 0.5, 0.7, 0.9, answer_threshold}):
        keep = conf >= th
        thresholds.append({"min_confidence": th, "answered": keep.float().mean().item(),
                           "accuracy": (pred[keep] == y[keep]).float().mean().item() if keep.any() else None})

    per_class = []
    for i, c in enumerate(classes):
        mask = y == i
        n = int(mask.sum())
        per_class.append({"scientific_name": c["scientific_name"], "test_photos": n,
                          "top1": (pred[mask] == i).float().mean().item() if n else None})
    confusions = Counter((int(a), int(b)) for a, b in zip(y, pred) if a != b).most_common(15)

    net.cpu().eval()
    torch.onnx.export(net, torch.zeros(1, 3, size, size), run / "model.onnx", input_names=["image"],
                      output_names=["logits"], dynamic_axes={"image": {0: "n", 2: "h", 3: "w"}, "logits": {0: "n"}},
                      opset_version=17, dynamo=False)
    onnx_mb = (run / "model.onnx").stat().st_size / 1e6

    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "labels.json").write_text(json.dumps(
        {"arch": args.arch, "tag": args.tag, "input_size": size, "mean": MEAN, "std": STD, "temperature": temp,
         "answer_threshold": answer_threshold,
         "classes": [{"aphia_id": int(c["aphia_id"]), "scientific_name": c["scientific_name"]} for c in classes]},
        indent=1), encoding="utf-8")
    (RESULTS / "metrics.json").write_text(json.dumps(
        {"date": date.today().isoformat(), "arch": args.arch, "epochs_planned": args.epochs, "epochs_run": len(history),
         "train_seen": train_seen, "answer_threshold": answer_threshold,
         "split": {k: len(v) for k, v in parts.items()}, "test": test, "thresholds": thresholds,
         "per_class": per_class, "history": history, "onnx_mb": onnx_mb}, indent=1), encoding="utf-8")

    scored = sorted((p for p in per_class if p["test_photos"] >= 8), key=lambda p: p["top1"])
    licences = Counter(r["licence"] for r in rows)
    card = ["# Photo identification model card", "",
            f"Generated {date.today().isoformat()} by `python -m ml.train`.", "",
            "## What it is", "",
            f"- `{args.arch}` pretrained on ImageNet, fine-tuned for {len(history)} of {args.epochs} planned epochs (best epoch chosen on validation) on {len(classes)} "
            "marine fish species recorded on the Tamil Nadu and Puducherry coast.",
            f"- {len(rows)} research-grade, openly licensed iNaturalist photos, one per observation "
            f"(licences: {', '.join(f'{k} {v}' for k, v in licences.most_common())}).",
            f"- Split by observer: train {len(parts['train'])}, validation {len(parts['val'])}, "
            f"test {len(parts['test'])}.",
            f"- Exported ONNX size: {onnx_mb:.0f} MB.", "",
            "## Test results (photographers never seen in training)", "",
            "| Measure | Value |", "|---|---:|",
            f"| Correct species is the first answer | {test['top1']:.1%} |",
            f"| Correct species is in the first five | {test['top5']:.1%} |",
            f"| First-answer accuracy averaged over species | {test['mean_class_top1']:.1%} |", "",
            "## Overfitting check", "",
            f"- Photos it trained on: {train_seen['top1']:.1%} right. Photos from new photographers: "
            f"{test['top1']:.1%}. Gap: {(train_seen['top1'] - test['top1']) * 100:.1f} points.",
            "- A small gap means it learned fish, not photos. A large gap means it memorised.",
            "- Regularisation used: CutMix/MixUp on half the batches, dropout, label smoothing, weight decay, "
            "early stopping, best epoch picked on validation.", "",
            "## If the app only answers when it is confident", "",
            f"The app names a single species only when confidence is at least **{answer_threshold:.0%}**, the lowest "
            "level that was 95% right on validation photos. Below that it shows the top five as candidates.", "",
            "| Minimum confidence | Photos answered | Accuracy on those |", "|---:|---:|---:|"]
    for t in thresholds:
        acc = f"{t['accuracy']:.1%}" if t["accuracy"] is not None else "n/a"
        card.append(f"| {t['min_confidence']:.0%} | {t['answered']:.0%} | {acc} |")
    card += ["", "## Weakest species (at least 8 test photos)", ""]
    card += [f"- *{p['scientific_name']}*: {p['top1']:.0%} of {p['test_photos']}" for p in scored[:10]]
    card += ["", "## Most frequent confusions", ""]
    card += [f"- *{classes[a]['scientific_name']}* answered as *{classes[b]['scientific_name']}*: {n}"
             for (a, b), n in confusions]
    card += ["", "## Limits", "",
             "- Most training photos are of live or freshly caught fish from all over the world. Accuracy on "
             "photos from harbours here (iced, piled or damaged fish) has **not been measured** and is likely lower.",
             f"- It only knows these {len(classes)} species. Any other fish, or a photo with no fish, still gets "
             "one of these names, possibly with high confidence.",
             "- It must not be used to decide whether a catch is legal or safe to eat.", ""]
    CARD.write_text("\n".join(card), encoding="utf-8")
    print(f"TEST top1 {test['top1']:.3f} top5 {test['top5']:.3f} mean-class {test['mean_class_top1']:.3f} "
          f"temp {temp:.2f} onnx {onnx_mb:.0f} MB", flush=True)


if __name__ == "__main__":
    main()

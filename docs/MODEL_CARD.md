# Photo identification model card

Generated 2026-12-04 by `python -m ml.train`.

## What it is

- `efficientnet_v2_s` pretrained on ImageNet, fine-tuned for 15 of 15 planned epochs (best epoch chosen on validation) on 150 marine fish species recorded on the Tamil Nadu and Puducherry coast.
- 20399 research-grade, openly licensed iNaturalist photos, one per observation (licences: CC-BY-NC 16921, CC-BY 1854, CC-BY-NC-SA 1050, CC-BY-SA 331, CC0 243).
- Split by observer: train 14824, validation 2561, test 3014.
- Exported ONNX size: 81 MB.

## Test results (photographers never seen in training)

| Measure | Value |
|---|---:|
| Correct species is the first answer | 83.6% |
| Correct species is in the first five | 94.7% |
| First-answer accuracy averaged over species | 83.6% |

## Overfitting check

- Photos it trained on: 99.2% right. Photos from new photographers: 83.6%. Gap: 15.7 points.
- A small gap means it learned fish, not photos. A large gap means it memorised.
- Regularisation used: CutMix/MixUp on half the batches, dropout, label smoothing, weight decay, early stopping, best epoch picked on validation.

## If the app only answers when it is confident

With a single view, a species would be named only when confidence is at least **79%** (the app uses the two-size recipe and the 69% threshold described at the end of this card). That level is the lowest that was 95% right on validation photos. Below that it shows the top five as candidates.

| Minimum confidence | Photos answered | Accuracy on those |
|---:|---:|---:|
| 30% | 97% | 85.6% |
| 50% | 90% | 89.7% |
| 70% | 82% | 93.4% |
| 79% | 77% | 95.0% |
| 90% | 67% | 97.2% |

## Weakest species (at least 8 test photos)

- *Ablennes hians*: 25% of 12
- *Rhizoprionodon acutus*: 27% of 30
- *Carcharhinus brevipinna*: 27% of 15
- *Lutjanus malabaricus*: 54% of 26
- *Chanos chanos*: 56% of 27
- *Scoliodon laticaudus*: 56% of 9
- *Scomberomorus commerson*: 58% of 19
- *Lates calcarifer*: 60% of 20
- *Selar crumenophthalmus*: 60% of 35
- *Mugil cephalus*: 62% of 26

## Most frequent confusions

- *Rhizoprionodon acutus* answered as *Carcharhinus brevipinna*: 19
- *Carcharhinus brevipinna* answered as *Carcharhinus limbatus*: 9
- *Selar crumenophthalmus* answered as *Selaroides leptolepis*: 6
- *Scomberomorus commerson* answered as *Chanos chanos*: 5
- *Scomberoides commersonnianus* answered as *Caranx ignobilis*: 4
- *Pomadasys kaakan* answered as *Gerres filamentosus*: 4
- *Ablennes hians* answered as *Tylosurus crocodilus*: 4
- *Lutjanus lemniscatus* answered as *Lutjanus fulvus*: 4
- *Isurus oxyrinchus* answered as *Mobula mobular*: 4
- *Lethrinus lentjan* answered as *Gerres filamentosus*: 3
- *Sphyraena obtusata* answered as *Aulostomus chinensis*: 3
- *Selar crumenophthalmus* answered as *Alepes vari*: 3
- *Katsuwonus pelamis* answered as *Acanthocybium solandri*: 3
- *Arothron hispidus* answered as *Arothron reticularis*: 3
- *Istigobius ornatus* answered as *Bathygobius fuscus*: 3

## Limits

- Most training photos are of live or freshly caught fish from all over the world. Accuracy on photos from harbours here (iced, piled or damaged fish) has **not been measured** and is likely lower.
- It only knows these 150 species. Any other fish, or a photo with no fish, still gets one of these names, possibly with high confidence.
- It must not be used to decide whether a catch is legal or safe to eat.

## Looking at each photo more than once

Chosen on validation photos: **two sizes + mirrored**.

| Test result | First answer | In first five |
|---|---:|---:|
| Single view | 83.6% | 94.7% |
| two sizes + mirrored | 85.1% | 95.5% |

With this recipe the app names one species only at confidence **69%** or more (the lowest level that was 95% right on validation photos). On test photos that is 80% of photos, and 95.1% of those answers are correct. The rest get a list of candidates.

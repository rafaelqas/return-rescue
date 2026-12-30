# Return Rescue on Fly Sprites and Box

**Private session completed on December 30, 2026.** The agent ran on one Fly Sprite and retrieved fictional documents through the official Box connector. The review date was fixed at December 26 so holiday deadlines can be reproduced.

![Initial review on the private Sprite showing the Box snapshot, six purchases and two deadlines](promo/box-initial.png)

[Watch the narrated walkthrough](demo/return-rescue.mp4) · [English subtitles](demo/en.vtt) · [Brazilian Portuguese subtitles](demo/pt-BR.vtt)

## A delivery record changes the plan

| Observed in the live application | First scan | After adding proof.txt |
|---|---|---|
| Active Box documents | 15 | 16 |
| Purchases | 6 | 6 |
| Documents changed in this scan | 15 | 1 |
| Cases changed in this scan | 6 | 1 |
| HS-1042 | MISSING_PROOF | READY |
| Delivery | Unknown | December 22, 2026 |
| Return deadline | Unknown | January 5, 2027 |
| Repeat scan | Zero changes | Zero changes |

The operator uploaded the [delivery record](../fixtures/proof.txt) through Box. The agent matched the merchant and order and applied the [14-day policy](../fixtures/hearth-14.txt). The five other decisions stayed unchanged. The camera still required review because the policies conflict. Ready means the modeled evidence requirements are met. The store decides whether to accept a return.

![The revised decision for the Ceramic Mug Set on the Sprite](promo/box-reassessed.png)

## Persistence without a second import

After the second scan we removed the Sprite's access to the connector. The service then answered from its saved review. The verification covered all 16 evidence responses, six case histories, the case overview, health, SQLite integrity and foreign keys. It compared a normalized snapshot of the responses and database records.

| UTC | Observation |
|---|---|
| 03:30:37 | Baseline recorded |
| 03:30:43 | Fly reported suspended |
| 03:30:49–50 | Running again, same snapshot |
| 03:30:54 | Fly reported cold |
| 03:31:00–01 | Running after cold restart, same snapshot |
| 03:32:00 | Temporary Sprite deletion confirmed |

All three SHA-256 values matched. The [recorded state transitions](demo/lifecycle.jsonl) include UTC timestamps and the full digest.

```text
1f320922952266518942bb0bdfa0f95f46edbe8fe8c09d1695b9c5a2e1a0cf98
```

## Resource use and shutdown

The Sprite was created without starting. We verified private administrator access and a US$0.30 monthly operating limit before launch. The [limit](https://docs.fly.io/sprites/api/2026-12-01/sprites/get-a-sprite) excludes storage at rest. Enforcement is periodic.

For the 03:24:03–03:32:01 UTC window, Fly reported 22.864889 seconds of CPU and 137,707,360,256 byte-seconds of memory (0.035625 GiB-hours). [Fly marked this interval partial](https://docs.fly.io/flyctl/cmd/fly_sprites_usage). These are observed resource quantities, not a final invoice. The temporary Sprite and disk were removed after evidence capture.

## Scope and limits

- Runtime commit `30e4228f7c131b2291fa5ef7f26ff587d178a6ae`. Deployment archive SHA-256 `d96d67ba22ea1ddff062c09926f17a6be6169593ad15cb036f1ac1cb330a5820`.
- The Sprite ran Linux with Python 3.14.8, 1 vCPU, 2 GiB and a 15-second idle setting. The full local test suite was not repeated on Linux. The real scans included a PDF.
- The official Box grant required read and write scope on a dedicated fictional account. The agent used GET only. The gateway policy required the Sprite name prefix, a matching label and exact paths for folder listing and approved downloads. No credentials were placed in application code.
- The UI was captured through an authenticated local tunnel. The service was private throughout. Health responded and a write request returned 405. Public ingress, edge Host forwarding, natural idle timing and individual 202/302 response branches were not independently verified in this session.
- The 59-second video opens with a local replay. At 00:40 it switches to archived screenshots and results from the December 30 private session, including a summary of the lifecycle log. It contains no account screens. The temporary Sprite is gone. The Box grant remains with zero authorized Sprites.
- Judge access and submission are separate decisions. This report does not establish acceptance of a recording in the demo field.

See the [runbook](SPRITE.md) and [original local test report](../TEST-REPORT.md) for separate reproduction and local checks.

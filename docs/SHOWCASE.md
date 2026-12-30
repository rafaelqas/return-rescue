# Return Rescue · Santa’s Reverse Logistics

![A red truck carries holiday gifts through a snowy forest](promo/share.png)

## Which return needs attention first?

On December 26, a pair of headphones has one day left. A gift receipt for a mug set looks complete, yet the return period starts on delivery. The camera has two conflicting policies. A calendar reminder alone would miss two of those problems.

Return Rescue is a personal agent that builds a plan from the evidence available today. It ranks upcoming deadlines, explains missing information and revises the plan when the next document arrives. The person decides what to do.

## Follow order HS-1042

Run the [local demo](../README.md) and select **Ceramic Mug Set**. The demo freezes the review date at December 26, 2026. All merchants and documents are fictional.

| Evidence | What changes |
| --- | --- |
| [Order confirmation](../fixtures/HS-1042-order.pdf) and [receipt](../fixtures/HS-1042.txt) | The order was placed on December 19. The delivery date is unknown. |
| [Hearth Supply policy](../fixtures/hearth-14.txt) | The clock starts at delivery. The case stays in Missing proof with no deadline. |
| [Delivery record](../fixtures/proof.txt) | Choose **Add evidence → Import and reassess** in the local demo. Delivery on December 22 plus 14 calendar days gives January 5, 2027. |
| Decision history | The earlier decision stays visible. Inspect the source version, page, excerpt and digest. The other five decisions stay unchanged. |

**Ready** means the modeled evidence requirements are met. A store can still decline a return. For a counterexample, open **Instant Camera**. Two eligible policies give different windows. The agent asks for clarification and leaves the date blank.

## How it works

1. **Collect on demand.** A local fixture source supports replay. The Sprite path uses the official Box gateway to list a dedicated folder and fetch approved files. The operator triggers scans. A dashboard visit only reads the saved review in hosted mode.
2. **Check the evidence.** The demo verifies SHA-256 against reviewed files, limits input to 40 documents and 2 MiB each, and isolates PDF extraction. Text and text-bearing PDFs must follow the supported field format. There is no OCR or paid model dependency.
3. **Make a decision.** Deterministic rules join merchant and order identifiers, check policy dates, apply seasonal extensions and identify conflicts. Missing information becomes a specific next step. Money is stored in minor units.
4. **Remember what changed.** SQLite transactions preserve document versions, purchases, policies, evidence and decisions. A repeated scan with identical inputs produces no changes. A retired version stays available for review.

A persistent Sprite lets a personal agent keep its evidence and history between bursts of work. The [validation procedure](SPRITE.md) checks both suspension and a cold restart against the same saved review. The service never writes to Box, initiates a return, messages a merchant or moves money.

## Evidence and scope

The [test report](../TEST-REPORT.md) covers local execution, including simulated protocol responses. The [live checklist](../LIVE-VALIDATION-CHECKLIST.md) tracks the separate Sprite and Box verification. The [December 30 private run](LIVE-RESULTS.md) verified both imports, suspension and a cold restart. See the [demo script](DEMO.md) for a short walkthrough.

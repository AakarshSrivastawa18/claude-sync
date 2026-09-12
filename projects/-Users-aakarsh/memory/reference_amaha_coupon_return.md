---
name: amaha-coupon-return
description: "Amaha coupons can be unassigned from an order and returned to inventory for auto-reissue to the next purchaser (done for COSHOW-1883576, Aug 2026)"
metadata: 
  node_type: memory
  type: reference
  originSessionId: ccfde1d9-321a-4feb-923a-4de0c1875620
  modified: 2026-08-11T12:05:25.402Z
---

Amaha coupon codes are assigned per order from an inventory pool and CAN be unassigned and returned: coupon `ONSURAMAVH7NM8` was unassigned from order COSHOW-1883576 (purchase 06/05/2026) and returned to the Amaha inventory, after which it is issued to the next purchaser automatically.

Context: one-off CS exception approved because the user wanted a specific doctor not available via the Amaha URL. No code change involved — this is a data/ops operation on the offers inventory.

Related: [[offers-zrey-payment]] (offers-service context).

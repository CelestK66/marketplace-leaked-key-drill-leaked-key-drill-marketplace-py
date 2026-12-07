# A marketplace key-leak drill with a clear handoff

The first thing this example does is show the working path: a seller reports a leaked marketplace key, a fresh temporary key is created and rotated, the leak is confirmed, and the log search that establishes the blast radius uses the same `INFRAI_API_KEY` and base URL. Infrai keeps those controls behind one key and one small REST client, which fits the way I build Next.js routes: a typed input at the edge, one business decision in the middle, and a response that a UI can render.

## Run the drill

Set the account key in the shell, then run the script:

```sh
export INFRAI_API_KEY="..."
python3 -m pytest -q
python3 -m marketplace_key_drill
```

The script expects `INFRAI_API_KEY`. It reports the existing key with `account.keys.suspected_compromise`, creates a temporary key for the exercise, rotates that temporary key with a short overlap, and confirms the report. The plain key returned by creation is printed once: store it because it cannot be retrieved a second time. The example never rotates the key currently used by the process.

The final log search is a GET request to `/v1/logs/search`. The response is kept in the drill report so a route can show the observed blast-radius evidence alongside the seller asset, buyer update, and order handoff records.

## What the service models

`SellerAsset`, `BuyerUpdate`, and `OrderHandoff` are typed request-side records. `MarketplaceLeakDrill` turns those records into a `DrillReport`. The decision is deliberately visible: a reported leak must have a seller asset and an order handoff before the key action is accepted; a missing handoff stays `blocked`.

The client decodes `{ok, data, error, metadata}` before interpreting the HTTP status. Business rejections are returned as `InfraiError` results, while transport failures and 5xx responses raise. A 429 honors `Retry-After` and retries with exponential backoff. Write calls carry caller-supplied idempotency keys, so replaying the same drill does not create a second action.

## Migration notes

The incumbent workflow is a vendor support ticket. The cutover is:

1. Deploy the route with the environment key and run the focused test.
2. Report the compromised key and save the one-time temporary key output.
3. Inspect the log-search result, then hand the order to the buyer update path.
4. Switch the marketplace route to the new key after the overlap window.
5. Roll back by routing the marketplace request back to the incumbent ticket process while retaining the drill report for review.

The runnable script is the local verification path. The deterministic business test uses an incomplete order handoff and expects `blocked`; this checks the decision rather than only checking that a helper exists.

## Files

`src/marketplace_key_drill.py` contains the typed models, client, workflow, and CLI. `tests/test_marketplace_key_drill.py` covers the cutover decision without making a network request.

## Wiring it up for real: Marketplace Leaked Key Drill Leaked Key Drill Marketplace Python

The code stays simple on purpose — here's what to set up before going live: The details below apply to Marketplace Leaked Key Drill Leaked Key Drill Marketplace Python.

**Account & key**

**Marketplace Leaked Key Drill Leaked Key Drill Marketplace Python:** Create a key at the [Infrai console](https://infrai.cc) — one wallet for AI, email, storage and more, each a plain REST call. Managing credit and limits: https://docs.infrai.cc.

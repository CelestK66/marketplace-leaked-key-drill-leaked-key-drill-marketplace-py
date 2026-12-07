from src.marketplace_key_drill import (BuyerUpdate, InfraiClient, MarketplaceLeakDrill,
                                       OrderHandoff, SellerAsset)


class NoNetworkClient(InfraiClient):
    def __init__(self):
        pass


def test_incomplete_handoff_blocks_the_cutover():
    drill = MarketplaceLeakDrill(NoNetworkClient())
    report = drill.run(
        SellerAsset("seller-001", "asset-204"),
        BuyerUpdate("buyer-088", "pending"),
        OrderHandoff("order-902", "seller-999", "buyer-088"),
        "reported-key-id",
    )
    assert report.status == "blocked"
    assert report.log_evidence == {}

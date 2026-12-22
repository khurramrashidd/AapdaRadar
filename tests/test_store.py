from aapdaradar import store


def test_memory_store_roundtrip(db):
    row = db.insert("reports", {"title": "x", "status": "pending"})
    assert row["id"] and row["created"]
    assert db.get("reports", row["id"])["title"] == "x"
    db.update("reports", row["id"], status="approved")
    assert db.where("reports", status="approved")[0]["id"] == row["id"]
    got = db.get("reports", row["id"])
    got["title"] = "changed"
    assert db.get("reports", row["id"])["title"] == "x"  # copies, not live objects
    db.delete("reports", row["id"])
    assert db.get("reports", row["id"]) is None
    assert db.update("reports", "nope", a=1) is None


def test_open_store_without_credentials():
    assert isinstance(store.open_store(), store.MemoryStore)

from chronos.acquire import checksums, load_catalog


def test_every_item_has_provenance_and_every_required_download_a_checksum():
    sums = checksums()
    items = load_catalog()
    assert len({i["id"] for i in items}) == len(items)
    for i in items:
        assert all(i.get(k) for k in ("title", "archive", "source_url", "rights", "role", "acquired")), i["id"]
        if i.get("download_url") and not i.get("optional"):
            assert i["file"] in sums, i["id"]


def test_post_earthquake_photo_stays_excluded():
    assert next(i for i in load_catalog() if i["id"] == "loc-3a12489")["role"] == "excluded"

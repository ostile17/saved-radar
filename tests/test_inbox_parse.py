"""Test del parsing dei messaggi del canale inbox (nessuna rete)."""
from saved_radar.inbox import canonical_url, parse_message


def test_share_link_with_tracking_param_gives_shortcode_and_empty_note():
    codes, note = parse_message("https://www.instagram.com/reel/DbGCDf3ou0U/?igsh=MWx0eHJ5bnA=")
    assert codes == ["DbGCDf3ou0U"]
    assert note == ""


def test_note_is_text_without_link():
    codes, note = parse_message("idea per cliente X\nhttps://instagram.com/p/DafZ0GPAEQQ/  da provare")
    assert codes == ["DafZ0GPAEQQ"]
    assert note == "idea per cliente X da provare"


def test_multiple_links_deduplicated_and_username_prefix_supported():
    text = ("https://www.instagram.com/p/AAA111/ https://www.instagram.com/caffe_design/p/BBB222/ "
            "https://www.instagram.com/p/AAA111/")
    codes, _ = parse_message(text)
    assert codes == ["AAA111", "BBB222"]


def test_hidden_entity_urls_are_read():
    codes, note = parse_message("guarda questo", ["https://www.instagram.com/reels/CCC333/"])
    assert codes == ["CCC333"]
    assert note == "guarda questo"


def test_non_instagram_text_is_ignored():
    assert parse_message("ciao https://example.com/p/XYZ") == ([], "ciao https://example.com/p/XYZ")
    assert parse_message("") == ([], "")


def test_canonical_url():
    assert canonical_url("AbC_1-2") == "https://www.instagram.com/p/AbC_1-2/"

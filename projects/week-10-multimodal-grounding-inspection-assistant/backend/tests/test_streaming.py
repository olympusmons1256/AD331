import pytest

from src.multimodal_engine import BoxParser, sse_event
from src.schemas import GroundedBox


def test_box_parser_handles_split_chunks():
    parser = BoxParser()
    first, boxes = parser.feed("The beam is cracked. <bo")
    assert first == "The beam is cracked. "
    assert boxes == []
    second, boxes = parser.feed("x label='Beam' ymin='100' xmin='50' ymax='400' xmax='300' severity='HIGH' />")
    assert second == ""
    assert len(boxes) == 1
    assert boxes[0].label == "Beam"


def test_box_parser_rejects_invalid_bounds():
    with pytest.raises(ValueError):
        GroundedBox(label="bad", ymin=900, xmin=100, ymax=100, xmax=300)


def test_sse_event_format():
    event = sse_event("box", {"label": "Crack"})
    assert event.startswith("event: box\n")
    assert "data: " in event
    assert event.endswith("\n\n")

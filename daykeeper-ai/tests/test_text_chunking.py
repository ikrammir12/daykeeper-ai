from app.services.text_chunking import clean_extracted_text, split_text_into_chunks


def test_clean_extracted_text_keeps_paragraphs():
    cleaned = clean_extracted_text("First   line\r\n\r\nSecond\tline\x00")
    assert cleaned == "First line\n\nSecond line"


def test_chunking_retains_offsets_and_overlap():
    text = " ".join(f"word{i}" for i in range(100))
    chunks = split_text_into_chunks(text, chunk_size=100, overlap=20)

    assert len(chunks) > 1
    assert chunks[0]["start_offset"] == 0
    assert all(chunk["start_offset"] < chunk["end_offset"] for chunk in chunks)
    assert all(text[int(c["start_offset"]):int(c["end_offset"])].strip() == c["text"]
               for c in chunks)
    assert all(
        int(chunks[i + 1]["start_offset"]) < int(chunks[i]["end_offset"])
        for i in range(len(chunks) - 1)
    )


def test_empty_text_has_no_chunks():
    assert split_text_into_chunks(" \n \t ") == []

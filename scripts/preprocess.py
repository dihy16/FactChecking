import json
import sqlite3
import os
from typing import Dict, Any, Optional
from tqdm import tqdm


DB_PATH = "data/feverous/feverous_wikiv1.db"

INPUT_JSONL = "data/feverous/feverous_train_challenges.jsonl"
OUTPUT_JSONL = "data/feverous/preprocessed/train_p.jsonl"


# ============================================================
# DATABASE
# ============================================================

def get_page(cursor, page_id: str) -> Optional[Dict[str, Any]]:
    cursor.execute(
        "SELECT data FROM wiki WHERE id=?",
        (page_id,)
    )

    row = cursor.fetchone()

    if not row:
        return None

    return json.loads(row[0])


# ============================================================
# PAGE ID EXTRACTION
# ============================================================

def extract_page_id(element_id: str) -> str:
    markers = [
        "_sentence_",
        "_cell_",
        "_header_cell_",
        "_table_caption_",
        "_item_",
        "_section_",
        "_title"
    ]

    for marker in markers:
        if marker in element_id:
            return element_id.split(marker)[0]

    return element_id


# ============================================================
# EVIDENCE RESOLUTION
# ============================================================

def resolve_cell_like(page: Dict[str, Any], local_id: str):

    for key, value in page.items():

        if not key.startswith("table_"):
            continue

        table = value.get("table", [])

        for row in table:
            for cell in row:

                if cell.get("id") == local_id:
                    return {
                        "type": "table_cell",
                        "value": cell.get("value", ""),
                        "is_header": cell.get("is_header", False)
                    }

    return None


def resolve_item(page: Dict[str, Any], local_id: str):

    for key, value in page.items():

        if not key.startswith("list_"):
            continue

        for item in value.get("list", []):

            if item.get("id") == local_id:
                return {
                    "type": "list_item",
                    "value": item.get("value", "")
                }

    return None


def resolve_table_caption(page: Dict[str, Any], local_id: str):

    # local_id example:
    # table_caption_0

    parts = local_id.split("_")

    if len(parts) < 3:
        return None

    table_idx = parts[-1]

    table_key = f"table_{table_idx}"

    table_obj = page.get(table_key)

    if not table_obj:
        return None

    caption = table_obj.get("caption")

    if caption:
        return {
            "type": "table_caption",
            "value": caption
        }

    return None


def resolve_element(page: Dict[str, Any], element_id: str):

    page_title = page["title"]

    if element_id == f"{page_title}_title":
        return {
            "type": "title",
            "value": page_title
        }

    local_id = element_id[len(page_title) + 1:]

    # sentence
    if local_id.startswith("sentence_"):

        text = page.get(local_id)

        if text:
            return {
                "type": "sentence",
                "value": text
            }

    # section
    if local_id.startswith("section_"):

        section = page.get(local_id)

        if isinstance(section, dict):
            return {
                "type": "section",
                "value": section.get("value", "")
            }

    # list item
    if local_id.startswith("item_"):
        return resolve_item(page, local_id)

    # table caption
    if local_id.startswith("table_caption_"):
        return resolve_table_caption(page, local_id)

    # table cell
    if local_id.startswith("cell_"):
        return resolve_cell_like(page, local_id)

    # table header cell
    if local_id.startswith("header_cell_"):
        return resolve_cell_like(page, local_id)

    return None


# ============================================================
# MAIN
# ============================================================

def preprocess():

    os.makedirs(
        os.path.dirname(OUTPUT_JSONL),
        exist_ok=True
    )

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    processed = 0

    with open(INPUT_JSONL, "r", encoding="utf-8") as infile, \
         open(OUTPUT_JSONL, "w", encoding="utf-8") as outfile:

        total_lines = sum(1 for _ in open(INPUT_JSONL, "r", encoding="utf-8"))

        infile.seek(0)

        for line in tqdm(
            infile,
            total=total_lines,
            desc="Processing FEVEROUS"
        ):

            sample = json.loads(line)

            if not sample.get("claim"):
                continue

            output_evidence = []
            linearized = []

            for evidence_set in sample.get("evidence", []):

                content_ids = evidence_set.get("content", [])
                context_map = evidence_set.get("context", {})

                for evidence_id in content_ids:

                    page_id = extract_page_id(evidence_id)

                    page = get_page(cursor, page_id)

                    if not page:
                        continue

                    resolved = resolve_element(
                        page,
                        evidence_id
                    )

                    if not resolved:
                        continue

                    resolved_context = []

                    for context_id in context_map.get(
                        evidence_id,
                        []
                    ):

                        context_page_id = extract_page_id(
                            context_id
                        )

                        context_page = get_page(
                            cursor,
                            context_page_id
                        )

                        if not context_page:
                            continue

                        context_obj = resolve_element(
                            context_page,
                            context_id
                        )

                        if context_obj:
                            resolved_context.append(
                                context_obj["value"]
                            )

                    evidence_obj = {
                        "evidence_id": evidence_id,
                        "type": resolved["type"],
                        "value": resolved["value"],
                        "context": resolved_context
                    }

                    output_evidence.append(
                        evidence_obj
                    )

                    linear_piece = ""

                    if resolved_context:
                        linear_piece += (
                            " | ".join(resolved_context)
                            + " -> "
                        )

                    linear_piece += resolved["value"]

                    linearized.append(
                        linear_piece
                    )

            output_record = {
                "id": sample["id"],
                "claim": sample["claim"],
                "label": sample["label"],
                "challenge": sample.get(
                    "challenge",
                    ""
                ),
                "evidence": output_evidence,
                "linearized_evidence":
                    " ".join(linearized)
            }

            outfile.write(
                json.dumps(
                    output_record,
                    ensure_ascii=False
                )
                + "\n"
            )

            processed += 1

            if processed % 1000 == 0:
                print(
                    f"Processed {processed}"
                )

    conn.close()

    print(
        f"\nFinished. Processed {processed} samples."
    )
    print(
        f"Saved to: {OUTPUT_JSONL}"
    )


if __name__ == "__main__":
    preprocess()
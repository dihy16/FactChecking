import sqlite3
import json

DB_PATH = "data/feverous/feverous_wikiv1.db"

sample = {
    "evidence": [
        {
            "content": [
                "Lindfield railway station_sentence_5",
                "Lindfield railway station_cell_0_1_2",
                "Lindfield railway station_cell_0_2_1"
            ],
            "context": {
                "Lindfield railway station_sentence_5": [
                    "Lindfield railway station_title",
                    "Lindfield railway station_section_1"
                ],
                "Lindfield railway station_cell_0_1_2": [
                    "Lindfield railway station_title",
                    "Lindfield railway station_section_1",
                    "Lindfield railway station_header_cell_0_1_0"
                ],
                "Lindfield railway station_cell_0_2_1": [
                    "Lindfield railway station_title",
                    "Lindfield railway station_section_1",
                    "Lindfield railway station_header_cell_0_1_0"
                ]
            }
        }
    ]
}


def load_page(cursor, page_id):
    cursor.execute(
        "SELECT data FROM wiki WHERE id=?",
        (page_id,)
    )

    row = cursor.fetchone()

    if row is None:
        return None

    return json.loads(row[0])


def find_cell(page, target_id):

    for key, value in page.items():

        if not key.startswith("table_"):
            continue

        for row in value["table"]:
            for cell in row:

                if cell["id"] == target_id:
                    return cell

    return None


def resolve(page, element_id):

    page_title = page["title"]

    local_id = element_id[len(page_title) + 1:]

    if local_id == "title":
        return page_title

    if local_id.startswith("sentence_"):
        return page.get(local_id)

    if local_id.startswith("section_"):
        return page.get(local_id, {}).get("value")

    if local_id.startswith("cell_"):
        cell = find_cell(page, local_id)
        return cell["value"] if cell else None

    if local_id.startswith("header_cell_"):
        cell = find_cell(page, local_id)
        return cell["value"] if cell else None

    return None


conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

for evidence_set in sample["evidence"]:

    for evidence_id in evidence_set["content"]:

        page_id = evidence_id.split("_sentence_")[0] \
            if "_sentence_" in evidence_id else \
            evidence_id.split("_cell_")[0]

        page = load_page(cursor, page_id)

        print("\n" + "=" * 80)
        print("EVIDENCE:", evidence_id)

        evidence_text = resolve(page, evidence_id)

        print("VALUE:")
        print(evidence_text)

        print("\nCONTEXT:")

        for context_id in evidence_set["context"].get(
            evidence_id,
            []
        ):

            context_text = resolve(page, context_id)

            print(f"  {context_id}")
            print(f"    -> {context_text}")

conn.close()
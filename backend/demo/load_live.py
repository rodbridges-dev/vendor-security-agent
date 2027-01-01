"""Put the made-up vendor and its documents in the live database. Run it once.

The company search covers every requirements document, so any others have to be
hidden first. Hiding changes their type and deletes nothing.
"""

import os

import psycopg

from app.factories import get_embedding_provider
from demo.record_run import DOCUMENTS, HIDDEN_TYPE, change_document_type, load_demo_data


def main() -> None:
    database_url = os.environ["MIGRATION_DATABASE_URL"]

    with psycopg.connect(database_url) as connection:
        others = connection.execute(
            "SELECT filename FROM documents "
            "WHERE document_type = 'company_requirement' AND id <> ALL(%s)",
            (list(DOCUMENTS),),
        ).fetchall()

    if others:
        print("Other company requirements in this database:")
        for (filename,) in others:
            print(" -", filename)
        if input("Hide them from the agent's search? (yes/no) ") != "yes":
            print("Nothing was changed.")
            return
        change_document_type(database_url, "company_requirement", HIDDEN_TYPE)

    load_demo_data(database_url, get_embedding_provider())
    print("Done. The demo vendor and its two documents are loaded.")


if __name__ == "__main__":
    main()

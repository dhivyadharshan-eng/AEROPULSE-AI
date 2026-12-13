from pathlib import Path

PAGES_DIR = Path("pages")

updated_files = []

for file_path in PAGES_DIR.glob("*.py"):

    content = file_path.read_text(encoding="utf-8")
    original = content

    needs_chart = "st.plotly_chart(" in content
    needs_table = "st.dataframe(" in content

    if not needs_chart and not needs_table:
        continue

    # Replace direct Plotly rendering.
    content = content.replace(
        "st.plotly_chart(",
        "render_plotly_chart("
    )

    # Replace direct dataframe rendering.
    content = content.replace(
        "st.dataframe(",
        "display_dataframe("
    )

    # Build imports only when needed.
    imports = []

    if (
        needs_chart
        and "from modules.visualization import render_plotly_chart"
        not in content
    ):
        imports.append(
            "from modules.visualization import render_plotly_chart"
        )

    if (
        needs_table
        and "from modules.table_style import display_dataframe"
        not in content
    ):
        imports.append(
            "from modules.table_style import display_dataframe"
        )

    # Insert helper imports after Streamlit import.
    if imports:
        streamlit_import = "import streamlit as st"

        if streamlit_import not in content:
            print(f"Skipped: {file_path} — Streamlit import not found.")
            continue

        content = content.replace(
            streamlit_import,
            streamlit_import + "\n\n" + "\n".join(imports),
            1
        )

    if content != original:

        # Preserve a backup before changing the page.
        backup_path = file_path.with_suffix(
            file_path.suffix + ".bak"
        )

        backup_path.write_text(
            original,
            encoding="utf-8"
        )

        file_path.write_text(
            content,
            encoding="utf-8"
        )

        updated_files.append(file_path.name)


print("\nTHEME-AWARE COMPONENT UPDATE")
print("-" * 40)

for filename in updated_files:
    print(f"Updated: {filename}")

print("-" * 40)
print(f"Total updated pages: {len(updated_files)}")
print("Original files have been backed up as .py.bak files.")

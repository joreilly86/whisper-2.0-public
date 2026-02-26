"""
Functions for interacting with Notion.
"""

import os
import re
from datetime import datetime

from . import api_clients, config


def save_backup_markdown(title, content, original_filename):
    """Save a local markdown backup of the transcription."""
    try:
        # Create backup folder if it doesn't exist
        os.makedirs(config.BACKUP_FOLDER, exist_ok=True)

        # Create filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_title = "".join(
            c for c in title if c.isalnum() or c in (" ", "-", "_")
        ).rstrip()
        backup_filename = f"{timestamp}_{safe_title}.md"
        backup_path = os.path.join(config.BACKUP_FOLDER, backup_filename)

        # Create markdown content
        markdown_content = f"# {title}\n\n"
        markdown_content += f"**Original File:** {original_filename}\n"
        markdown_content += (
            f"**Processed:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        )
        markdown_content += "---\n\n"
        markdown_content += "## Full Transcript\n\n"
        markdown_content += content

        # Save to file
        with open(backup_path, "w", encoding="utf-8") as f:
            f.write(markdown_content)

        print(f"[BACKUP] Backup saved: {backup_filename}")
        return backup_path
    except Exception as e:
        print(f"Warning: Failed to save backup: {e}")
        return None


def save_raw_transcript(transcript, original_filename):
    """Save raw transcription text as a .txt backup file."""
    try:
        os.makedirs(config.BACKUP_FOLDER, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = "".join(
            c for c in os.path.splitext(original_filename)[0]
            if c.isalnum() or c in (" ", "-", "_")
        ).rstrip()
        txt_filename = f"{timestamp}_{safe_name}_raw.txt"
        txt_path = os.path.join(config.BACKUP_FOLDER, txt_filename)

        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(transcript)

        print(f"[BACKUP] Raw transcript saved: {txt_filename}")
        return txt_path
    except Exception as e:
        print(f"Warning: Failed to save raw transcript: {e}")
        return None


def parse_markdown_to_notion_blocks(content):
    """Parse markdown content and convert to Notion blocks."""
    blocks = []
    lines = content.split("\n")
    i = 0

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # Skip empty lines
        if not stripped:
            i += 1
            continue

        # Horizontal rules
        if re.match(r"^(\s*[-*_]\s*){3,}$", stripped) and not stripped.startswith(("- ", "* ", "+ ")):
            blocks.append({"object": "block", "type": "divider", "divider": {}})
            i += 1
            continue

        # Table detection: line starts with |
        if stripped.startswith("|") and stripped.endswith("|"):
            table_rows = []
            while i < len(lines) and lines[i].strip().startswith("|") and lines[i].strip().endswith("|"):
                row_line = lines[i].strip()
                # Skip separator rows (| :--- | :--- |)
                if re.match(r"^\|[\s:_-]+\|", row_line.replace(" ", "")):
                    i += 1
                    continue
                # Parse cells
                cells = [cell.strip() for cell in row_line.strip("|").split("|")]
                table_rows.append(cells)
                i += 1

            if table_rows:
                # Determine table width from the widest row
                table_width = max(len(row) for row in table_rows)

                # Build table block
                table_children = []
                for row in table_rows:
                    # Pad rows to consistent width
                    while len(row) < table_width:
                        row.append("")
                    table_children.append({
                        "type": "table_row",
                        "table_row": {
                            "cells": [parse_rich_text(cell) for cell in row]
                        },
                    })

                blocks.append({
                    "object": "block",
                    "type": "table",
                    "table": {
                        "table_width": table_width,
                        "has_column_header": True,
                        "has_row_header": False,
                        "children": table_children,
                    },
                })
            continue

        # Headings
        if stripped.startswith("#"):
            heading_level = min(
                len(stripped) - len(stripped.lstrip("#")), 3
            )  # Notion supports h1, h2, h3
            heading_text = stripped.lstrip("#").strip()

            if heading_level == 1:
                block_type = "heading_1"
            elif heading_level == 2:
                block_type = "heading_2"
            else:
                block_type = "heading_3"

            blocks.append(
                {
                    "object": "block",
                    "type": block_type,
                    block_type: {
                        "rich_text": parse_rich_text(heading_text)
                    },
                }
            )
            i += 1
            continue

        # Bullet points (with nested bullet support)
        if re.match(r"^(\s*)([-*+])\s", line):
            i = _parse_bullet_list(lines, i, blocks)
            continue

        # Numbered lists
        if re.match(r"^\d+\.", stripped):
            # Collect all consecutive numbered items
            numbered_items = []
            while i < len(lines) and re.match(r"^\d+\.", lines[i].strip()):
                numbered_text = re.sub(r"^\d+\.\s*", "", lines[i].strip())
                numbered_items.append(numbered_text)
                i += 1

            # Create numbered list items
            for item in numbered_items:
                blocks.append(
                    {
                        "object": "block",
                        "type": "numbered_list_item",
                        "numbered_list_item": {"rich_text": parse_rich_text(item)},
                    }
                )
            continue

        # Code blocks
        if stripped.startswith("```"):
            code_content = []
            i += 1  # Skip the opening ```
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_content.append(lines[i])
                i += 1
            i += 1  # Skip the closing ```

            blocks.append(
                {
                    "object": "block",
                    "type": "code",
                    "code": {
                        "rich_text": [
                            {
                                "type": "text",
                                "text": {"content": "\n".join(code_content)},
                            }
                        ],
                        "language": "plain text",
                    },
                }
            )
            continue

        # Block quotes
        if stripped.startswith(">"):
            quote_content = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote_text = lines[i].strip()[1:].strip()  # Remove > marker
                if quote_text:  # Only add non-empty lines
                    quote_content.append(quote_text)
                i += 1

            if quote_content:
                blocks.append(
                    {
                        "object": "block",
                        "type": "quote",
                        "quote": {
                            "rich_text": [
                                {
                                    "type": "text",
                                    "text": {"content": " ".join(quote_content)},
                                }
                            ]
                        },
                    }
                )
            continue

        # Regular paragraph
        paragraph_lines = [stripped]
        i += 1
        while i < len(lines) and lines[i].strip() and not is_special_line(lines[i]):
            paragraph_lines.append(lines[i].strip())
            i += 1

        paragraph_text = " ".join(paragraph_lines)

        # Split long paragraphs to respect Notion's limit
        if len(paragraph_text) > config.NOTION_MAX_CHUNK_SIZE:
            chunks = [
                paragraph_text[j : j + config.NOTION_MAX_CHUNK_SIZE]
                for j in range(0, len(paragraph_text), config.NOTION_MAX_CHUNK_SIZE)
            ]
            for chunk in chunks:
                blocks.append(
                    {
                        "object": "block",
                        "type": "paragraph",
                        "paragraph": {"rich_text": parse_rich_text(chunk)},
                    }
                )
        else:
            blocks.append(
                {
                    "object": "block",
                    "type": "paragraph",
                    "paragraph": {"rich_text": parse_rich_text(paragraph_text)},
                }
            )

    return blocks


def _get_indent_level(line):
    """Get the indentation level of a line (each 2 spaces or tab = 1 level)."""
    spaces = len(line) - len(line.lstrip())
    # Count tabs as 1 level each, spaces as 1 level per 2 spaces
    tabs = line[:spaces].count("\t")
    non_tab_spaces = spaces - tabs
    return tabs + non_tab_spaces // 2


def _parse_bullet_list(lines, i, parent_blocks, parent_indent=-1, depth=0):
    """Parse bullet list items with nesting support. Returns next line index.

    Notion only supports 2 levels of nesting (depth 0 and 1).
    Bullets at depth 2+ are flattened into depth 1 with a "—" prefix.
    """
    max_depth = 1  # Notion allows parent (0) + one child level (1)

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # Stop if empty line or non-bullet line
        if not stripped or not re.match(r"^[-*+]\s", stripped):
            if not stripped or not re.match(r"^\s+[-*+]\s", line):
                break

        indent = _get_indent_level(line)

        # If this line is at a lower indent than our parent, stop
        if indent <= parent_indent:
            break

        # If this line is deeper than current level, it's a child of the previous item
        if parent_blocks and indent > parent_indent + 1:
            last_block = parent_blocks[-1]
            if last_block["type"] == "bulleted_list_item":
                if depth < max_depth:
                    # Nest as children (depth 0 -> 1)
                    child_blocks = []
                    i = _parse_bullet_list(lines, i, child_blocks, parent_indent + 1, depth + 1)
                    last_block["bulleted_list_item"]["children"] = child_blocks
                else:
                    # At max depth — flatten deeper bullets into current level
                    i = _flatten_deep_bullets(lines, i, parent_blocks, parent_indent + 1)
                continue

        # Normal bullet at current level
        bullet_text = re.sub(r"^[-*+]\s", "", stripped)
        block = {
            "object": "block",
            "type": "bulleted_list_item",
            "bulleted_list_item": {"rich_text": parse_rich_text(bullet_text)},
        }
        parent_blocks.append(block)
        i += 1

        # Check if next lines are children (deeper indent)
        if i < len(lines):
            next_line = lines[i]
            if next_line.strip() and re.match(r"^\s+[-*+]\s", next_line):
                next_indent = _get_indent_level(next_line)
                if next_indent > indent:
                    if depth < max_depth:
                        child_blocks = []
                        i = _parse_bullet_list(lines, i, child_blocks, indent, depth + 1)
                        block["bulleted_list_item"]["children"] = child_blocks
                    else:
                        i = _flatten_deep_bullets(lines, i, parent_blocks, indent)

    return i


def _flatten_deep_bullets(lines, i, parent_blocks, parent_indent):
    """Flatten bullets that exceed Notion's nesting limit into the current level."""
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped or not re.match(r"^[-*+]\s", stripped):
            if not stripped or not re.match(r"^\s+[-*+]\s", line):
                break

        indent = _get_indent_level(line)
        if indent <= parent_indent:
            break

        # Flatten: add as sibling with "— " prefix to indicate it was nested
        bullet_text = re.sub(r"^[-*+]\s", "", stripped)
        block = {
            "object": "block",
            "type": "bulleted_list_item",
            "bulleted_list_item": {"rich_text": parse_rich_text("— " + bullet_text)},
        }
        parent_blocks.append(block)
        i += 1

    return i


def is_special_line(line):
    """Check if a line is a special markdown element."""
    stripped = line.strip()
    return (
        stripped.startswith("#")
        or re.match(r"^\s*[-*+]\s", line) is not None
        or re.match(r"^\d+\.", stripped) is not None
        or stripped.startswith("```")
        or stripped.startswith(">")
        or (stripped.startswith("|") and stripped.endswith("|"))
        or bool(re.match(r"^(\s*[-*_]\s*){3,}$", stripped))
    )


def parse_rich_text(text):
    """Parse text with basic markdown formatting for Notion rich text."""
    if not text:
        return [{"type": "text", "text": {"content": ""}}]

    rich_text = []

    # Handle bold text (**text** or __text__)
    parts = re.split(r"(\*\*.*?\*\*|__.*?__)", text)

    for part in parts:
        if not part:
            continue

        if part.startswith("**") and part.endswith("**"):
            # Bold text
            bold_text = part[2:-2]
            rich_text.append(
                {
                    "type": "text",
                    "text": {"content": bold_text},
                    "annotations": {"bold": True},
                }
            )
        elif part.startswith("__") and part.endswith("__"):
            # Bold text
            bold_text = part[2:-2]
            rich_text.append(
                {
                    "type": "text",
                    "text": {"content": bold_text},
                    "annotations": {"bold": True},
                }
            )
        else:
            # Handle italic text (*text* or _text_) within remaining text
            italic_parts = re.split(r"(\*.*?\*|_.*?_)", part)
            for italic_part in italic_parts:
                if not italic_part:
                    continue
                if (
                    italic_part.startswith("*")
                    and italic_part.endswith("*")
                    and not italic_part.startswith("**")
                ):
                    # Italic text
                    italic_text = italic_part[1:-1]
                    rich_text.append(
                        {
                            "type": "text",
                            "text": {"content": italic_text},
                            "annotations": {"italic": True},
                        }
                    )
                elif (
                    italic_part.startswith("_")
                    and italic_part.endswith("_")
                    and not italic_part.startswith("__")
                ):
                    # Italic text
                    italic_text = italic_part[1:-1]
                    rich_text.append(
                        {
                            "type": "text",
                            "text": {"content": italic_text},
                            "annotations": {"italic": True},
                        }
                    )
                else:
                    # Regular text
                    if italic_part:
                        rich_text.append(
                            {"type": "text", "text": {"content": italic_part}}
                        )

    # If no rich text was created, return plain text
    if not rich_text:
        rich_text = [{"type": "text", "text": {"content": text}}]

    return rich_text


def add_to_notion(title, content):
    """Add summarized content to Notion database."""
    if not title or not title.strip():
        print("Error: Title cannot be empty")
        return None

    if not content or not content.strip():
        print("Error: Content cannot be empty")
        return None

    if not config.NOTION_DATABASE_ID:
        print("Error: NOTION_DATABASE_ID not configured")
        return None

    print(f"Adding '{title}' to Notion...")
    try:
        meeting_date = datetime.now().strftime("%Y-%m-%d")

        # Parse content and create proper Notion blocks with markdown support
        content_chunks = parse_markdown_to_notion_blocks(content)

        response = api_clients.notion.pages.create(
            parent={"database_id": config.NOTION_DATABASE_ID},
            properties={
                "Title": {"title": [{"text": {"content": title}}]},
                "Date": {"date": {"start": meeting_date}},
            },
            children=content_chunks,
        )
        print("Successfully added to Notion.")
        return response
    except Exception as e:
        print(f"Error adding to Notion: {e}")
        return None

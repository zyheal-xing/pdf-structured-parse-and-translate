#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from collections.abc import Iterator
from pathlib import Path


IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
CAPTION_PREFIX_RE = re.compile(r"^(Figure|Fig\.?|Table|图|表)\s*([A-Za-z0-9._-]+)?\s*[:：]?\s*(.*)$", re.IGNORECASE)
CAPTION_SEARCH_RE = re.compile(r"\b(Figure|Fig\.?|Table|图|表)\s*([A-Za-z0-9._-]+)?\s*[:：]?\s*(.*)$", re.IGNORECASE)
EQUATION_TAG_RE = re.compile(r"tag\s*\{\s*([^}]+)\s*\}")
IMAGE_REF_RE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
SUBFIGURE_LABEL_RE = re.compile(r"^\(([A-Za-z0-9]+)\)\s*(.*)$")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Inspect and normalize MinerU image outputs into a single canonical images directory."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    inventory = subparsers.add_parser(
        "inventory",
        help="Scan MinerU output and emit a reviewable manifest template.",
    )
    inventory.add_argument("--output-root", required=True, help="Path to <pdf_stem>_mineru output root.")
    inventory.add_argument("--manifest-out", help="Where to write the manifest JSON. Defaults to stdout.")

    apply = subparsers.add_parser(
        "apply",
        help="Apply a reviewed manifest: move/rename images, rewrite markdown refs, and write image_index.md.",
    )
    apply.add_argument("--output-root", required=True, help="Path to <pdf_stem>_mineru output root.")
    apply.add_argument("--manifest", required=True, help="Path to a reviewed manifest JSON.")

    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.command == "inventory":
        manifest = build_manifest(Path(args.output_root))
        payload = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
        if args.manifest_out:
            Path(args.manifest_out).write_text(payload)
        else:
            sys.stdout.write(payload)
        return 0

    apply_manifest(Path(args.output_root), Path(args.manifest))
    return 0


def build_manifest(output_root: Path) -> dict:
    output_root = output_root.resolve()
    markdown_path = locate_markdown(output_root)
    content_list_paths = locate_content_lists(output_root)
    content_list_path = content_list_paths[0] if content_list_paths else None
    source_image_dirs = locate_source_image_dirs(output_root)
    source_images = collect_source_images(source_image_dirs)

    markdown_hints = build_markdown_hints(markdown_path)
    content_hints = build_content_hints(content_list_paths)

    entries = build_entries(output_root, source_images, markdown_hints, content_hints)

    return {
        "version": 1,
        "output_root": str(output_root),
        "markdown_path": str(markdown_path),
        "content_list_path": str(content_list_path) if content_list_path else None,
        "content_list_paths": [str(path) for path in content_list_paths],
        "entries": entries,
    }


def apply_manifest(output_root: Path, manifest_path: Path) -> None:
    output_root = output_root.resolve()
    manifest = json.loads(manifest_path.read_text())

    markdown_path = Path(manifest.get("markdown_path") or locate_markdown(output_root)).resolve()
    entries = manifest.get("entries", [])
    target_images_dir = output_root / "images"
    target_images_dir.mkdir(exist_ok=True)

    source_dirs = set(locate_source_image_dirs(output_root))
    markdown_text = markdown_path.read_text()
    rows = [
        "| 规范文件名 | 原始 MinerU 文件路径（整理前） | 类型 | 编号 | 页码 | caption / 上下文 | 匹配依据 | 是否建议下游引用 | 备注 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]

    seen_targets: set[str] = set()
    for entry in entries:
        source_rel_path = entry["source_rel_path"]
        source_path = (output_root / source_rel_path).resolve()
        if not source_path.exists():
            raise SystemExit(f"missing source image: {source_path}")
        if target_images_dir in source_path.parents:
            raise SystemExit(f"source image is already inside canonical images dir: {source_path}")

        target_name = entry["target_name"]
        validate_target_name(target_name)
        if target_name in seen_targets:
            raise SystemExit(f"duplicate target name in manifest: {target_name}")
        seen_targets.add(target_name)

        source_dirs.add(source_path.parent)
        original_source_for_index = str(source_path)
        destination = target_images_dir / target_name
        if destination.exists():
            raise SystemExit(f"target image already exists: {destination}")
        move_or_convert_to_jpg(source_path, destination)

        old_ref = path_posix(relative_path(source_path, markdown_path.parent))
        new_ref = path_posix(relative_path(destination, markdown_path.parent))
        markdown_text = markdown_text.replace(f"({old_ref})", f"({new_ref})")

        rows.append(
            "| {name} | {source} | {kind} | {number} | {page} | {context} | {basis} | {recommended} | {notes} |".format(
                name=escape_pipes(target_name),
                source=escape_pipes(original_source_for_index),
                kind=escape_pipes(entry["kind"]),
                number=escape_pipes(entry["number"]),
                page=escape_pipes(str(entry["page"]) if entry["page"] is not None else ""),
                context=escape_pipes(entry["context"]),
                basis=escape_pipes(entry["match_basis"]),
                recommended="是" if entry["recommended_for_downstream"] else "否",
                notes=escape_pipes(entry["notes"]),
            )
        )

    markdown_path.write_text(markdown_text)
    write_image_index(target_images_dir / "image_index.md", rows, not entries)
    cleanup_source_image_dirs(output_root, target_images_dir, source_dirs)
    verify_single_images_dir(output_root, target_images_dir)


def locate_markdown(output_root: Path) -> Path:
    candidates = [
        path
        for path in output_root.rglob("*.md")
        if "images" not in path.parts and path.name != "image_index.md"
    ]
    if not candidates:
        raise SystemExit(f"no markdown file found under {output_root}")

    output_stem = output_root.name.removesuffix("_mineru")
    ranked = sorted(candidates, key=lambda path: markdown_rank(path, output_stem))
    return ranked[0]


def markdown_rank(path: Path, output_stem: str) -> tuple:
    return (
        0 if path.name == f"{output_stem}.md" else 1,
        0 if "auto" in path.parts else 1,
        len(path.parts),
        len(str(path)),
    )


def locate_content_list(output_root: Path) -> Path | None:
    content_lists = locate_content_lists(output_root)
    return content_lists[0] if content_lists else None


def locate_content_lists(output_root: Path) -> list[Path]:
    preferred = [path for path in output_root.rglob("*_content_list_v2.json") if "images" not in path.parts]
    fallback = [path for path in output_root.rglob("*_content_list.json") if "images" not in path.parts]
    ordered = sorted(preferred, key=len_str) + sorted(fallback, key=len_str)
    deduped = []
    seen = set()
    for path in ordered:
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        deduped.append(path)
    return deduped


def locate_source_image_dirs(output_root: Path) -> list[Path]:
    canonical = (output_root / "images").resolve()
    image_dirs = []
    for path in output_root.rglob("*"):
        if path.is_dir() and path.name == "images" and path.resolve() != canonical:
            image_dirs.append(path.resolve())
    return sorted(image_dirs, key=str)


def collect_source_images(source_image_dirs: list[Path]) -> list[Path]:
    images = []
    for image_dir in source_image_dirs:
        for path in sorted(image_dir.iterdir(), key=lambda item: item.name):
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
                images.append(path.resolve())
    return images


def build_markdown_hints(markdown_path: Path) -> dict[str, dict]:
    lines = markdown_path.read_text().splitlines()
    hints: dict[str, dict] = {}
    i = 0
    while i < len(lines):
        refs = []
        j = i
        while j < len(lines):
            match = IMAGE_REF_RE.search(lines[j])
            if match:
                refs.append((match.group(1).strip(), j))
                j += 1
                continue
            if refs and not lines[j].strip():
                j += 1
                continue
            break

        if not refs:
            i += 1
            continue

        after_block = j
        lookahead = []
        k = after_block
        while k < len(lines) and len(lookahead) < 4:
            stripped = lines[k].strip()
            if stripped:
                lookahead.append(stripped)
            k += 1

        label_lines = []
        caption_line = ""
        for stripped in lookahead:
            if SUBFIGURE_LABEL_RE.match(stripped):
                label_lines.append(stripped)
                continue
            if is_caption_line(stripped):
                caption_line = stripped
                break

        caption_kind, caption_number, caption_rest = parse_caption(caption_line)
        for idx, (ref, line_no) in enumerate(refs, start=1):
            basename = Path(ref).name
            label_suffix = ""
            if len(refs) > 1:
                label_text = ""
                if idx - 1 < len(label_lines):
                    label_match = SUBFIGURE_LABEL_RE.match(label_lines[idx - 1])
                    if label_match:
                        label_text = label_match.group(2).strip()
                label_suffix = f"_part{idx}"
                context = label_text or caption_rest or "multi-part figure"
            else:
                context = caption_rest or caption_line or "image from markdown"

            hints[basename] = {
                "kind": caption_kind or "fig",
                "number": f"{caption_number}{label_suffix}" if caption_number else "",
                "page": None,
                "context": context,
                "match_basis": "markdown caption nearby" if caption_line else "markdown image reference",
                "line_no": line_no + 1,
            }
        i = max(j, i + 1)
    return hints


def build_content_hints(content_list_path: Path | list[Path] | None) -> dict[str, dict]:
    content_list_paths = normalize_content_list_paths(content_list_path)
    if not content_list_paths:
        return {}

    hints: dict[str, dict] = {}
    item_order = 0
    for path in content_list_paths:
        content = json.loads(path.read_text())
        for item, inferred_page in iter_content_items(content):
            item_order += 1
            image_ref = extract_content_image_ref(item)
            if not isinstance(image_ref, str) or not image_ref:
                continue

            basename = Path(image_ref).name
            kind = guess_kind_from_content_item(item)
            page = normalize_page_idx(item.get("page_idx"))
            if page is None:
                page = normalize_page_number(first_present(item.get("page"), item.get("page_no")))
            if page is None:
                page = inferred_page
            context, number, basis = extract_content_context(item, kind)
            existing = hints.get(basename, {})
            hints[basename] = {
                "kind": kind or existing.get("kind"),
                "number": number or existing.get("number", ""),
                "page": page if page is not None else existing.get("page"),
                "context": context or existing.get("context", ""),
                "match_basis": basis or existing.get("match_basis", ""),
                "order": item_order,
            }
    return hints


def normalize_content_list_paths(content_list_path: Path | list[Path] | None) -> list[Path]:
    if content_list_path is None:
        return []
    if isinstance(content_list_path, list):
        return content_list_path
    return [content_list_path]


def iter_content_items(content) -> Iterator[tuple[dict, int | None]]:
    if isinstance(content, list):
        for page_no, entry in enumerate(content, start=1):
            if isinstance(entry, dict):
                yield entry, None
                continue
            if isinstance(entry, list):
                for item in entry:
                    if isinstance(item, dict):
                        yield item, page_no
        return

    if not isinstance(content, dict):
        return

    for key in ("pages", "page_info", "content", "items", "blocks"):
        nested = content.get(key)
        if isinstance(nested, list):
            yield from iter_content_items(nested)
            return

    if isinstance(content.get("type"), str):
        yield content, None


def extract_content_image_ref(item: dict) -> str:
    payload = content_payload(item)
    image_source = first_present(
        item.get("img_path"),
        item.get("image_path"),
        payload.get("img_path"),
        payload.get("image_path"),
    )
    if isinstance(image_source, str) and image_source:
        return image_source

    nested_source = first_present(item.get("image_source"), payload.get("image_source"))
    if isinstance(nested_source, str):
        return nested_source
    if isinstance(nested_source, dict):
        value = first_present(nested_source.get("path"), nested_source.get("img_path"), nested_source.get("image_path"))
        if isinstance(value, str):
            return value
    return ""


def build_entries(
    output_root: Path,
    source_images: list[Path],
    markdown_hints: dict[str, dict],
    content_hints: dict[str, dict],
) -> list[dict]:
    numbered_counters: dict[tuple[str, int], int] = {}
    unknown_counters: dict[str, int] = {}
    rows = []
    for source_path in source_images:
        basename = source_path.name
        markdown_hint = markdown_hints.get(basename, {})
        content_hint = content_hints.get(basename, {})

        kind = markdown_hint.get("kind") or content_hint.get("kind") or "fig"
        page = content_hint.get("page") if content_hint.get("page") is not None else markdown_hint.get("page")
        context = markdown_hint.get("context") or content_hint.get("context") or "unmatched image"
        number = markdown_hint.get("number") or content_hint.get("number", "")

        if not number:
            if page is not None:
                numbered_counters[(kind, page)] = numbered_counters.get((kind, page), 0) + 1
                number = f"unnumbered_p{page}_{numbered_counters[(kind, page)]}"
            else:
                unknown_counters[kind] = unknown_counters.get(kind, 0) + 1
                number = f"unknown_{unknown_counters[kind]}"

        slug = slugify_context(kind, context)
        target_name = f"{kind}_{number}__{slug}.jpg"

        match_basis = first_non_empty(markdown_hint.get("match_basis"), content_hint.get("match_basis"), "manual review required")
        recommended = kind != "eq"

        rows.append(
            {
                "source_rel_path": path_posix(relative_path(source_path, output_root)),
                "source_abs_path": str(source_path),
                "target_name": target_name,
                "kind": kind,
                "number": number,
                "page": page,
                "context": context,
                "match_basis": match_basis,
                "recommended_for_downstream": recommended,
                "notes": "",
                "_sort_line": markdown_hint.get("line_no", 10**9),
                "_sort_content_order": content_hint.get("order", 10**9),
            }
        )

    rows.sort(
        key=lambda entry: (
            entry["_sort_line"],
            entry["_sort_content_order"],
            entry["page"] if entry["page"] is not None else 10**9,
            entry["source_rel_path"],
        )
    )
    dedupe_target_names(rows)
    for row in rows:
        row.pop("_sort_line", None)
        row.pop("_sort_content_order", None)
    return rows


def dedupe_target_names(entries: list[dict]) -> None:
    seen: dict[str, int] = {}
    for entry in entries:
        base_name = entry["target_name"].removesuffix(".jpg")
        count = seen.get(base_name, 0) + 1
        seen[base_name] = count
        if count > 1:
            entry["target_name"] = f"{base_name}_dup{count}.jpg"


def guess_kind_from_content_item(item: dict) -> str:
    payload = content_payload(item)
    item_type = str(item.get("type") or item.get("block_type") or "").lower()
    if item_type == "table" or item.get("table_caption") or payload.get("table_caption"):
        return "table"
    equation_text = first_present(item.get("text"), payload.get("text"), payload.get("content"))
    if item_type == "equation" or EQUATION_TAG_RE.search(str(equation_text or "")):
        return "eq"
    return "fig"


def extract_content_context(item: dict, kind: str) -> tuple[str, str, str]:
    payload = content_payload(item)
    if kind == "table":
        caption, basis = first_caption_with_basis(
            ("content_list table_caption", item.get("table_caption")),
            ("content_list table_caption", payload.get("table_caption")),
            ("content_list caption", item.get("caption")),
            ("content_list caption", payload.get("caption")),
        )
        number = parse_number_from_caption(caption)
        context = strip_caption_prefix(caption) or "table"
        return context, number, basis or "content_list table entry"

    if kind == "eq":
        text = normalize_caption(first_present(item.get("text"), payload.get("text"), payload.get("content")))
        number_match = EQUATION_TAG_RE.search(text)
        number = number_match.group(1).strip() if number_match else ""
        context = f"Equation ({number})" if number else "equation"
        return context, number, "content_list equation tag"

    text, basis = first_caption_with_basis(
        ("content_list image_caption", item.get("image_caption")),
        ("content_list image_caption", payload.get("image_caption")),
        ("content_list chart_caption", item.get("chart_caption")),
        ("content_list chart_caption", payload.get("chart_caption")),
        ("content_list caption", item.get("caption")),
        ("content_list caption", payload.get("caption")),
        ("content_list text", item.get("text")),
        ("content_list text", payload.get("text")),
    )
    number = parse_number_from_caption(text)
    context = strip_caption_prefix(text) or "figure"
    return context, number, basis or "content_list image entry"


def content_payload(item: dict) -> dict:
    payload = item.get("content")
    return payload if isinstance(payload, dict) else {}


def first_caption_with_basis(*candidates: tuple[str, object]) -> tuple[str, str]:
    for basis, value in candidates:
        caption = normalize_caption(value)
        if caption:
            return caption, basis
    return "", ""


def normalize_caption(value) -> str:
    if isinstance(value, list):
        parts = []
        for part in value:
            text = normalize_caption(part)
            if text:
                parts.append(text)
        return " ".join(" ".join(parts).split())
    if isinstance(value, dict):
        for key in ("content", "text"):
            text = normalize_caption(value.get(key))
            if text:
                return text
        return ""
    if isinstance(value, str):
        return " ".join(value.split())
    return ""


def normalize_page_idx(value) -> int | None:
    if isinstance(value, int):
        return value + 1
    if isinstance(value, str) and value.isdigit():
        return int(value) + 1
    return None


def normalize_page_number(value) -> int | None:
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def parse_caption(text: str) -> tuple[str, str, str]:
    match = CAPTION_PREFIX_RE.match(text) or CAPTION_SEARCH_RE.search(text)
    if not match:
        return "", "", text
    kind = "table" if match.group(1).lower().startswith("table") or match.group(1) == "表" else "fig"
    number = sanitize_number(match.group(2) or "")
    rest = match.group(3).strip() or text
    return kind, number, rest


def parse_number_from_caption(text: str) -> str:
    _, number, _ = parse_caption(text)
    return number


def is_caption_line(text: str) -> bool:
    return bool(CAPTION_PREFIX_RE.match(text))


def sanitize_number(text: str) -> str:
    cleaned = text.strip()
    cleaned = cleaned.replace(" ", "")
    cleaned = cleaned.replace("/", "_")
    cleaned = cleaned.replace("(", "")
    cleaned = cleaned.replace(")", "")
    return cleaned


def strip_caption_prefix(text: str) -> str:
    _, _, rest = parse_caption(text)
    return rest if rest != text else text


def slugify_context(kind: str, text: str) -> str:
    text = strip_caption_prefix(text)
    text = text.replace("≤", "le")
    text = text.replace("≥", "ge")
    text = unicodedata.normalize("NFKD", text)
    ascii_text = text.encode("ascii", "ignore").decode("ascii").lower()
    ascii_text = re.sub(r"[^a-z0-9]+", "_", ascii_text)
    ascii_text = re.sub(r"_+", "_", ascii_text).strip("_")
    if not ascii_text:
        return "equation" if kind == "eq" else "item"
    parts = ascii_text.split("_")
    return "_".join(parts[:8])


def validate_target_name(target_name: str) -> None:
    if not target_name.endswith(".jpg"):
        raise SystemExit(f"target file must end with .jpg: {target_name}")
    if "/" in target_name or "\\" in target_name:
        raise SystemExit(f"target file name must not contain path separators: {target_name}")


def move_or_convert_to_jpg(source_path: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source_path.suffix.lower() in {".jpg", ".jpeg"}:
        shutil.move(str(source_path), str(destination))
        return

    if sys.platform == "darwin" and shutil.which("sips"):
        result = subprocess.run(
            ["sips", "-s", "format", "jpeg", str(source_path), "--out", str(destination)],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise SystemExit(f"sips conversion failed for {source_path}: {result.stderr.strip()}")
        source_path.unlink()
        return

    try:
        from PIL import Image
    except ImportError as exc:  # pragma: no cover - optional fallback
        raise SystemExit(
            f"cannot convert non-jpg image without Pillow or sips: {source_path}"
        ) from exc

    with Image.open(source_path) as image:
        image.convert("RGB").save(destination, format="JPEG", quality=95)
    source_path.unlink()


def write_image_index(path: Path, rows: list[str], no_images: bool) -> None:
    if no_images:
        path.write_text("MinerU 未提取到图片。\n")
        return
    path.write_text("\n".join(rows) + "\n")


def cleanup_source_image_dirs(output_root: Path, target_images_dir: Path, source_dirs: set[Path]) -> None:
    for image_dir in sorted(source_dirs, key=lambda path: len(str(path)), reverse=True):
        if image_dir.resolve() == target_images_dir.resolve():
            continue
        if image_dir.exists():
            shutil.rmtree(image_dir)


def verify_single_images_dir(output_root: Path, target_images_dir: Path) -> None:
    dirs = sorted(path.resolve() for path in output_root.rglob("*") if path.is_dir() and path.name == "images")
    if dirs != [target_images_dir.resolve()]:
        raise SystemExit(f"expected only {target_images_dir}, found {dirs}")


def relative_path(path: Path, base: Path) -> str:
    return os.path.relpath(path.resolve(), base.resolve())


def len_str(path: Path) -> int:
    return len(str(path))


def path_posix(path: str) -> str:
    return path.replace("\\", "/")


def escape_pipes(text: str) -> str:
    return text.replace("|", "\\|")


def first_non_empty(*values: str) -> str:
    for value in values:
        if isinstance(value, str) and value:
            return value
    return ""


def first_present(*values):
    for value in values:
        if value is not None:
            return value
    return None


if __name__ == "__main__":
    raise SystemExit(main())

"""Short lived, bounded parser process. Never extract Office attachments to disk."""

import logging
import posixpath
import resource
import sys
from io import BytesIO
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

MAX_TEXT = 250_000


def require(condition: bool) -> None:
    if not condition:
        raise ValueError("invalid document")


def office(data: bytes, ext: str) -> str:
    main, root, kind = {
        "docx": ("word/document.xml", "document", "wordprocessingml.document"),
        "xlsx": ("xl/workbook.xml", "workbook", "spreadsheetml.sheet"),
        "pptx": ("ppt/presentation.xml", "presentation", "presentationml.presentation"),
    }[ext]
    with ZipFile(BytesIO(data)) as z:
        items = z.infolist()
        require(0 < len(items) <= 1500 and sum(i.file_size for i in items) <= 64_000_000)
        names = set(z.namelist())
        require(len({n.casefold() for n in names}) == len(items))
        require({main, "[Content_Types].xml", "_rels/.rels"} <= names)
        correct = linked = content = False
        body = ""
        for item in items:
            path = item.filename
            name = path.lower()
            require(not path.startswith("/") and "\\" not in path and ".." not in path.split("/"))
            require(item.compress_type in (ZIP_DEFLATED, ZIP_STORED) and not item.flag_bits & 1)
            require(
                item.file_size <= 32_000_000
                and item.file_size <= max(100000, item.compress_size * 200)
            )
            require(
                not any(
                    s in name
                    for s in (
                        "vba",
                        "activex",
                        "embedding",
                        "externalinks",
                        "externallinks",
                        "customui",
                        "macrosheet",
                        ".bin",
                        ".exe",
                        ".html",
                        ".svg",
                    )
                )
            )
            b = z.read(item)
            if not name.endswith((".xml", ".rels")):
                require(
                    item.is_dir()
                    or name.endswith((".jpeg", ".jpg", ".png", ".gif", ".bmp", ".emf", ".wmf"))
                )
                continue
            # Accept only UTF-8 XML without DTD. No URI is resolved.
            xml = b.decode("utf-8-sig")
            require("<!" + "doctype" not in xml.lower() and "\x00" not in xml)
            t = ET.fromstring(xml)
            if path == "[Content_Types].xml":
                require(
                    t.tag == "{http://schemas.openxmlformats.org/package/2006/content-types}Types"
                )
                require("macroenabled" not in xml.lower())
                correct = any(
                    n.get("PartName") == "/" + main
                    and n.get("ContentType")
                    == "application/vnd.openxmlformats-officedocument." + kind + ".main+xml"
                    for n in t
                )
            if name.endswith(".rels"):
                require(
                    t.tag
                    == "{http://schemas.openxmlformats.org/package/2006/relationships}Relationships"
                )
                for n in t:
                    target = n.get("Target", "")
                    require(
                        n.get("TargetMode", "Internal") == "Internal"
                        and ":" not in target
                        and not target.startswith("//")
                    )
                    dest = posixpath.normpath(
                        posixpath.join(posixpath.dirname(posixpath.dirname(path)), target)
                    ).lstrip("/")
                    require(dest in names)
                    if (
                        path == "_rels/.rels"
                        and dest == main
                        and n.get("Type", "").endswith("/officeDocument")
                    ):
                        linked = True
            if path == main:
                ns = {
                    "docx": "wordprocessingml",
                    "xlsx": "spreadsheetml",
                    "pptx": "presentationml",
                }[ext]
                require(t.tag == "{http://schemas.openxmlformats.org/" + ns + "/2006/main}" + root)
                if ext == "docx":
                    require(t.find("{*}body") is not None)
                    body = " ".join(
                        "".join((n.text or "") for n in p.iter() if n.tag.endswith("}t"))
                        for p in t.findall(".//{*}p")
                    )
                    content = True
            if (
                ext == "xlsx" and name.startswith("xl/worksheets/") and t.tag.endswith("}worksheet")
            ) or (ext == "pptx" and name.startswith("ppt/slides/") and t.tag.endswith("}sld")):
                content = True
            for n in t.iter():
                require(
                    n.tag.rsplit("}", 1)[-1].lower()
                    not in {
                        "oleobject",
                        "altchunk",
                        "ddelink",
                        "ddeitem",
                        "object",
                        "externalreference",
                    }
                )
                if n.tag.endswith(("}f", "}instrText")):
                    require(
                        not any(
                            s in (n.text or "").casefold()
                            for s in (
                                "dde",
                                "|",
                                "webservice",
                                "hyperlink",
                                "http:",
                                "https:",
                                "file:",
                                "includetext",
                                "includepicture",
                            )
                        )
                    )
        require(linked and correct and content)
        return body


def pdf(data: bytes) -> str:
    from pypdf import PdfReader
    from pypdf.generic import (
        ArrayObject,
        DictionaryObject,
        FloatObject,
        IndirectObject,
        NullObject,
        NumberObject,
    )

    require(data.startswith(b"%PDF-") and data.rstrip().endswith(b"%%EOF"))
    reader = PdfReader(BytesIO(data), strict=True)
    require(not reader.is_encrypted and 0 < len(reader.pages) <= 400)
    seen = set()
    pending: list[object] = [reader.trailer]
    while pending:
        node = pending.pop()
        if isinstance(node, IndirectObject):
            key = (node.idnum, node.generation)
            if key not in seen:
                seen.add(key)
                pending.append(node.get_object())
        elif isinstance(node, DictionaryObject):
            if "/OpenAction" in node:
                # A local PDF page destination is not an executable action.
                action = node["/OpenAction"]
                lengths = {
                    "/Fit": 0,
                    "/FitH": 1,
                    "/FitV": 1,
                    "/FitR": 4,
                    "/FitB": 0,
                    "/FitBH": 1,
                    "/FitBV": 1,
                    "/XYZ": 3,
                }
                if not isinstance(action, ArrayObject) or len(action) < 2:
                    raise ValueError("invalid PDF destination")
                ref = action[0]
                require(
                    isinstance(ref, IndirectObject)
                    and any(ref == page.indirect_reference for page in reader.pages)
                )
                require(lengths.get(str(action[1])) == len(action) - 2)
                require(
                    all(
                        isinstance(arg, (NullObject, FloatObject, NumberObject))
                        for arg in action[2:]
                    )
                )
            require(
                not set(node).intersection(
                    {
                        "/JS",
                        "/JavaScript",
                        "/AA",
                        "/EmbeddedFiles",
                        "/EF",
                        "/XFA",
                        "/RichMedia",
                        "/Launch",
                        "/URI",
                        "/AcroForm",
                    }
                )
            )
            require(
                str(node.get("/S", ""))
                not in (
                    "/Launch",
                    "/GoToR",
                    "/GoToE",
                    "/SubmitForm",
                    "/ImportData",
                    "/JavaScript",
                    "/Rendition",
                )
            )
            pending.extend(node.values())
        elif isinstance(node, ArrayObject):
            pending.extend(node)
    return " ".join(page.extract_text() for page in reader.pages)


def inspect(data: bytes, ext: str) -> str:
    if ext in {"jpg", "png"}:
        from PIL import Image

        with Image.open(BytesIO(data)) as im:
            require(
                im.format == ("JPEG" if ext == "jpg" else "PNG")
                and im.width * im.height <= 32_000_000
            )
            im.verify()
        with Image.open(BytesIO(data)) as im:
            im.load()
        return ""
    value = pdf(data) if ext == "pdf" else office(data, ext)
    require(len(value) <= MAX_TEXT and "\x00" not in value)
    return " ".join(value.split())


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_AS, (512_000_000, 512_000_000))
    resource.setrlimit(resource.RLIMIT_CPU, (6, 6))
    logging.disable(logging.CRITICAL)
    try:
        sys.stdout.buffer.write(inspect(sys.stdin.buffer.read(25_000_001), sys.argv[1]).encode())
    except Exception:
        sys.exit(2)

import io
import json
import os

from django.conf import settings

MAX_CHARS = 100_000  # keep prompts a sensible size


def extract_text(path, extension):
    if extension == "pdf":
        from pypdf import PdfReader

        reader = PdfReader(path)
        return "\n".join((page.extract_text() or "") for page in reader.pages).strip()
    if extension == "docx":
        import docx

        d = docx.Document(path)
        return "\n".join(p.text for p in d.paragraphs).strip()
    if extension in ("txt", "md", "csv"):
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read().strip()
    raise ValueError(f"Unsupported file type: .{extension}")


def build_prompt(task, instructions, text):
    text = text[:MAX_CHARS]
    if task == "summarize":
        ask = "Summarize this document in clear bullet points, then list any key dates, amounts and parties."
        if instructions:
            ask += f" Extra guidance: {instructions}"
    elif task == "extract":
        fields = [f.strip() for f in instructions.split(",") if f.strip()] or [
            "title",
            "date",
            "parties",
            "total_amount",
        ]
        ask = (
            "Extract these fields from the document and reply with ONLY a JSON object, "
            f"using null when a value is missing: {', '.join(fields)}"
        )
    elif task == "classify":
        cats = instructions or "invoice, contract, resume, receipt, letter, report, other"
        ask = (
            f"Classify this document into exactly one of: {cats}. "
            'Reply with ONLY JSON: {"category": "...", "confidence": 0-1, "reason": "..."}'
        )
    else:
        ask = instructions or "Describe this document."
    return f"{ask}\n\n<document>\n{text}\n</document>"


def run_ai(task, instructions, text):
    prompt = build_prompt(task, instructions, text)

    if not settings.ANTHROPIC_API_KEY:
        # Demo mode so the app works before you add an API key.
        return _mock_result(task, instructions, text)

    import anthropic

    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    msg = client.messages.create(
        model=settings.AI_MODEL,
        max_tokens=2000,
        system="You are a precise document-processing assistant. Follow the output format exactly.",
        messages=[{"role": "user", "content": prompt}],
    )
    out = "".join(block.text for block in msg.content if block.type == "text").strip()
    # Strip ```json fences if the model added them
    if out.startswith("```"):
        out = out.strip("`").removeprefix("json").strip()
    return out


def _mock_result(task, instructions, text):
    words = len(text.split())
    if task == "extract":
        fields = [f.strip() for f in instructions.split(",") if f.strip()] or ["title", "date"]
        return json.dumps({f: f"<demo value for {f}>" for f in fields}, indent=2)
    if task == "classify":
        return json.dumps({"category": "other", "confidence": 0.5, "reason": "Demo mode: no API key set."}, indent=2)
    return f"[Demo mode — add ANTHROPIC_API_KEY to .env for real AI output]\n\n• Document has {words} words.\n• First line: {text[:120]!r}"


# Fields we want for each section. The AI may add more if it finds them.
SECTION_FIELDS = {
    "invoice": ["vendor", "invoice_number", "invoice_date", "due_date", "subtotal", "tax", "total", "currency"],
    "receipt": ["merchant", "date", "total", "currency", "payment_method"],
    "contract": ["parties", "contract_type", "start_date", "end_date", "value", "renewal_terms"],
    "resume": ["full_name", "email", "phone", "current_title", "years_experience", "skills"],
    "bank_statement": [
        "bank",
        "account_holder",
        "account_number_last4",
        "period",
        "opening_balance",
        "closing_balance",
    ],
    "purchase_order": ["buyer", "supplier", "po_number", "date", "total", "currency"],
    "letter": ["from", "to", "date", "topic"],
    "report": ["title", "author", "date", "topic"],
    "other": ["title", "date", "people_or_companies"],
}


def auto_process(doc):
    from .models import CATEGORY_KEYS

    text = (doc.extracted_text or "")[:MAX_CHARS]
    if not text:
        doc.category, doc.processed = "other", True
        doc.save(update_fields=["category", "processed"])
        return doc

    if settings.ANTHROPIC_API_KEY:
        schema = "\n".join(f"- {k}: {', '.join(v)}" for k, v in SECTION_FIELDS.items())
        prompt = (
            f"1. Pick the category of this document from: {', '.join(CATEGORY_KEYS)}.\n"
            f"2. Extract the fields for that category (use null if missing). Fields per category:\n{schema}\n"
            "3. Write a 1-2 sentence summary.\n"
            'Reply with ONLY JSON: {"category": "...", "data": {...}, "summary": "..."}\n\n'
            f"<document>\n{text}\n</document>"
        )
        raw = run_ai("custom", prompt, "")  # prompt already contains the text
        result = _parse_json(raw)
    else:
        result = _mock_auto(text)

    cat = result.get("category", "other")
    doc.category = cat if cat in CATEGORY_KEYS else "other"
    doc.data = result.get("data") or {}
    doc.summary = result.get("summary", "")
    doc.processed = True
    doc.save(update_fields=["category", "data", "summary", "processed"])
    return doc


def file_into_category_folder(doc):
    from django.core.files.base import ContentFile

    from .models import Folder

    label = doc.get_category_display() or "Other"
    folder = Folder.get_or_make(doc.owner, "category", label)
    if doc.folder_id == folder.id:
        return doc
    old_file = doc.file
    name = os.path.basename(old_file.name)
    with old_file.open("rb") as f:
        content = f.read()
    old_name = old_file.name
    doc.folder = folder
    doc.file.save(name, ContentFile(content), save=False)
    doc.save(update_fields=["folder", "file"])
    if old_name != doc.file.name:
        doc.file.storage.delete(old_name)
    return doc


def _parse_json(raw):
    raw = raw.strip()
    start, end = raw.find("{"), raw.rfind("}")
    try:
        return json.loads(raw[start : end + 1])
    except (ValueError, TypeError):
        return {"category": "other", "data": {}, "summary": raw[:500]}


def _mock_auto(text):
    import re

    t = text.lower()
    rules = [
        ("invoice", "invoice"),
        ("receipt", "receipt"),
        ("agreement", "contract"),
        ("contract", "contract"),
        ("curriculum vitae", "resume"),
        ("resume", "resume"),
        ("experience", "resume"),
        ("statement", "bank_statement"),
        ("purchase order", "purchase_order"),
        ("dear ", "letter"),
        ("report", "report"),
    ]
    cat = next((c for word, c in rules if word in t), "other")
    money = re.findall(r"[$€£৳]\s?[\d,]+(?:\.\d{2})?", text)
    dates = re.findall(r"\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4}", text)
    data = {f: None for f in SECTION_FIELDS[cat]}
    for key in ("total", "value"):
        if key in data and money:
            data[key] = money[-1]
    for key in ("invoice_date", "date", "start_date"):
        if key in data and dates:
            data[key] = dates[0]
    return {"category": cat, "data": data, "summary": "[Demo mode] " + text[:150].replace("\n", " ")}


def result_to_docx(job):
    import docx

    d = docx.Document()
    d.add_heading(f"{job.get_task_display()}: {job.document.title}", level=1)
    try:
        data = json.loads(job.result)
        if isinstance(data, dict):
            table = d.add_table(rows=0, cols=2)
            table.style = "Light Grid Accent 1"
            for k, v in data.items():
                row = table.add_row().cells
                row[0].text, row[1].text = str(k), str(v)
        else:
            d.add_paragraph(json.dumps(data, indent=2))
    except (ValueError, TypeError):
        for line in job.result.splitlines():
            d.add_paragraph(line)
    buf = io.BytesIO()
    d.save(buf)
    buf.seek(0)
    return buf

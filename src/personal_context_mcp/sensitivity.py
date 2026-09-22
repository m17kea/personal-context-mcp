"""Local, whole-file export triage with readable text as the normal case.

These deterministic indicators are a review aid, not a semantic privacy proof.
An ordinary result means no supported indicator was found in these exact bytes.
Callers must preserve reviewed decisions, apply the strongest decision to every
representation of a source, and bind any export plan to the reviewed revision.
No result includes excerpts, paths, matched values, or other source content.
"""

import json
import os
from pathlib import Path
import re

from .memory_io import open_regular


MAX_TEXT_BYTES = 8 * 1024 * 1024

_PRIVATE_KEY = re.compile(
    r"-----BEGIN[\t ]+(?:(?:RSA|DSA|EC|OPENSSH|ENCRYPTED)[\t ]+)?PRIVATE[\t ]+KEY-----"
    r"|AGE-SECRET-KEY-[0-9A-Z]+", re.I)
_PROVIDER_TOKEN = re.compile(
    r"(?<![A-Za-z0-9_])(?:"
    r"gh[pousr]_[A-Za-z0-9]{20,255}"
    r"|github_pat_[A-Za-z0-9_]{30,255}"
    r"|sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,255}"
    r"|xox[baprs]-[A-Za-z0-9-]{20,255}"
    r"|(?:AKIA|ASIA)[A-Z0-9]{16}"
    r"|AIza[A-Za-z0-9_-]{35}"
    r"|ya29\.[A-Za-z0-9_-]{20,255}"
    r")(?![A-Za-z0-9_])")
_JWT = re.compile(r"(?<![A-Za-z0-9_])eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{16,}(?![A-Za-z0-9_])")
_SECRET_ASSIGNMENT = re.compile(
    r"\b(?:password|passwd|pwd|api[_-]?key|access[_-]?token|refresh[_-]?token|"
    r"client[_-]?secret|aws[_-]?secret[_-]?access[_-]?key|secret[_-]?key)\b"
    r"[\"']?\s*[:=]\s*(?:\"([^\"\r\n]{0,1024})\"|'([^'\r\n]{0,1024})'|([^\s,\]}#;]{1,1024}))", re.I)
_BEARER = re.compile(r"\bauthorization[\"']?\s*[:=]\s*[\"']?Bearer[\t ]+([A-Za-z0-9._~+/-]{12,}=*)", re.I)
_PLACEHOLDERS = frozenset({
    "none", "null", "true", "false", "undefined", "str", "bytes", "string",
    "value", "secret", "token", "password", "redacted", "placeholder", "example",
    "changeme", "change-me", "change_me", "replace-me", "replace_me", "todo",
    "optional[str]", "...", "***", "****", "*****", "******", "xxxxxxxx",
})
_CREDENTIAL_NAMES = frozenset({
    ".env", ".netrc", "_netrc", "auth.json", "credentials", "credentials.json",
    "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "id_ed448",
})

_EXPLICIT_FIELD = re.compile(
    r"(?im)^\s*(?:pc_sensitivity|sensitivity|classification)\s*:\s*[\"']?"
    r"(?:private|sensitive|confidential|restricted)[\"']?\s*(?:#.*)?$")
_EXPLICIT_MARKER = re.compile(
    r"(?im)^\s*(?:#{1,6}\s+)?(?:\[(?:private|sensitive|confidential)\]|"
    r"<!--\s*(?:private|sensitive|confidential)\s*-->|PRIVATE|CONFIDENTIAL)\s*$"
    r"|\b(?:keep\s+(?:this|the following)(?:\s+(?:chat|conversation|note|message|details|information))?\s+(?:private|confidential)|"
    r"(?:this(?: (?:content|chat|conversation|note|message|information))?|the following)\s+"
    r"(?:is|should (?:be|remain)|must (?:be|remain))\s+(?:private|confidential|sensitive)|"
    r"keep\s+this\s+(?:between us|to yourself)|"
    r"(?:don['’]t|do not)\s+share\s+this(?:\s+(?:chat|conversation|note|message|information))?|"
    r"(?:treat|mark)\s+this(?:\s+(?:chat|conversation|note|message|information))?\s+(?:as\s+)?(?:private|confidential|sensitive)|"
    r"for\s+my\s+eyes\s+only)\b")
_PERSONAL_FINANCE = re.compile(
    r"\b(?:my|our)\s+(?:annual\s+|monthly\s+|net\s+|gross\s+)?"
    r"(?:salary|income|earnings|pension|mortgage|rent|savings|debt|net worth|"
    r"bank balance|bank account|credit card|tax return|tax bill|investment portfolio)\b"
    r"|\bI\s+(?:earn|owe)\s+(?:[£$€]|\d)"
    r"|\b(?:salary|take[- ]home pay|mortgage balance|bank balance|net worth|"
    r"pension balance|invoice total|tax bill)\s*(?:is|was|of|:|=)?\s*[£$€]?\s*\d"
    r"|\b(?:bank account|account number|sort code|IBAN|credit card number)\s*[:=]\s*[A-Z]{0,2}[\d -]{4,}", re.I)
_FINANCIAL_RECORD = re.compile(
    r"\b(?:(?:closing|opening|available|current|statement|outstanding) balance|"
    r"balance brought forward|portfolio value|net income|taxable income|gross pay|"
    r"net pay|interest paid|total (?:assets|liabilities))\s*[:=]?\s*[£$€]?\s*\d[\d,.]*"
    r"|\b(?:sort code|routing number)\s*[:=]?\s*\d[\d -]{5,11}\b", re.I)
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]){11,30}\b")
_PERSONAL_MEDICAL = re.compile(
    r"\b(?:I|I've|I have|I was|I am|I'm|my (?:partner|wife|husband|child|son|daughter|mother|father))\s+"
    r"(?:(?:have|has|had|was|am|been|got|recently|just)\s+){0,3}"
    r"(?:diagnosed (?:with|as)|tested positive for|prescribed|hospitali[sz]ed|"
    r"pregnant|HIV[- ]positive|suicidal)\b"
    r"|\b(?:my|our)\s+(?:diagnosis|medical history|medical record|medication|"
    r"prescription|blood pressure|blood test|cancer|diabetes|depression|anxiety|fertility treatment)\b"
    r"|\bI\s+(?:have|suffer from|was treated for)\s+(?:clinical\s+)?"
    r"(?:cancer|diabetes|depression|bipolar disorder|PTSD|HIV|AIDS|asthma|"
    r"epilepsy|an eating disorder|anxiety disorder)\b"
    r"|\b(?:blood pressure|HbA1c|patient (?:id|number))\s*[:=]\s*\d"
    r"|\b(?:my doctor|my therapist|my psychiatrist)\s+(?:said|says|told|diagnosed|prescribed)\b"
    r"|\b(?:prescription|medication)\s*[:=]\s*[A-Za-z-]+\s+\d+\s*(?:mg|mcg|ml)\b"
    r"|\bI\s+(?:take|am taking|was prescribed)\s+(?:[A-Za-z-]+\s+)?\d+(?:\.\d+)?\s*(?:mg|mcg|ml)\b", re.I)
_PATIENT_RECORD = re.compile(r"\bpatient\s*[:=]\s*\S+", re.I)
_DIAGNOSIS_RECORD = re.compile(r"\b(?:diagnosis|prescribed|symptoms|treatment)\s*[:=]\s*\S+", re.I)
_CLINICAL_DETAIL = re.compile(
    r"\bdiagnosis\s*[:=]\s*(?:hypertension|asthma|diabetes|cancer|depression|"
    r"bipolar|epilepsy|pneumonia|arthritis|PTSD|HIV|autism|ADHD|migraine|infection)\b"
    r"|\b(?:TSH|serum glucose|HbA1c|haemoglobin|hemoglobin|LDL|HDL|"
    r"creatinine|eGFR)\s*[:=]\s*\d+(?:\.\d+)?\b"
    r"|\b(?:continue|prescribed|take)\s+[A-Za-z-]+\s+\d+(?:\.\d+)?\s*"
    r"(?:mg|mcg|ml)\s+(?:daily|weekly|twice|once|every|at night)\b"
    r"|\bmy\s+(?:partner|wife|husband|child|son|daughter|mother|father)\s+"
    r"(?:has|had|was treated for)\s+(?:cancer|diabetes|depression|bipolar disorder|"
    r"PTSD|HIV|asthma|epilepsy|anxiety disorder)\b", re.I)
_PERSONAL_SYMPTOMS = re.compile(
    r"\bmy\s+(?:(?:left|right|upper|lower)\s+)?"
    r"(?:knee|ankle|wrist|arm|leg|shoulder|head|back|chest|stomach|abdomen|throat|eye|ear|tooth)\s+"
    r"(?:hurts|aches|pain|is (?:hurting|aching|swollen|painful)|has been (?:hurting|aching))\b"
    r"|\b(?:I|my (?:partner|wife|husband|child|son|daughter|mother|father))\s+"
    r"(?:have|has|had|developed|am experiencing|is experiencing)\s+"
    r"(?:(?:a|an|persistent|severe|recurring|high|bad)\s+){0,3}"
    r"(?:fever|rash|cough|migraine|headache|dizziness|nausea|numbness|chest pain|"
    r"stomach pain|back pain|sore throat|shortness of breath|heart palpitations)\b"
    r"|\bI['’]ve\s+(?:got|had|developed)\s+(?:(?:a|an|persistent|severe|high|bad)\s+){0,3}"
    r"(?:fever|rash|cough|migraine|headache|nausea|chest pain|sore throat)\b"
    r"|\bI\s+(?:feel|am feeling)\s+(?:dizzy|nauseous|faint)\b"
    r"|\bI\s+(?:injured|broke|sprained|fractured|dislocated|hurt)\s+my\s+"
    r"(?:(?:left|right|upper|lower)\s+)?(?:knee|ankle|wrist|arm|leg|shoulder|back|hip|finger|foot)\b"
    r"|\bI(?:['’]m| am)\s+(?:vomiting|bleeding|coughing up blood)\b"
    r"|\bI\s+(?:can['’]t|cannot)\s+breathe\b"
    r"|\bmy\s+(?:symptoms|mental health|health condition)\s+(?:are|is|have|has|include)\b", re.I)
_INTIMATE_DETAILS = re.compile(
    r"\b(?:my|our)\s+(?:sex life|sexual orientation|sexual history|sexual preference|"
    r"libido|erection|orgasm|fetish|kink|affair|infidelity|intimate relationship)\b"
    r"|\b(?:I|we)\s+(?:had sex|have sex|masturbat\w*|slept with|am attracted to|"
    r"was sexually assaulted|was raped)\b"
    r"|\bI\s+(?:am|identify as)\s+(?:gay|lesbian|bisexual|asexual|pansexual|transgender)\b"
    r"|\bmy\s+(?:partner|wife|husband|boyfriend|girlfriend)\s+(?:cheated|is cheating|had an affair|abuses me)\b"
    r"|\bmy\s+(?:marriage|relationship)\s+(?:is|was)\s+(?:falling apart|abusive|sexless)\b", re.I)


def _result(sensitivity, *reasons):
    return {"sensitivity": sensitivity, "reasons": sorted(set(reasons))}


def _literal_secret(value, *, quoted):
    value = value.strip()
    lowered = value.lower()
    if not value or lowered in _PLACEHOLDERS or set(value) <= {"*", "x", "X"}:
        return False
    if re.fullmatch(r"[<\[].*[>\]]", value):
        return False
    if (value.startswith(("$", "%", "{{"))
            or re.fullmatch(r"(?:your|example|dummy|placeholder)[-_ ].*", lowered)):
        return False
    if not quoted and (
            re.fullmatch(r"[a-z_][a-z0-9_]*[.\[(].*", lowered)
            or lowered in {"arguments", "args", "config", "api_key", "access_token", "refresh_token"}
            or re.fullmatch(r"(?:supplied|provided|input|current|user)_(?:password|token|key|secret)", lowered)):
        return False
    return True


def _valid_iban(text):
    for match in _IBAN.finditer(text):
        value = match.group().replace(" ", "")
        # The checksum avoids treating arbitrary identifiers as bank details.
        if not 15 <= len(value) <= 34:
            continue
        reordered = value[4:] + value[:4]
        digits = "".join(str(ord(char) - 55) if char.isalpha() else char for char in reordered)
        if int(digits) % 97 == 1:
            return True
    return False


def _texts(text):
    """Also inspect decoded JSON strings, including Unicode-escaped secrets."""
    yield text
    if not text.lstrip().startswith(("{", "[")):
        return
    try:
        document = json.loads(text)
    except (ValueError, RecursionError):
        return
    pending = [document]
    while pending:
        item = pending.pop()
        if isinstance(item, str):
            yield item
        elif isinstance(item, dict):
            for key, value in item.items():
                if (key in {"pc_sensitivity", "sensitivity", "classification"}
                        and isinstance(value, str)
                        and value.lower() in {"private", "sensitive", "confidential", "restricted"}):
                    yield "pc_sensitivity: sensitive"
                if isinstance(key, str) and isinstance(value, str):
                    # Decoded credential keys and values must remain associated.
                    yield f"{key}: {json.dumps(value, ensure_ascii=False)}"
                pending.append(value)
        elif isinstance(item, list):
            pending.extend(item)


def classify_bytes(data):
    """Classify bounded UTF-8 bytes; secret exclusion always takes precedence.

    Unknown binaries and oversize input require separate review and are excluded
    from this readable exporter. The caller can retain its existing encrypted
    checkpoint without republishing such artifacts as ordinary files.
    """
    if not isinstance(data, bytes):
        raise TypeError("Classification requires bytes")
    if len(data) > MAX_TEXT_BYTES:
        return _result("exclude", "text-size-limit")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return _result("exclude", "binary-review-required")
    if re.search(r"[\x00-\x08\x0b-\x1f\x7f]", text):
        return _result("exclude", "binary-review-required")
    sensitive = set()
    credentials = set()
    for candidate in _texts(text):
        if _PRIVATE_KEY.search(candidate):
            credentials.add("private-key-material")
        if _PROVIDER_TOKEN.search(candidate) or _JWT.search(candidate):
            credentials.add("credential-token")
        if (_BEARER.search(candidate)
                or any(_literal_secret(next(group for group in match.groups() if group is not None),
                                       quoted=match.group(3) is None)
                       for match in _SECRET_ASSIGNMENT.finditer(candidate))):
            credentials.add("credential-assignment")
        if _EXPLICIT_FIELD.search(candidate) or _EXPLICIT_MARKER.search(candidate):
            sensitive.add("explicit-private-marker")
        if _PERSONAL_FINANCE.search(candidate) or _FINANCIAL_RECORD.search(candidate) or _valid_iban(candidate):
            sensitive.add("financial-details")
        if (_PERSONAL_MEDICAL.search(candidate) or _CLINICAL_DETAIL.search(candidate)
                or _PERSONAL_SYMPTOMS.search(candidate)
                or (_PATIENT_RECORD.search(candidate) and _DIAGNOSIS_RECORD.search(candidate))):
            sensitive.add("medical-details")
        if _INTIMATE_DETAILS.search(candidate):
            sensitive.add("intimate-details")
    if credentials:
        return _result("exclude", *credentials)
    if sensitive:
        return _result("sensitive", *sensitive)
    return _result("ordinary", "no-supported-sensitive-indicator")


def classify_file(path):
    """Read one regular, non-symlinked, single-link file without exposing it.

    A source that changes during the read is excluded. Callers still need a hash
    or equivalent revision binding to prevent change between planning and export.
    """
    name = Path(path).name.lower()
    if name in _CREDENTIAL_NAMES or name.endswith((".agekey", ".p12", ".pfx")):
        return _result("exclude", "credential-file")
    try:
        with open_regular(path) as stream:
            before = os.fstat(stream.fileno())
            if before.st_nlink != 1:
                return _result("exclude", "hardlink-refused")
            if before.st_size > MAX_TEXT_BYTES:
                return _result("exclude", "text-size-limit")
            data = stream.read(MAX_TEXT_BYTES + 1)
            after = os.fstat(stream.fileno())
            fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_nlink")
            if any(getattr(before, key) != getattr(after, key) for key in fields):
                return _result("exclude", "source-changed-during-read")
    except (OSError, ValueError):
        return _result("exclude", "file-boundary-refused")
    return classify_bytes(data)

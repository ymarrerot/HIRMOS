"""Shared governance record interpretation for the validator and collaboration admission.

Reads existing records only. No command routing, validation invocation, mutation,
worker execution, or human-origin attestation. Callers own their respective
boundary conditions and distinguish active from historical records.
"""
from datetime import datetime
from pathlib import Path
import json
import re

def _md_plain(cell: str) -> str:
    return cell.strip().strip('`*').strip()

def _md_content(text: str) -> str:
    """Text without fenced code blocks and HTML comments: examples are not records."""
    kept = []
    fence = None
    example_level = None
    for line in re.sub(r'<!--.*?-->', '', text, flags=re.S).splitlines():
        marker = re.match(r'^ {0,3}(`{3,}|~{3,})(.*)$', line)
        if fence is None:
            if marker:
                fence = (marker.group(1)[0], len(marker.group(1)))
            else:
                heading = re.match(r'^(#{1,6})[ \t]+(.+)', line)
                if heading and (example_level is None or len(heading[1]) <= example_level):
                    example_level = len(heading[1]) if re.match(r'Examples?\b', heading[2], re.I) else None
                if example_level is None:
                    kept.append(line)
        elif marker and marker.group(1)[0] == fence[0] and len(marker.group(1)) >= fence[1] and not marker.group(2).strip():
            fence = None
    return '\n'.join(kept)

def _md_section_records(text: str, title: str) -> list:
    """(heading line index, suffix, body) for each section whose heading is ``title``.

    The heading may carry a numbering or PROD-L prefix and a delimited suffix
    (`Title — note`). A heading that merely mentions the title does not match."""
    lines = _md_content(text).splitlines()
    wanted = title.lower()
    sections = []
    i = 0
    while i < len(lines):
        match = re.match(r'^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$', lines[i])
        suffix = None
        if match:
            heading = re.sub(r'^(?:(?:\d+(?:\.\d+)*[.)]?|PROD-[A-Za-z0-9.]+)[ \t]+)+', '', re.sub(r'[`*]', '', match.group(2)).strip())
            rest = heading[len(wanted):]
            if heading.lower().startswith(wanted) and (not rest.strip() or re.match(r'[ \t]*[—–(:-]', rest)):
                suffix = rest
        if suffix is None:
            i += 1
            continue
        level = len(match.group(1))
        j = i + 1
        while j < len(lines):
            nxt = re.match(r'^(#{1,6})[ \t]+\S', lines[j])
            if nxt and len(nxt.group(1)) <= level:
                break
            j += 1
        sections.append((i, suffix, '\n'.join(lines[i + 1:j])))
        i = j
    return sections

def _md_titled_sections(text: str, title: str) -> list:
    return [(suffix, body) for _index, suffix, body in _md_section_records(text, title)]

def _md_sections(text: str, title: str) -> list:
    return [body for _suffix, body in _md_titled_sections(text, title)]

def _md_fields(text: str, label: str) -> list:
    """Values of every whole-line `Label: value` field (bullet and emphasis tolerant)."""
    return re.findall(rf'(?im)^ {{0,3}}(?:[-*+][ \t]+)?[`*]*{re.escape(label)}[`*]*[ \t]*:[`*]*[ \t]*(.*)$', text)


_ALLOWED_BOOTSTRAP_BASIS = frozenset({
    'ANSWERED_FROM_CURRENT_ARTIFACTS',
    'ANSWERED_FROM_ARCHIVED_PROJECT_HISTORY',
    'ANSWERED_FROM_CORE_PROTOCOLS',
    'ANSWERED_FROM_CURRENT_AND_ARCHIVED_SOURCES',
    'ANSWERED_FROM_CURRENT_AND_CORE_SOURCES',
})
_BOOTSTRAP_SHORTCUTS = (
    r'REVALIDATED_FROM_ARCHIVED_BOOTSTRAP', r'same as previous session',
    r'see prior session', r'satisfied from chat context', r'chat memory',
    r'compressed chat summar(?:y|ies)', r'prior model memory', r'unstated recollection',
    r'recovered from archived bootstrap', r'revalidated from archived bootstrap',
)
_BOOTSTRAP_ARCHIVE_ANSWER = re.compile(r'(?:_hirmos/)?system/history/sessions/[^\s`<>|]+/bootstrap/BOOTSTRAP_REPORT\.md', re.I)


def _bootstrap_answer_problems(report: str) -> list:
    """Mechanical completeness of the *owned* quiz answers, not proof of reads.

    Accept the numbered Q/decimal blocks and the historical bare quiz form.
    Instructions, examples and restrictions outside the answers are not sources.
    Do not try to decide arbitrary natural-language claims of source usage.
    """
    text = _md_content(report)
    sections = _md_sections(text, 'Bootstrap Discipline Answers')
    lead = r'^ {0,3}(?:#{1,6}[ \t]+)?(?:\*\*|__)?'
    q_pattern = re.compile(lead + r'Q(\d{1,2})\b[^\n]*$', re.M | re.I)
    n_pattern = re.compile(lead + r'(\d{1,2})[.)][ \t]+[^\n]*$', re.M)
    if len(sections) == 1:
        body = sections[0]
    elif not sections and (q_pattern.match(text.lstrip('\n')) or n_pattern.match(text.lstrip('\n'))):
        # Observed old reports consist of bare quiz blocks, not arbitrary
        # fields scraped from other sections of a structured report.
        body = text
    else:
        return ['requires one Bootstrap Discipline Answers section']
    questions = list(q_pattern.finditer(body)) or list(n_pattern.finditer(body))
    by_number = {}
    for i, question in enumerate(questions):
        number = int(question[1])
        end = questions[i+1].start() if i+1 < len(questions) else len(body)
        # Stop at the next unrelated heading: fields there do not belong to
        # the question. Nested examples and fenced code were removed above.
        answer_block = re.split(r'(?m)^#{1,6}[ \t]+', body[question.end():end], maxsplit=1)[0]
        by_number.setdefault(number, []).append(answer_block)
    problems = []
    for i in range(1,17):
        blocks = by_number.get(i, [])
        if not blocks:
            problems.append(f'missing Q{i} full answer')
            continue
        if len(blocks) != 1:
            problems.append(f'Q{i} duplicate question blocks')
            continue
        fields = {label: _md_fields(blocks[0], label) for label in ('Answer','Source','Answer basis')}
        # An answer may legitimately begin with a control status such as
        # PENDING. Only empty/unfilled answer values, not words that begin a
        # substantive answer, are invalid here.
        def unfilled(label, value):
            if label == 'Source':
                return _is_placeholder(value, or_negative=True)
            return bool(re.fullmatch(r'(?i)(?:|<[^>]*>|[-—–?.]+|tbd|todo|unknown)', _md_plain(value)))
        invalid = [label for label, values in fields.items() if len(values) != 1 or unfilled(label, values[0])]
        if invalid:
            problems.append(f'Q{i} does not include Answer/Source/Answer basis exactly once with concrete values: {", ".join(invalid)}')
            continue
        answer, source, basis = (_md_plain(fields[label][0]) for label in ('Answer','Source','Answer basis'))
        # A Source field names actual sources, unlike an answer explaining
        # what is prohibited. Check forbidden references there, and reject
        # explicit substitute answers, not ordinary explanatory mentions.
        for pattern in _BOOTSTRAP_SHORTCUTS:
            # A bare source label is not an answer; ordinary statements about
            # that source are permitted. Explicit substitute phrases denote
            # the answer's claimed provenance when used as its opening value.
            source_label = pattern in ('chat memory','compressed chat summar(?:y|ies)','prior model memory','unstated recollection')
            substitute = (re.fullmatch(pattern + r'[.!]?', answer, re.I)
                          or re.match(r'(?i)^(?:i\s+used|i\s+answered\s+from|answered?\s+from|based on|from|using)\s+(?:' + pattern + r')(?=$|[\s.,;:])', answer)
                          or (not source_label and re.fullmatch(pattern + r'(?:\s+(?:for details|for the answer))?[.!]?', answer, re.I)))
            if re.search(pattern, source, re.I) or substitute:
                problems.append(f'Q{i} uses forbidden memory/prior-bootstrap shortcut: {pattern}')
        if _BOOTSTRAP_ARCHIVE_ANSWER.search(source) or (re.match(r'(?i)^see\s+', answer) and _BOOTSTRAP_ARCHIVE_ANSWER.search(answer)):
            problems.append(f'Q{i} cites archived bootstrap as answer source')
        if re.fullmatch(r'(?i)(?:memory|chat context|prior session|previous session|archived bootstrap(?: report)?|prior bootstrap(?: report)?)[.!]?', source):
            problems.append(f'Q{i} uses forbidden memory/prior-bootstrap shortcut: non-durable source label')
        if basis not in _ALLOWED_BOOTSTRAP_BASIS:
            problems.append(f'Q{i} has invalid answer basis labels: {basis!r}')
    if set(by_number) - set(range(1,17)):
        problems.append('unexpected quiz question number')
    return problems

_IU_GATE_ID = 'IU_EXECUTION_AUTHORIZED'

_IU_GATE_RECORD_HEADING = 'IU Planning / IU Execution Boundary Record'

_IU_GATE_STATUSES = ('PENDING', 'PASS', 'BLOCKED', 'NOT_APPLICABLE')

_IU_AUTHORIZATION_PASS_TYPE = 'IU_EXECUTION_AUTHORIZATION'

_IU_PLANNING_PASS_TYPES = ('ACCEPTANCE_ONLY', 'SCOPE_AMENDMENT')

_IU_PASS_TYPES = (
    'ACCEPTANCE_ONLY', 'INITIAL_IMPLEMENTATION', 'IU_EXECUTION_AUTHORIZATION', 'CORRECTIVE_PASS', 'SCOPE_AMENDMENT',
    'VALIDATION_ONLY', 'ROUTE_BACK', 'CLOSE_PREPARATION', 'BLOCKED',
)

_MD_TOKEN_END = r'(?![A-Za-z0-9_])'

_MD_NOTE_START = r'[ \t]*(?:[—–;:,(]|-[ \t])'

_IU_CONTRADICTING_RESULTS = (
    'NEEDS_USER_DECISION', 'PENDING', 'BLOCKED_FAIL_CLOSED', 'DECLINED', 'REJECTED', 'DENIED',
)

def _md_row_cells(line: str):
    if re.match(r'^(?: {4,}|\t)', line):
        return None
    stripped = line.strip()
    if not stripped.startswith('|'):
        return None
    stripped = stripped[1:]
    if stripped.endswith('|') and not stripped.endswith('\\|'):
        stripped = stripped[:-1]
    return [cell.strip() for cell in re.split(r'(?<!\\)\|', stripped)]

def _md_tables(text: str) -> list:
    """(lower-cased header cells, data rows) for each pipe table that has a separator row."""
    tables = []
    block = []
    for line in text.splitlines() + ['']:
        cells = _md_row_cells(line)
        if cells is not None:
            block.append(cells)
            continue
        if len(block) >= 2 and block[1] and all(re.fullmatch(r':?-+:?', cell) for cell in block[1]):
            tables.append(([_md_plain(cell).lower() for cell in block[0]], block[2:]))
        block = []
    return tables

def _named_cell(header, cells, name):
    """None for a missing/ambiguous column, empty string for an absent value."""
    if header.count(name) != 1:
        return None
    index = header.index(name)
    return _md_plain(cells[index]) if index < len(cells) else ''

def _owner_tables(text, title):
    for body in _md_sections(text, title):
        yield from _md_tables(re.split(r'(?m)^#{1,6}[ \t]+', body, maxsplit=1)[0])

def _leading_token(cell: str) -> str:
    match = re.match(r'[A-Z][A-Z0-9_]*' + _MD_TOKEN_END, _md_plain(cell))
    return match.group(0) if match else ''

def _is_placeholder(value: str, *, or_negative: bool = False) -> bool:
    """Empty, dash, `<unfilled>` or to-be-decided text; with ``or_negative`` also `n/a`, `none`, `no …`, `not …`."""
    text = _md_plain(value)
    if not text or re.fullmatch(r'<[^>]*>|[-—–?.]+|(?i:tbd|todo|unknown|pending\b.*)', text):
        return True
    return bool(or_negative and re.fullmatch(r'(?i)(?:n/?a|none|no|not)\b.*', text))

def _leading_status(cell: str, permitted, *, approving=None) -> tuple:
    """(status, problem). The value must begin with one permitted upper-case value
    and must not be an unfilled `A / B` or `A | B` list.

    ``approving`` names the value that grants something. A note after it must be
    delimited (`PASS — note`, `PASS (note)`) and must not name another status or
    a negation, so an approval is never read out of a hedged cell."""
    raw = _md_plain(cell)
    if not raw or raw in {'-', '—', '–'}:
        return None, 'has a blank status'
    lead = _leading_token(raw)
    if lead not in permitted:
        return None, f'status {raw[:60]!r} does not begin with a permitted value ({" / ".join(permitted)})'
    note = raw[len(lead):]
    if {token for token in re.findall(r'[|/][ \t]*`?([A-Z][A-Z0-9_]*)\b', note) if token in permitted and token != lead}:
        return None, f'status {raw[:60]!r} names more than one permitted value (unfilled)'
    if lead == approving and note.strip():
        if not re.match(_MD_NOTE_START, note):
            return None, f'status {raw[:60]!r} has text after {lead} that is not a delimited note'
        other = [value for value in permitted if value != lead and re.search(r'(?i)\b' + value.replace('_', '[_ ]') + r'\b', note)]
        if other or re.search(r"(?i)\b(?:not|pending|awaiting|unconfirmed|tbd|todo)\b|n't|\?", note):
            return None, f'status {raw[:60]!r} has a note that names another status or a negation (ambiguous)'
    return lead, None

def _session_state_value(session_dir, key: str, name: str = 'SESSION_STATE.json'):
    try:
        return json.loads((session_dir / name).read_text(errors='ignore')).get(key)
    except Exception:
        return None

def _material_start_evidence(ledger_text: str) -> list:
    """Lines of the Material Edit Start Record that record a started edit.

    PROD-L8.24 requires the record to exist before edits, so the reserved record
    is not start evidence: every line of it is a `…: NOT_STARTED` or
    `… started: NO` field whose note names no start. Any other content is start
    evidence, including text appended to or beside a reserved line."""
    records = [[suffix] + body.splitlines() for suffix, body in _md_titled_sections(ledger_text, 'Material Edit Start Record')]
    lines = _md_content(ledger_text).splitlines()
    for index, line in enumerate(lines):  # the record written as a bold line instead of a heading
        marker = re.match(r'^ {0,3}(?:[-*+][ \t]+)?\*\*Material Edit Start Record\*\*(.*)$', line)
        if marker:
            record = [marker.group(1)]
            for following in lines[index + 1:]:
                if not following.strip() or re.match(r'^#{1,6}[ \t]', following):
                    break
                record.append(following)
            records.append(record)
    evidence = []
    for record in records:
        for line in record:
            plain = re.sub(r'^[ \t]*(?:[-*+][ \t]+)?', '', line).strip().strip('—–-:() \t').replace('`', '').replace('*', '')
            if not plain:
                continue
            reserved = re.match(r'(?:[^:\n]{0,60}:[ \t]*)?NOT_STARTED' + _MD_TOKEN_END + r'(.*)$', plain) or re.match(r'(?i)[^:\n]{0,60}\bstarted[ \t]*:[ \t]*NO' + _MD_TOKEN_END + r'(.*)$', plain)
            if reserved and not re.search(r'(?i)\bfirst\b|start|=', reserved.group(1)):
                continue
            evidence.append(plain)
    return evidence

def _material_first_edit_pass(ledger_text: str):
    """The earliest continuation pass the Material Edit Start Record names for the first edit, if it names one."""
    passes = []
    for line in _material_start_evidence(ledger_text):
        label = re.match(r'(?i)(?:continue[ \t]+)?pass[ \t]+(\d+)\b', line)
        if label:
            passes.append(int(label.group(1)))
        else:
            passes.extend(int(number) for number in re.findall(r'(?i)(?:first[ \t]+material[ \t-]+edit|\bstarted)[^;\n]*?\bpass[ \t]+(\d+)', line))
    return min(passes) if passes else None

def _iu_pass_result_conflict(cell: str):
    """What, if anything, a continuation-pass Result says against the decision of its pass.

    Returns the contradicting status when the Result is exactly one of
    `_IU_CONTRADICTING_RESULTS`, alone or followed by a delimited note; `'unrecorded'`
    when the Result is empty or an unfilled placeholder; otherwise None. A Result that is a
    sentence, or any other status, is an outcome summary and is not interpreted."""
    raw = re.sub(r'[`*]', '', cell).strip()  # the value may be written as code or emphasis
    lead = _leading_token(raw)
    note = raw[len(lead):]
    if lead in _IU_CONTRADICTING_RESULTS and (not note.strip() or re.match(_MD_NOTE_START, note)):
        return lead
    if not raw or re.fullmatch(r'<[^>]*>|[-—–?.]+|(?i:tbd|todo|unknown)', raw):
        return 'unrecorded'
    return None

def _iu_authorization_result_conflict(session_dir, row):
    """A named later completion decision does not negate an earlier IU grant.

    Admit the observed subject + item-ID representation only with the owning
    item, independent producer outcome and actual pass-bound opening event.
    This exception never grants authorization; the existing gate, decision,
    sealed-contract and edit-chronology checks remain mandatory.
    """
    conflict = _iu_pass_result_conflict(row['raw'])
    if (conflict != 'NEEDS_USER_DECISION' or row['types'] != [_IU_AUTHORIZATION_PASS_TYPE]
            or row['type_declined']
            or _md_plain(row['command'] or '').casefold() not in {
                'hirmos continue "accept iu plan and begin iu execution"',
                "hirmos continue 'accept iu plan and begin iu execution'",
            }):
        return conflict
    raw = re.sub(r'[`*]', '', row['raw']).strip()
    match = re.fullmatch(r'NEEDS_USER_DECISION[ \t]+[—–-][ \t]+exact ([A-Za-z]+),[ \t]+([A-Za-z][A-Za-z0-9_-]*\d+)', raw)
    if not match or match[1].casefold() in {'authorization', 'execution', 'approval', 'permission', 'plan', 'planning', 'scope', 'baseline', 'decision', 'gate'}:
        return conflict
    subject, item_id = match.groups()
    path = session_dir / 'unresolved-items.md'
    if not path.is_file():
        return conflict
    text = path.read_text(errors='ignore')
    inventory, details, latest, _, _, problems = _unresolved_records(text, active=True)
    item, detail = inventory.get(item_id, {}), details.get(item_id, {})
    if (problems or _unresolved_table_problems(text, 'Inventory Summary', ('item id', 'classification', 'affected boundary', 'current status', 'owner'))
            or item.get('status_problem') or detail.get('status_problem')
            or (item.get('classification'), item.get('status')) not in {('GATED', 'OPEN'), ('RESOLVED', 'RESOLVED')}
            or item.get('status') != detail.get('status')
            or item.get('status') != latest.get(item_id, {}).get('status')
            or item.get('owner', '').casefold() != 'user'
            or _unresolved_boundary_kind(item.get('boundary', '')) != 'completion'):
        return conflict
    body = detail.get('body', '')
    titles = _md_fields(body, 'Title')
    producers = _md_fields(body, 'Source producer/capability')
    if (len(titles) != 1 or not re.search(r'(?i)\b' + re.escape(subject) + r'\b', titles[0])
            or len(producers) != 1 or not re.fullmatch(r'(?i)session-implementation-review in Continue Pass ' + str(row['number']) + r'\.?', _md_plain(producers[0]))
            or _md_fields(body, 'Decision owner') != ['User']
            or len(_md_fields(body, 'Affected lifecycle boundary')) != 1
            or _unresolved_boundary_kind(_md_fields(body, 'Affected lifecycle boundary')[0]) != 'completion'):
        return conflict
    defects = []
    header, entries = _unresolved_owned_table(text, 'Producer Contributions', ('producer', 'lifecycle stage', 'source artifact/evidence', 'outcome'), defects)
    candidate_cols = [c for c in header if c.startswith('candidate items')]
    if defects or len(candidate_cols) != 1:
        return conflict
    matches = [cells for cells in entries
               if _producer_name(_named_cell(header, cells, 'producer')) == 'session implementation review'
               and _iu_pass_citations(_named_cell(header, cells, 'source artifact/evidence') or '') == {row['number']}
               and item_id in _unresolved_item_refs(_named_cell(header, cells, candidate_cols[0]) or '', inventory)[0]]
    if len(matches) != 1 or _leading_status(_named_cell(header, matches[0], 'outcome') or '', _PRODUCER_OUTCOMES) != ('ITEMS_FOUND', None):
        return conflict
    header, entries = _unresolved_owned_table(text, 'Disposition History', ('item id', 'disposition', 'date/sequence', 'evidence'), defects)
    openings = [cells for cells in entries
                if _named_cell(header, cells, 'item id') == item_id
                and _named_cell(header, cells, 'disposition') == 'OPEN'
                and _iu_pass_citations(_named_cell(header, cells, 'date/sequence') or '') == {row['number']}
                and _recorded_value(_named_cell(header, cells, 'evidence'))]
    return None if not defects and len(openings) == 1 else conflict

def _continuation_row(header, cells):
    """Decode one named record. Result prose never grants authority."""
    number = _named_cell(header, cells, 'pass') or ''
    if not re.fullmatch(r'[0-9]+', number):
        return None
    type_cell = _named_cell(header, cells, 'pass type') or ''
    lead = re.match(r'[A-Z_]+(?:[ \t]*[+/,&][ \t]*[A-Z_]+)*' + _MD_TOKEN_END, type_cell)
    types = re.findall(r'[A-Z_]+', lead.group(0)) if lead else []
    note = type_cell[lead.end():] if lead else ''
    if any(pass_type not in _IU_PASS_TYPES for pass_type in types) or (note.strip() and not re.match(_MD_NOTE_START, note)):
        types, note = [], ''
    return {
        'number': int(number), 'types': types, 'type_cell': type_cell, 'raw': _named_cell(header, cells, 'result') or '',
        'command': _named_cell(header, cells, 'command'),
        'evidence': _named_cell(header, cells, 'evidence pointer'),
        'scope_effect': _named_cell(header, cells, 'scope effect') or '',
        'scope_impact': (_named_cell(header, cells, 'session_scope.md impact')
                         or _named_cell(header, cells, 'scope impact') or ''),
        'type_declined': bool('BLOCKED' in types or re.search(r"(?i)\b(?:not|declin\w*|reject\w*|denied|refus\w*)\b|n't", note)),
    }

def _is_user_command(cell, command):
    """A command, optionally with one quoted argument, not a prefix or shell sequence."""
    if cell is None:
        return False
    quoted = r'''(?:"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')'''
    # The pinned Stage 01 smoke records use an explicit parenthesized user
    # reply. Admit that exact producer form, not arbitrary trailing prose.
    suffix = rf'(?:[ \t]+(?:{quoted}|\(user reply[ \t]+{quoted}\)))?'
    return re.fullmatch(re.escape(command) + suffix, _md_plain(cell), re.I) is not None

def _continuation_register(ledger_text):
    """One owning register, named header, and its rows. Ignore illustrative content.

    Only tolerate blank lines in this table, not in other Markdown readers.
    A new table/prose/subheading ends the table; detached numeric rows cannot
    be borrowed from another owner. Header aliases are limited to observed
    Pass 0 producer forms and the compact nonauthorizing readiness fixture.
    """
    sections = _md_sections(ledger_text, 'Continuation Pass Register')
    problems, rows, tables = [], [], []
    if len(sections) > 1:
        problems.append('multiple Continuation Pass Register sections')
    for section in sections:
        body = re.split(r'(?m)^#{1,6}[ \t]+', section, maxsplit=1)[0]
        lines = body.splitlines()
        i = 0
        while i < len(lines):
            header = _md_row_cells(lines[i])
            if header is None:
                i += 1
                continue
            if i + 1 >= len(lines):
                problems.append(f'table row without a named header and separator: final row has {len(header)} cell(s); inspect the actual header and recorded cells, do not infer missing facts')
                break
            separator = _md_row_cells(lines[i + 1])
            # A recorded Pass 0 intake has one missing trailing separator
            # cell. It contains no continuation authority. Accept only that
            # evidenced shape; populated continuation tables stay strict.
            short_start_separator = bool(separator and len(separator) == len(header) - 1)
            if (not separator or (len(separator) != len(header) and not short_start_separator)
                    or not all(re.fullmatch(r':?-+:?', cell) for cell in separator)):
                problems.append(f'table row without a named header and separator: row has {len(header)} cell(s), next line has {len(separator) if separator is not None else 0}; expected named header followed by matching Markdown separator (inspect ownership and actual values before any SHAPE repair)')
                i += 1
                continue
            aliases = {'user command / decision': 'command', 'evidence / pointer': 'evidence pointer', 'type': 'pass type'}
            header = [aliases.get(_md_plain(cell).lower(), _md_plain(cell).lower()) for cell in header]
            tables.append(header)
            if (any(header.count(name) != 1 for name in ('pass', 'command', 'pass type', 'result'))
                    or header.count('evidence pointer') > 1):
                problems.append('expected unique Pass, Command, Pass type and Result columns; Evidence pointer cannot be ambiguous')
            i += 2
            table_start = len(rows)
            while i < len(lines):
                if not lines[i].strip():
                    i += 1
                    continue
                cells = _md_row_cells(lines[i])
                if cells is None:
                    break
                # A second table starts with a non-numeric header and a separator.
                next_cells = _md_row_cells(lines[i + 1]) if i + 1 < len(lines) else None
                if next_cells and all(re.fullmatch(r':?-+:?', cell) for cell in next_cells):
                    break
                row = _continuation_row(header, cells)
                if row is None or len(cells) > len(header):
                    problems.append(f'unreadable Pass row or ambiguous cells in Continuation Pass Register: {len(cells)} data cell(s), {len(header)} named columns; verify actual pass and field meanings, do not guess')
                else:
                    rows.append(row)
                i += 1
            if short_start_separator and (len(rows[table_start:]) != 1 or rows[table_start]['number'] != 0):
                problems.append(f'separator column count differs from the named header outside a nonauthorizing Pass 0 intake: actual {len(separator)}, expected {len(header)}; inspect whether only separator syntax is wrong')
    if sections and len(tables) != 1:
        problems.append(f'expected one named Continuation Pass Register table, found {len(tables)}')
    return rows, problems

def _pass_register_problem(rows, problems, number):
    if type(number) is not int or number < 0:
        return 'SESSION_STATE.json continuation_pass must be a nonnegative integer'
    if problems:
        return '; '.join(dict.fromkeys(problems))
    starts = [row for row in rows if row['number'] == 0]
    if (len(starts) > 1 or (starts and (rows[0] != starts[0]
            or not _is_user_command(starts[0]['command'], 'hirmos start')
            or starts[0]['type_cell'] not in ('START', 'BASELINE_INTAKE')))):
        return 'Pass 0 must be one optional nonauthorizing hirmos start row before the continuations'
    continues = [row for row in rows if row['number'] > 0]
    for row in continues:
        if not _is_user_command(row['command'], 'hirmos continue'):
            return f"pass {row['number']} Command is not a hirmos continue user invocation"
        if not row['types']:
            return f"pass {row['number']} has no recognized Pass type"
    numbers = [row['number'] for row in continues]
    # Compare length and positions without allocating a potentially huge range.
    if len(numbers) != number or any(n != i for i, n in enumerate(numbers, 1)):
        return f'expected unique ascending continue passes 1..{number}; recorded {numbers}'
    return None

def _iu_ledger_reports_edits_before_authorization(ledger_text: str) -> bool:
    column = 'material project-file edits before authorization'
    for section in _md_sections(ledger_text, 'Runtime Boundary Validation Record'):
        for header, data in _md_tables(section):
            if column not in header:
                continue
            idx = header.index(column)
            if any(len(cells) > idx and _md_plain(cells[idx]).startswith('YES_INVALID') for cells in data):
                return True
    return any(
        value.strip('`* ').startswith('YES_INVALID')
        for value in _md_fields(_md_content(ledger_text), 'Material project-file edits before authorization')
    )

def _iu_authorization_cross_checks(session_dir, ledger_text: str, planning: list, gate: dict, rows, reopened_at, *, archived=False) -> list:
    """Structural facts that must agree with a PASS gate record: one typed user-decision pass
    recorded as a user continuation with an evidence pointer, the accepted planning pass and
    planning gate before it, sealed IU files, and edit chronology after the gate. The pass
    Result is an outcome summary and grants nothing; only an explicit contradicting status in
    it is a finding."""
    problems = []
    numbers = [row['number'] for row in rows]
    for number in sorted({n for n in numbers if numbers.count(n) > 1}):
        problems.append(f'the Continuation Pass Register has {numbers.count(number)} rows for pass {number} (conflicting pass records)')
    if numbers != sorted(numbers):
        problems.append('the Continuation Pass Register rows are not in ascending pass order')
    authorizations = [row for row in rows if _IU_AUTHORIZATION_PASS_TYPE in row['types']]
    if not authorizations:
        problems.append(
            f'the Continuation Pass Register has no {_IU_AUTHORIZATION_PASS_TYPE} pass recording the user decision'
        )
    elif (len(authorizations) > 1 and any(
            authorizations[0]['number'] < row['number'] < authorizations[-1]['number'] and 'ROUTE_BACK' in row['types']
            for row in rows)):
        problems.append('renewed IU authorization after ROUTE_BACK has no defined decision-to-contract version binding')
    elif len({row['number'] for row in authorizations}) > 1:
        problems.append(
            f'the Continuation Pass Register has more than one {_IU_AUTHORIZATION_PASS_TYPE} pass '
            f'({", ".join(str(n) for n in sorted({row["number"] for row in authorizations}))}); one accepted decision is required'
        )
    else:
        decision = authorizations[0]
        number = decision['number']
        conflicts = {_iu_authorization_result_conflict(session_dir, row) for row in authorizations} - {None}
        if any(row['type_declined'] for row in authorizations):
            problems.append(f'{_IU_AUTHORIZATION_PASS_TYPE} pass {number} records a declined or blocked decision')
        elif conflicts - {'unrecorded'}:
            problems.append(
                f'{_IU_AUTHORIZATION_PASS_TYPE} pass {number} Result {sorted(conflicts - {"unrecorded"})[0]} contradicts the PASS gate record'
            )
        elif conflicts:
            problems.append(f'{_IU_AUTHORIZATION_PASS_TYPE} pass {number} has no recorded Result')
        # The decision pass is a user continuation and points at its evidence.
        if decision['command'] is None:
            problems.append(f'{_IU_AUTHORIZATION_PASS_TYPE} pass {number} requires one named Command column')
        elif not (_is_user_command(decision['command'], 'hirmos continue') if not archived else re.match(r'(?i)hirmos[ \t]+continue\b', decision['command'].replace('`', ''))):
            problems.append(f'{_IU_AUTHORIZATION_PASS_TYPE} pass {number} is not recorded as a `hirmos continue` user continuation')
        if decision['evidence'] is None:
            problems.append(f'{_IU_AUTHORIZATION_PASS_TYPE} pass {number} requires one named Evidence pointer column')
        elif _is_placeholder(decision['evidence'], or_negative=True):
            problems.append(f'{_IU_AUTHORIZATION_PASS_TYPE} pass {number} has no evidence pointer')
        # The gate record names its authority and evidence, and does not point at a different pass.
        for owner, citation in (
            ('gate record', ' '.join(gate.get(key) or '' for key in ('raw', 'authority source', 'evidence pointer')) if gate['status'] == 'PASS' else ''),
            ('decision evidence pointer', decision['evidence'] or ''),
        ):
            cited = _iu_pass_citations(citation)
            if cited - {number}:
                problems.append(f'the {_IU_GATE_ID} {owner} cites pass {", ".join(map(str, sorted(cited)))} '
                                f'but the {_IU_AUTHORIZATION_PASS_TYPE} pass is {number}')
        # The applicable planning pass is the latest baseline / IU-planning pass before the decision:
        # it produced the IU plan checkpoint the user then answered.
        planning_passes = [
            row for row in rows
            if row['number'] < number and any(pass_type in _IU_PLANNING_PASS_TYPES for pass_type in row['types'])
        ]
        unaccepted = f'{_IU_AUTHORIZATION_PASS_TYPE} pass {number} is not preceded by an accepted baseline / IU-planning pass ({" or ".join(_IU_PLANNING_PASS_TYPES)})'
        if not planning_passes:
            problems.append(unaccepted)
        else:
            applicable = max(planning_passes, key=lambda row: row['number'])
            conflict = _iu_pass_result_conflict(applicable['raw'])
            if applicable['type_declined']:
                problems.append(f'{unaccepted}: pass {applicable["number"]} is a blocked or declined pass')
            elif conflict == 'unrecorded':
                problems.append(f'{unaccepted}: pass {applicable["number"]} has no recorded Result')
            elif conflict:
                problems.append(f'{unaccepted}: pass {applicable["number"]} Result {conflict} contradicts accepted planning')
        early = sorted(row['number'] for row in rows if 'INITIAL_IMPLEMENTATION' in row['types'] and row['number'] < number)
        if early:
            problems.append(f'INITIAL_IMPLEMENTATION pass {early[0]} precedes {_IU_AUTHORIZATION_PASS_TYPE} pass {number}')
        state_pass = _session_state_value(session_dir, 'continuation_pass')
        if isinstance(state_pass, int) and not isinstance(state_pass, bool) and number > state_pass:
            problems.append(
                f'{_IU_AUTHORIZATION_PASS_TYPE} pass {number} is later than SESSION_STATE.json continuation_pass {state_pass}'
            )
        first_edit = _material_first_edit_pass(ledger_text)
        if first_edit is not None and first_edit < number:
            problems.append(
                f'the Material Edit Start Record places the first material edit in pass {first_edit}, '
                f'before {_IU_AUTHORIZATION_PASS_TYPE} pass {number}'
            )
        if reopened_at is not None:
            problems.extend(_iu_reopened_edit_problems(ledger_text, rows, number, reopened_at))
    if gate['status'] == 'PASS':
        for label in ('authority source', 'evidence pointer'):
            if gate.get(label) is None:
                problems.append(f'the {_IU_GATE_ID} gate record requires one named {label.title()} column')
            elif _is_placeholder(gate[label], or_negative=True):
                problems.append(f'the {_IU_GATE_ID} gate record has no {label}')
    if not planning:
        problems.append('IU_PLANNING_COMPLETE is not recorded in the boundary record')
    elif len(planning) > 1:
        problems.append(f'{len(planning)} IU_PLANNING_COMPLETE rows in the boundary record; exactly one is required')
    elif planning[0][0] != 'PASS':
        problems.append(f'IU_PLANNING_COMPLETE is {planning[0][1][:40] or "blank"}, not PASS')
    if _iu_ledger_reports_edits_before_authorization(ledger_text):
        problems.append('the Runtime Boundary Validation Record reports material edits before authorization (YES_INVALID)')
    return problems

def _iu_pass_citations(text):
    return {int(n) for n in re.findall(r'(?i)\bpass[ \t]+(\d+)\b', text)}

def _iu_files(session_dir):
    paths = []
    for sub in ['implementation-units', 'implementation_units']:
        d = session_dir / sub
        if d.exists():
            paths.extend(sorted(p for p in d.glob('IU-*.md') if p.is_file()))
    return paths

def _iu_seal_records(session_dir, rows):
    """Read pre-edit seal attestations and any explicit reopening from their owners."""
    issues = []
    reopenings = set()
    paths = _iu_files(session_dir)
    route_passes = {row['number'] for row in rows if 'ROUTE_BACK' in row['types']}
    for path in paths:
        text = path.read_text(errors='ignore')
        metadata = '\n'.join(_md_sections(text, 'Unit Identity / Contract Metadata'))
        seals = [_leading_status(v, ('YES', 'NO', 'NOT_APPLICABLE'), approving='YES')[0]
                 for v in _md_fields(metadata, 'Contract sealed before material edits')]
        for header, data in _owner_tables(text, 'Pre-Execution Checks'):
            for cells in data:
                if _named_cell(header, cells, 'check') == 'Contract status is SEALED before material edits':
                    cell = _named_cell(header, cells, 'result') or ''
                    result = _leading_status(cell, ('PASS', 'YES', 'FAIL', 'NO', 'PENDING'), approving=_leading_token(cell))[0]
                    seals.append('YES' if result in ('YES', 'PASS') else result)
        if not seals or any(value != 'YES' for value in seals):
            issues.append(f'{path.name} lacks consistent affirmative pre-edit seal evidence')
        statuses = [_leading_status(value, ('SEALED', 'DRAFT', 'REOPENED_BY_ROUTE_BACK', 'SUPERSEDED'), approving='SEALED')[0]
                    for value in _md_fields(metadata, 'Contract status')]
        has_reopened = 'REOPENED_BY_ROUTE_BACK' in statuses or 'YES_WITH_ROUTE_BACK' in _md_fields(metadata, 'Contract reopened after material edits')
        if has_reopened:
            pointers = _md_fields(metadata, 'Route-back / supersession pointer') + _md_fields(metadata, 'Route-back / supersession pointer, if any')
            cited = _iu_pass_citations(' '.join(pointers))
            if len(cited) == 1 and cited <= route_passes:
                reopenings.update(cited)
            else:
                issues.append(f'{path.name} Contract status is REOPENED_BY_ROUTE_BACK, not SEALED; missing matching ROUTE_BACK pass')
        for status in statuses:
            if status not in ('SEALED', 'REOPENED_BY_ROUTE_BACK'):
                issues.append(f'{path.name} Contract status is {status or "unreadable"}, not SEALED')
        if len(set(statuses)) > 1:
            issues.append(f'{path.name} has conflicting Contract status fields')
        if has_reopened and len(cited) == 1 and cited <= route_passes:
            for record in _md_sections(text, 'Execution Record'):
                starts = _md_fields(record, 'Execution start timestamp / evidence pointer') + _md_fields(record, 'Execution status')
                if any(n >= min(cited) for value in starts for n in _iu_pass_citations(value)):
                    issues.append(f'{path.name} records execution at or after IU reopening; renewed authority is required')
    if not paths:
        issues.append('no implementation-unit files exist for the authorized IU plan')
    return issues, min(reopenings) if reopenings else None

def _iu_reopened_edit_problems(ledger_text, rows, decision, reopened):
    """A route-back can preserve an earlier edit, but cannot authorize another one."""
    if decision >= reopened:
        return ['the historical IU decision must precede the referenced ROUTE_BACK pass']
    text = _md_content(ledger_text)
    boundary = re.search(rf'(?im)^#{{1,6}}[ \t]+(?:Continue[ \t]+)?Pass[ \t]+{reopened}\b[^\n]*', text)
    prior, later = (text[:boundary.start()], text[boundary.start():]) if boundary else (text, '')
    if not boundary:
        # The numbered Material Edit Start Record can establish chronology on its own.
        # Every other edit signal needs a pass block to locate it relative to reopening.
        outside_records = text
        for suffix, body in _md_titled_sections(text, 'Material Edit Start Record'):
            record = '## Material Edit Start Record' + suffix + '\n' + body
            if _material_start_evidence(record) and _material_first_edit_pass(record) is None:
                return [f'cannot locate the material edit relative to IU reopening in pass {reopened}']
            outside_records = outside_records.replace(body, '', 1)
        if _material_first_edit_pass(text) is None or _l832z_has_material_edit_signal(outside_records):
            return [f'cannot locate the material edit relative to IU reopening in pass {reopened}']
    pre_edit = _md_sections(prior, 'Pre-Material-Edit Ledger Row')

    def historical_decision(record):
        decisions = (_md_fields(record, 'Authorization decision') +
                     _md_fields(record, f'Authorization decision update (Pass {decision}, appended)'))
        sources = _md_fields(record, 'Source phase/session authority') + _md_fields(record, 'Source authority')
        pointers = _md_fields(record, 'Evidence path(s)') + _md_fields(record, 'Evidence paths')
        return (len(decisions) == 1 and _leading_token(decisions[0]) == 'IMPLEMENTATION_AUTHORIZED'
                and _md_fields(record, 'Material implementation started') == ['NO']
                and all(len(values) == 1 and not _is_placeholder(values[0], or_negative=True) for values in (sources, pointers)))

    if len(pre_edit) != 1 or not historical_decision(pre_edit[0]):
        return ['IU reopening lacks the historical authorized Pre-Material-Edit Ledger Row']
    edit_lines = _material_start_evidence(prior)
    if not edit_lines:
        return ['IU reopening lacks a historical Material Edit Start Record before route-back']
    if (any(n >= reopened for line in edit_lines for n in _iu_pass_citations(line))
            or _l832z_has_material_edit_signal(later) or _material_start_evidence(later)
            or any(row['number'] >= reopened and 'INITIAL_IMPLEMENTATION' in row['types'] for row in rows)):
        return [f'material edit recorded at or after IU reopening in pass {reopened}; renewed authority is required']
    return []

def _evaluate_iu_execution_gate(session_dir, ledger_text: str, rows, *, archived=False) -> dict:
    """Evaluate the IU_EXECUTION_AUTHORIZED gate record structurally.

    ``structure_problems``: the record is missing, duplicated, unreadable or has
    an invalid status. These matter even while the gate is pending.
    ``evidence_problems``: the record says PASS but the decision evidence does
    not agree. ``authorized`` is true only for one readable PASS record with
    agreeing evidence. ``claims_approval``: some record asserts approval."""
    records = []
    planning = []
    gate_cell = re.compile(_IU_GATE_ID + r'(?:[ \t]*\(.*\))?$')
    sections = _md_sections(ledger_text, _IU_GATE_RECORD_HEADING)
    for section in sections:
        section = re.split(r'(?m)^#{1,6}[ \t]+', section, maxsplit=1)[0]
        parsed_gate_rows = 0
        for header, data in _md_tables(section):
            if header.count('gate') != 1 or header.count('status') != 1:
                continue
            gate_col, status_col = header.index('gate'), header.index('status')  # columns are read by name
            for cells in data:
                name = _md_plain(cells[gate_col]) if len(cells) > gate_col else ''
                is_gate = bool(gate_cell.match(name))
                if not is_gate and name != 'IU_PLANNING_COMPLETE':
                    continue
                if len(cells) <= status_col:
                    status, problem, raw = None, 'has no Status cell', ''
                else:
                    raw = _md_plain(cells[status_col])
                    status, problem = _leading_status(cells[status_col], _IU_GATE_STATUSES, approving='PASS')
                if is_gate:
                    parsed_gate_rows += 1
                    record = {'form': 'table row', 'status': status, 'problem': problem, 'raw': raw}
                    for label in ('authority source', 'evidence pointer'):
                        record[label] = _named_cell(header, cells, label)
                    records.append(record)
                else:
                    planning.append((status, raw))
        # Any other table line in the record that names the gate is an unreadable gate row, not nothing.
        gate_lines = sum(
            1 for line in section.splitlines()
            if (cells := _md_row_cells(line)) and any(gate_cell.match(_md_plain(cell)) for cell in cells)
        )
        for _ in range(gate_lines - parsed_gate_rows):
            records.append({'form': 'table row', 'status': None, 'problem': 'is not in a table with named Gate and Status columns', 'raw': ''})
        # Compact form, inside the record section only: a whole-line field whose value is a status
        # value with an optional delimited note. A sentence after the colon is narrative, not a record.
        for match in re.finditer(
            r'(?m)^ {0,3}(?:[-*+][ \t]+)?[`*]*' + _IU_GATE_ID + r'[`*]*[ \t]*:[`*]*[ \t]*'
            r'([`*]*[A-Z][A-Z0-9_]*' + _MD_TOKEN_END + r'[`*]*(?:[ \t]*(?:[—–;,(/|]|-[ \t]).*)?)[ \t]*$',
            section,
        ):
            status, problem = _leading_status(match.group(1), _IU_GATE_STATUSES, approving='PASS')
            records.append({'form': 'field', 'status': status, 'problem': problem, 'raw': _md_plain(match.group(1))})

    structure = []
    if not sections:
        structure.append(f'the "{_IU_GATE_RECORD_HEADING}" section is missing')
    elif not records:
        structure.append(f'the "{_IU_GATE_RECORD_HEADING}" has no {_IU_GATE_ID} gate record')
    elif len(records) > 1:
        structure.append(f'{len(records)} {_IU_GATE_ID} gate records in the "{_IU_GATE_RECORD_HEADING}"; exactly one is required')
    for record in records:
        if record['problem']:
            structure.append(f'{record["form"]} {record["problem"]}')
    statuses = sorted({record['status'] for record in records if record['status']})
    if len(statuses) > 1:
        structure.append('gate records conflict: ' + ' vs '.join(statuses))
    status = statuses[0] if len(statuses) == 1 and not structure else None
    claims_approval = any(
        record['status'] == 'PASS'
        or re.match(r'(?i)(?:pass|yes|authorized|approved|granted)' + _MD_TOKEN_END, record['raw'])
        for record in records
    )
    seals, reopened = [], None
    if status == 'PASS' or any('ROUTE_BACK' in row['types'] for row in rows):
        seals, reopened = _iu_seal_records(session_dir, rows)
    evidence = []
    check_decision = status == 'PASS' or (status == 'PENDING' and reopened is not None)
    if check_decision:
        evidence = _iu_authorization_cross_checks(session_dir, ledger_text, planning, records[0], rows, reopened, archived=archived) + seals
    elif status == 'PENDING' and (len(planning) != 1 or planning[0][0] is None):
        structure.append('materialized plan requires one readable IU_PLANNING_COMPLETE row')
    covered = check_decision and not structure and not evidence
    return {
        'status': status,
        'claims_approval': claims_approval,
        'claims_plan_complete': any(status == 'PASS' for status, _ in planning),
        'structure_problems': structure,
        'evidence_problems': evidence,
        'authorized': covered and reopened is None,
        'edits_covered': covered,
    }

def _baseline_scope_values(scope_text):
    text = _md_content(scope_text)
    statuses = _md_fields(text, 'Scope status')
    approvals = _md_fields(text, 'Baseline acceptance authority recorded')
    # A legacy fixture may put the acceptance field in Session Identity; the
    # canonical template puts it in Authorized Scope / Outcome. Do not let an
    # unrelated subsection supply either fact or override a conflicting field.
    def direct_sections(title):
        return '\n'.join(re.split(r'(?m)^#{1,6}[ \t]+', body, maxsplit=1)[0]
                         for body in _md_sections(text, title))
    identity = direct_sections('Session Identity')
    outcome = direct_sections('Authorized Scope / Outcome')
    if len(_md_sections(text, 'Session Identity')) != 1 or statuses != _md_fields(identity, 'Scope status'):
        statuses = []
    if (len(_md_sections(text, 'Authorized Scope / Outcome')) > 1
            or len(approvals) != len(_md_fields(identity + '\n' + outcome, 'Baseline acceptance authority recorded'))):
        approvals = []
    return statuses, approvals

def _l832z_scope_has_accepted_baseline(scope_text: str) -> bool:
    statuses, approvals = _baseline_scope_values(scope_text)
    if len(statuses) != 1 or len(approvals) != 1:
        return False
    value = _md_plain(statuses[0])
    status = _leading_token(value)
    if status not in ('ACCEPTED', 'AMENDED'):
        return False
    note = value[len(status):]
    # Both accepted and amended are affirmative scope statuses. A historical
    # annotation 'AMENDED (baseline accepted with amendment ...)' is coherent;
    # an unfilled choice list or a negative/hedged note is not.
    if re.search(r'[|/]\s*(?:ACCEPTED|AMENDED)\b', note):
        return False
    return (_leading_status(value, (status, 'DRAFT', 'UNDER_BASELINE_REVIEW', 'BLOCKED', 'CLOSED', 'PENDING', 'REJECTED'), approving=status) == (status, None)
            and _leading_status(approvals[0], ('YES', 'NO', 'PENDING'), approving='YES') == ('YES', None))

def _start_gate_rows(ledger_text, name):
    """Return the actual owned start/pre-edit gate rows (including malformed status cells)."""
    return [(header, cells) for header, rows in _owner_tables(ledger_text, 'Start / Baseline Pre-Edit Gate')
            for cells in rows if _named_cell(header, cells, 'gate') == name]

def _start_gate_structure(ledger_text, name, required=True):
    records = _start_gate_rows(ledger_text, name)
    direct_rows = []
    for section in _md_sections(ledger_text, 'Start / Baseline Pre-Edit Gate'):
        direct = re.split(r'(?m)^#{1,6}[ \t]+', section, maxsplit=1)[0]
        direct_rows.extend(cells for line in direct.splitlines() if (cells := _md_row_cells(line))
                           and name in [_md_plain(cell) for cell in cells])
    if len(direct_rows) != len(records):
        return records, f'Start / Baseline Pre-Edit Gate has an unreadable or detached {name} row'
    if not records:
        return records, f'Start / Baseline Pre-Edit Gate lacks {name}' if required else None
    if len(records) != 1 or len(_md_sections(ledger_text, 'Start / Baseline Pre-Edit Gate')) != 1:
        return records, f'Start / Baseline Pre-Edit Gate has conflicting or duplicate {name} rows or owners'
    return records, None


def _start_gate_problem(ledger_text, name, required=True):
    records, problem = _start_gate_structure(ledger_text, name, required)
    if problem or not records:
        return problem
    header, cells = records[0]
    verdict = _named_cell(header, cells, 'status') or ''
    status, problem = _leading_status(verdict, ('PASS', 'PENDING', 'BLOCKED', 'NOT_APPLICABLE', 'FAIL', 'FAILED'), approving='PASS')
    if problem or status != 'PASS':
        return f'Start / Baseline Pre-Edit Gate {name} Status must be PASS, got {verdict!r}'
    if any(_is_placeholder(_named_cell(header, cells, name) or '', or_negative=True) for name in ('authority source', 'evidence pointer')):
        return f'Start / Baseline Pre-Edit Gate {name} lacks authority source or evidence pointer'
    return None


def _baseline_gate(ledger_text):
    return _start_gate_rows(ledger_text, 'BASELINE_ACCEPTED_OR_AMENDED')


def _baseline_gate_problem(ledger_text, required):
    return _start_gate_problem(ledger_text, 'BASELINE_ACCEPTED_OR_AMENDED', required)

def _l832z_ledger_has_baseline_acceptance(ledger_text: str) -> bool:
    # Used to recognize actual acceptance, never the template's choice list.
    return bool(_baseline_gate(ledger_text)) and _baseline_gate_problem(ledger_text, True) is None

def _baseline_acceptance_pass(scope, ledger, register, number):
    """Resolve the recorded baseline decision, not an arbitrary current edit pass.

    A canonical lightweight scope needs the explicit gate. Older solo/IU
    records without that gate are supported only with a typed acceptance and
    an explicit baseline/scope-authority effect, with evidence and scope approval.
    """
    if not _l832z_scope_has_accepted_baseline(scope):
        return None, 'SESSION_SCOPE.md requires one accepted/amended Scope status and one affirmative Baseline acceptance authority recorded field'
    approval = _baseline_scope_values(scope)[1][0]
    canonical = _md_fields(_md_content(scope), 'IU mode / IU planned') == ['LIGHTWEIGHT_NO_IU']
    problem = _baseline_gate_problem(ledger, canonical)
    if problem:
        return None, problem
    gates = _baseline_gate(ledger)
    cited = _iu_pass_citations(approval)
    for header, cells in gates:
        cited |= _iu_pass_citations(' '.join(_named_cell(header, cells, name) or '' for name in ('status', 'authority source', 'evidence pointer')))
    if len(cited) > 1 or (cited and not 0 < min(cited) <= number):
        return None, 'baseline acceptance cites conflicting or later Continue passes'
    def explicit_effect(row):
        return any(_leading_status(row[key], ('BASELINE_ACCEPTED', 'AUTHORITY_DELTA_APPENDED', 'NO_SCOPE_CHANGE'), approving=_leading_token(row[key])) in (('BASELINE_ACCEPTED', None), ('AUTHORITY_DELTA_APPENDED', None))
                   for key in ('scope_effect', 'scope_impact'))
    candidates = [row for row in register if 0 < row['number'] <= number
                  and _is_user_command(row['command'], 'hirmos continue')
                  and not row['type_declined']
                  and (set(row['types']) & {'ACCEPTANCE_ONLY', 'SCOPE_AMENDMENT'}
                       or ('INITIAL_IMPLEMENTATION' in row['types']
                           and (row['number'] == 1 or row['number'] in cited or explicit_effect(row))))]
    if cited:
        candidates = [row for row in candidates if row['number'] in cited]
    if not gates:
        candidates = [row for row in candidates if explicit_effect(row) and set(row['types']) & {'ACCEPTANCE_ONLY', 'SCOPE_AMENDMENT'}]
    # Without a citation, the first actual acceptance in the ordered register
    # governs; later planning/correction passes do not silently replace it.
    if not candidates:
        return None, 'Continuation Pass Register lacks a typed applicable baseline acceptance decision'
    row = candidates[0]
    if (_is_placeholder(row['evidence'] or '', or_negative=True)
            or _iu_pass_result_conflict(row['raw']) == 'unrecorded'):
        return None, f"Continuation Pass Register baseline acceptance pass {row['number']} lacks recorded evidence or Result"
    return row, None

def _l832z_has_material_edit_signal(text: str) -> bool:
    return bool(re.search(r'material project/source edits?\s*:\s*(?:YES|STARTED)|material project-file edits?\s*:\s*(?:YES|STARTED)|project-file diff\s*:\s*(?:YES|PRESENT)|Files/areas about to be edited\s*:', text, re.I))

_PRE_EDIT_GATE = 'PRE_MATERIAL_EDIT_GATE'

_PRE_EDIT_STATUSES = ('PASS', 'BLOCKED', 'FAIL', 'FAILED', 'PENDING', 'NOT_APPLICABLE')

_LIGHTWEIGHT_DECISIONS = ('LIGHTWEIGHT_NO_IU', 'AUTHORIZED_WITHOUT_IU')

_LIGHTWEIGHT_PASS_REFUSALS = {'DECLINED', 'REJECTED', 'DENIED'}

_EDIT_AUTHORIZATION_CONFLICTS = ('BLOCKED', 'FAIL', 'FAILED', 'NOT_AUTHORIZED', *_IU_CONTRADICTING_RESULTS)

_SCOPE_AMENDMENT_ID = re.compile(r'\bAM-\d+\b')

def _pre_edit_pass_records(ledger, title):
    pattern = rf'^#{{1,6}}[ \t]+(Continue Pass (\d+)[ \t]+[—–-][ \t]+{re.escape(title)})[ \t]*$'
    for heading, number in dict.fromkeys(re.findall(pattern, ledger, re.M | re.I)):
        for index, suffix, body in _md_section_records(ledger, heading):
            if not suffix:
                yield int(number), index, body

def _edit_record_passes(record, citations=None):
    passes = _iu_pass_citations(record if citations is None else citations)
    for value in _md_fields(record, 'Pass') + _md_fields(record, 'Continue pass'):
        if _md_plain(value).isdecimal():
            passes.add(int(_md_plain(value)))
    return passes

def _pre_edit_record_pass(ledger, index, parent, title):
    return {number for number, heading, body in _pre_edit_pass_records(ledger, parent)
            if any(heading + 1 + offset == index for offset, _, _ in _md_section_records(body, title))}

def _pre_edit_timestamp(values):
    if len(values) != 1:
        return None
    try:
        stamp = datetime.fromisoformat(_md_plain(values[0]).replace('Z', '+00:00'))
    except ValueError:
        return None
    return stamp if stamp.tzinfo is not None else None

def _lightweight_scope_problem(scope, source, ledger, register, number):
    missing_authority = (
        f'Pre-Material-Edit Ledger Row does not cite accepted SESSION_SCOPE.md authority for Continue pass {number}'
    )
    if not re.search(r'(?<![\w./-])(?:_hirmos/session/)?SESSION_SCOPE\.md(?![\w./-])', source):
        return missing_authority
    scope_status = _md_fields(scope, 'Scope status')
    decision, problem = _baseline_acceptance_pass(scope, ledger, register, number)
    if problem:
        return f'FACT: {problem}'
    acceptance_pass = decision['number']
    result_conflict = _iu_pass_result_conflict(decision['raw'])
    if result_conflict in _LIGHTWEIGHT_PASS_REFUSALS:
        return (f'Continuation Pass Register baseline acceptance pass {acceptance_pass} Result {result_conflict} '
                f'contradicts pre-edit authorization for Continue pass {number}')
    cited = set(_SCOPE_AMENDMENT_ID.findall(source))
    amendments = [
        (_named_cell(header, cells, 'amendment id'),
         _iu_pass_citations(_named_cell(header, cells, 'trigger / continue pass') or _named_cell(header, cells, 'pass') or ''))
        for header, entries in _owner_tables(scope, 'Scope Amendments') for cells in entries
    ]
    for amendment in cited:
        matches = [passes for key, passes in amendments if key == amendment]
        if len(matches) != 1 or len(matches[0]) != 1 or not 0 < min(matches[0]) <= number:
            return missing_authority
    # Scope changes recorded for this authorization pass must be cited. Later
    # amendments do not rewrite the authority for the original edit.
    if any(key and number in passes and key not in cited for key, passes in amendments):
        return missing_authority
    if (acceptance_pass == number and len(scope_status) == 1 and _leading_token(scope_status[0]) == 'AMENDED' and not cited
            and not any(passes and min(passes) > number for _key, passes in amendments)):
        return missing_authority
    return None

def _lightweight_gate_verdict(ledger, number, pre_index, start_index, pre_time, start_time, scope_amendments):
    """Read the template gate or the explicit result in the original pass block."""
    # A canonical owned row, when present, must be readable and unique; legacy
    # pass-specific verdicts remain applicable when no forward row is recorded.
    _records, problem = _start_gate_structure(ledger, _PRE_EDIT_GATE, required=False)
    if problem:
        return f'FACT: {problem}'
    statuses = []
    forward_sections = [(index, body, True)
                        for index, _suffix, body in _md_section_records(ledger, 'Start / Baseline Pre-Edit Gate')]
    legacy_sections = [(index, body, False)
                       for n, index, body in _pre_edit_pass_records(ledger, 'Acceptance and pre-edit controls') if n == number]
    for index, body, forward in forward_sections + legacy_sections:
        for header, rows in _md_tables(re.split(r'(?m)^#{1,6}[ \t]+', body, maxsplit=1)[0]):
            for cells in rows:
                if _named_cell(header, cells, 'gate') != _PRE_EDIT_GATE:
                    continue
                verdict = _named_cell(header, cells, 'status' if forward else 'decision') or ''
                # Legacy contingent decision for the pre-validation step of this pass.
                if not forward and verdict == 'PASS subject to active validator':
                    continue
                pointer = (_named_cell(header, cells, 'evidence pointer')
                           or (_named_cell(header, cells, 'authority source') if 'evidence pointer' not in header else None)
                           or '')
                if index >= start_index:
                    return 'gate row is recorded after the applicable Material Edit Start Record'
                if forward and (_is_placeholder(pointer, or_negative=True)
                                or (_iu_pass_citations(' '.join(cells)) - {number})):
                    return 'FACT: Start / Baseline Pre-Edit Gate row has missing evidence or a citation to the wrong Continue pass; expected applicable Pre-Material-Edit Ledger Row'
                if forward:
                    authority = _named_cell(header, cells, 'authority source') or ''
                    if _is_placeholder(authority, or_negative=True):
                        return 'FACT: Start / Baseline Pre-Edit Gate Authority source is missing'
                    conflicts = set(_SCOPE_AMENDMENT_ID.findall(authority)) - scope_amendments
                    if conflicts:
                        ids = ', '.join(sorted(conflicts))
                        return (f'Start / Baseline Pre-Edit Gate Authority source cites {ids} outside the accepted '
                                'SESSION_SCOPE.md authority in the Pre-Material-Edit Ledger Row')
                statuses.append(verdict)

    bound_fields = 0
    for pass_number, index, body in _pre_edit_pass_records(ledger, 'Pre-edit validation result'):
        direct = re.split(r'(?m)^#{1,6}[ \t]+', body, maxsplit=1)[0]
        values = _md_fields(direct, _PRE_EDIT_GATE)
        bound_fields += len(values)
        if pass_number != number or not values:
            continue
        times = _md_fields(direct, 'Timestamp') + _md_fields(direct, 'Recorded at')
        stamp = _pre_edit_timestamp(times)
        if any(_iu_pass_citations(value) - {number} for value in values):
            return 'explicit pre-edit validation result cites the wrong Continue pass'
        if not pre_index < index < start_index or (times and not (stamp and pre_time <= stamp < start_time)):
            return 'explicit pre-edit validation result is out of order relative to the Material Edit Start Record'
        statuses.extend(_md_plain(value).removesuffix('.') for value in values)
    if len(_md_fields(ledger, _PRE_EDIT_GATE)) != bound_fields:
        return 'explicit verdict outside a matching Continue pass pre-edit validation result is unbound'
    if not statuses:
        return 'missing explicit verdict in the gate row or the applicable Continue pass pre-edit validation result'
    decisions = set()
    for value in statuses:
        status, problem = _leading_status(value, _PRE_EDIT_STATUSES, approving='PASS')
        if problem:
            return problem
        decisions.add(status)
    if len(decisions) > 1:
        return f'contradictory verdicts ({" / ".join(sorted(decisions))}) for the same edit boundary'
    if decisions != {'PASS'}:
        return f'applicable verdict is {next(iter(decisions))}'
    return None

def _lightweight_pre_edit_problem(session_dir, scope, ledger):
    records = _md_section_records(ledger, 'Material Edit Start Record')
    started = [(index, body) for index, suffix, body in records
               if _material_start_evidence(f'## Material Edit Start Record{suffix}\n{body}')]
    if not started:
        return 'missing dated Material Edit Start Record for the claimed implementation boundary'
    start_index, start = started[0]
    start_time = _pre_edit_timestamp(_md_fields(start, 'Timestamp') + _md_fields(start, 'Recorded at'))
    # The two-room form nests the start record in the same pass as its validation result.
    edit_passes = _edit_record_passes(start) | _pre_edit_record_pass(
        ledger, start_index, 'Pre-edit validation result', 'Material Edit Start Record')
    if len(edit_passes) != 1:
        return 'Material Edit Start Record does not bind to one Continue pass'
    number = next(iter(edit_passes))
    prior = []
    for index, _suffix, body in _md_section_records(ledger, 'Pre-Material-Edit Ledger Row'):
        if index >= start_index:
            continue
        sessions = _md_fields(body, 'Session') + _md_fields(body, 'Session ID') + _md_fields(body, 'Active session id')
        source = _md_fields(body, 'Source authority') + _md_fields(body, 'Source phase/session authority')
        combined = _md_fields(body, 'Timestamp and session')
        passes = _edit_record_passes(body, ' '.join(sessions + combined + _md_fields(body, 'Continue pass')))
        if not passes:
            passes = _iu_pass_citations(' '.join(source))
        passes |= _pre_edit_record_pass(ledger, index, 'Acceptance and pre-edit controls', 'Pre-Material-Edit Ledger Row')
        # A prior abandoned pass with a distinct number did not govern this edit.
        if not passes or max(passes) >= number:
            prior.append((index, body, sessions, combined, source, passes))
    if len(prior) != 1:
        return 'expected one Pre-Material-Edit Ledger Row before the first Material Edit Start Record'
    pre_index, pre, sessions, combined, source, passes = prior[0]
    if passes != edit_passes:
        return 'Pre-Material-Edit Ledger Row and Material Edit Start Record do not bind to the same Continue pass'
    times = _md_fields(pre, 'Timestamp') + _md_fields(pre, 'Recorded at')
    for value in combined:
        timestamp, _, session = value.partition(',')
        times.append(timestamp)
        sessions.append(session)
    pre_time = _pre_edit_timestamp(times)
    if not pre_time or not start_time or pre_time >= start_time:
        return 'Pre-Material-Edit Ledger Row timestamp must precede the Material Edit Start Record timestamp'
    if (_md_fields(pre, 'Material implementation started') != ['NO']
            or _md_fields(pre, 'First material-edit command/event') != ['NOT_STARTED']
            or _md_fields(pre, 'Retrospective checkpoint or IU expansion') != ['NO']
            or _md_fields(pre, 'Retrospective sealed-contract mutation') not in ([], ['NO'])):
        return 'Pre-Material-Edit Ledger Row lacks consistent prospective edit evidence'
    decisions = _md_fields(pre, 'Authorization decision')
    if len(decisions) != 1:
        return 'Pre-Material-Edit Ledger Row must contain one Authorization decision'
    decision = re.sub(r'[`*]', '', decisions[0]).strip().removesuffix('.')
    status, problem = _leading_status(
        decision, _LIGHTWEIGHT_DECISIONS + _EDIT_AUTHORIZATION_CONFLICTS, approving=_leading_token(decision),
    )
    if problem or status not in _LIGHTWEIGHT_DECISIONS:
        return f'Pre-Material-Edit Ledger Row Authorization decision contradicts lightweight edit authority: {problem or status}'

    session_id = _session_state_value(session_dir, 'session_id')
    if (not isinstance(session_id, str) or not session_id or len(sessions) != 1
            or not re.fullmatch(re.escape(session_id) + r'(?:,\s*(?:Continue )?pass \d+)?\.?', _md_plain(sessions[0]), re.I)
            or _md_fields(scope, 'Session ID') != [session_id]):
        return 'Pre-Material-Edit Ledger Row and SESSION_SCOPE.md must identify the active session'
    state_pass = _session_state_value(session_dir, 'continuation_pass')
    register, problems = _continuation_register(ledger)
    if (type(state_pass) is not int or not 0 < number <= state_pass
            or _pass_register_problem(register, problems, state_pass)):
        return 'FACT: Continuation Pass Register does not agree with SESSION_STATE.json or the applicable edit pass'
    rows = [row for row in register if row['number'] == number]
    if (len(rows) != 1 or not _is_user_command(rows[0]['command'], 'hirmos continue') or rows[0]['type_declined']
            or not set(rows[0]['types']) & {'ACCEPTANCE_ONLY', 'INITIAL_IMPLEMENTATION', 'SCOPE_AMENDMENT', 'CORRECTIVE_PASS'}):
        return f'Continue pass {number} is missing, ambiguous, or does not support edit authorization'
    # The authorizing pass may end in a review hold after valid edits. Only an
    # explicit refusal in its Result contradicts the earlier authorization.
    result_conflict = _iu_pass_result_conflict(rows[0]['raw'])
    if result_conflict in _LIGHTWEIGHT_PASS_REFUSALS:
        return f'Continuation Pass Register pass {number} Result {result_conflict} contradicts pre-edit authorization'
    if len(source) != 1:
        return f'Pre-Material-Edit Ledger Row does not cite accepted SESSION_SCOPE.md authority for Continue pass {number}'
    scope_problem = _lightweight_scope_problem(scope, source[0], ledger, register, number)
    if scope_problem:
        return scope_problem
    amendments = set(_SCOPE_AMENDMENT_ID.findall(source[0]))
    return _lightweight_gate_verdict(ledger, number, pre_index, start_index, pre_time, start_time, amendments)


_UNRESOLVED_STATUSES = ('OPEN', 'BLOCKED', 'CARRIED', 'RESOLVED', 'DUPLICATE', 'NOT_APPLICABLE')
_UNRESOLVED_CLOSE_DISPOSITION_STATUS = {
    'AUTO_RESOLVED_NOW': 'RESOLVED',
    'USER_RESOLVED_NOW': 'RESOLVED',
    'APPROVED_CARRY_FORWARD': 'CARRIED',
    'BLOCKING_UNRESOLVED': 'BLOCKED',
    'NO_LONGER_APPLIES': 'NOT_APPLICABLE',
}
_UNRESOLVED_REGISTER_DISPOSITION_STATUS = {
    'RESOLVED': 'RESOLVED', 'RESOLVE': 'RESOLVED',
    'DUPLICATE': 'DUPLICATE', 'MERGE_DUPLICATE': 'DUPLICATE',
    'NOT_APPLICABLE': 'NOT_APPLICABLE', 'MARK_NOT_APPLICABLE': 'NOT_APPLICABLE',
    'CARRIED': 'CARRIED', 'CARRY_FORWARD': 'CARRIED',
    'OPEN': 'OPEN', 'OPENED': 'OPEN',
    'BLOCKED': 'BLOCKED',
}
_UNRESOLVED_DISPOSITION_STATUS = {**_UNRESOLVED_REGISTER_DISPOSITION_STATUS, **_UNRESOLVED_CLOSE_DISPOSITION_STATUS}
_UNRESOLVED_COUNT_CONTROLS = {
    'gated item count': 'GATED',
    'non-gating item count': 'NON_GATING',
    'technical-review item count': 'TECHNICAL_REVIEW',
}
_UNRESOLVED_ID_PREFIX = r'[A-Za-z][A-Za-z0-9_]*(?:-[A-Za-z0-9_]+)*?-?'


def _unresolved_known_ids_in(text: str, known_ids) -> list:
    return sorted(
        item_id for item_id in known_ids
        if re.search(r'(?<![A-Za-z0-9_.-])' + re.escape(item_id) + r'(?![A-Za-z0-9_-]|\.\d)', text)
    )


def _unresolved_item_refs(cell: str, known_ids) -> tuple:
    """(inventory items, unknown explicit IDs) named by a Disposition History item cell.

    The cell is an explicit list: members are separated by commas, semicolons or
    `and`. A member is an inventory ID of any shape, or a same-prefix numeric
    range (`NG-02…NG-05`, `NG-02 - NG-05`) whose members are all expected to
    exist. A parenthetical note or a member that begins with a reference word
    (`per AC-08`, `see IU-04`) is an annotation, not an item. A member that looks
    like an ID but has no inventory row is reported instead of dropped."""
    text = re.sub(r'\([^)]*\)', ' ', _md_plain(cell)).replace('`', ' ')
    known, unknown = set(), []
    for member in re.split(r'[,;&]|\band\b', text):
        member = member.strip()
        if not member or re.match(r'(?i)(?:per|see|ref|re|cf|from|via|under|for|as)\b', member):
            continue
        token = member.split()[0]
        span = re.fullmatch(
            '(' + _UNRESOLVED_ID_PREFIX + r')(\d+)[ \t]*(?:…|\.{2,3}|–|—|→|-|\bto\b|\bthrough\b|\bthru\b)[ \t]*(' + _UNRESOLVED_ID_PREFIX + r')?(\d+)',
            member,
        )
        if span and span.group(3) in (None, span.group(1)) and 0 <= int(span.group(4)) - int(span.group(2)) <= 500:
            members = [f'{span.group(1)}{number:0{len(span.group(2))}d}' for number in range(int(span.group(2)), int(span.group(4)) + 1)]
        elif token in known_ids:
            members = [token]
        elif re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*(?:[-.][A-Za-z0-9_]+)*', token) and re.search(r'\d', token):
            members = [token]
        else:
            continue
        for item_id in members:
            if item_id in known_ids:
                known.add(item_id)
            else:
                unknown.append(item_id)
    return sorted(known), unknown


def _unresolved_tables(section, active):
    if active:
        section = re.split(r'(?m)^#{1,6}[ \t]+', section, maxsplit=1)[0]
        section = re.sub(r'(?m)(?<=\n)\s*\n(?=[ \t]*\|)', '', section)
    return _md_tables(section)


def _unresolved_status(value, classification, active):
    # Historical technical-review acceptance of a baseline is not resolution.
    # It remains reviewable OPEN until its own disposition changes.
    if active and classification == 'TECHNICAL_REVIEW' and _leading_token(value) == 'ACCEPTED_AS_BASELINE':
        status, problem = _leading_status(value, (*_UNRESOLVED_STATUSES, 'ACCEPTED_AS_BASELINE'))
        return ('OPEN' if status == 'ACCEPTED_AS_BASELINE' else status), problem
    return _leading_status(value, _UNRESOLVED_STATUSES)


def _unresolved_records(register_text, *, active=False):
    """Read the existing owned inventory, details, history and controls.

    Historical close uses its existing grammar; active admission additionally
    tolerates observed detached rows and ordered D-number sequences.
    No decision is made from example text or an unrelated section.
    """
    problems = []
    # New explicit owner references need the same readable row set at active,
    # pre-archive and archived boundaries. Keep the historical numeric archive
    # sequence rule; this does not relax any existing explicit mirror check.
    detail_blocks = []
    for section in _md_sections(register_text, 'Required Item Detail Blocks'):
        levels = [len(match.group(1)) for match in re.finditer(r'(?m)^(#{3,6})[ \t]+\S', section)]
        if not levels:
            continue
        # Item blocks are the shallowest headings; deeper headings belong to a block.
        for block in re.split(rf'(?m)^#{{{min(levels)}}}[ \t]+', section)[1:]:
            heading, _, body = block.partition('\n')
            match = re.match(r'[`*]*([^`*\s]+)', heading.strip())
            item_id = match.group(1).rstrip(':—–-') if match else ''
            if item_id and not item_id.startswith('<'):
                detail_blocks.append((item_id, body))
    count_references = {label: 'derived from inventory summary' for label in _UNRESOLVED_COUNT_CONTROLS}
    count_references['resolved item count this session'] = 'derived from disposition history'
    compact = any(_md_plain(value).casefold() == 'see inventory summary'
                  for _, body in detail_blocks
                  for value in _md_fields(body, 'Current status')) or any(
        _md_plain(value).casefold() == reference
        for section in _md_sections(register_text, 'Register Controls')
        for label, reference in count_references.items()
        for value in _md_fields(re.split(r'(?m)^#{1,6}[ \t]+', section, maxsplit=1)[0], label))

    inventory = {}
    for section in _md_sections(register_text, 'Inventory Summary'):
        for header, data in _unresolved_tables(section, active or compact):
            if 'item id' not in header or 'current status' not in header:
                continue
            id_col, status_col = header.index('item id'), header.index('current status')
            class_col = header.index('classification') if 'classification' in header else None
            for cells in data:
                if len(cells) <= max(id_col, status_col):
                    continue
                item_id = _md_plain(cells[id_col])
                if not item_id or item_id.startswith('<') or (active and item_id.lower() in ('none', 'n/a', 'not_applicable')):
                    continue
                if item_id in inventory:
                    problems.append(f'item {item_id}: duplicate Inventory Summary row (ambiguous item identity)')
                    continue
                classification = _leading_token(cells[class_col]) if class_col is not None and len(cells) > class_col else ''
                if active or compact:
                    classification, class_problem = _leading_status(cells[class_col] if class_col is not None and len(cells) > class_col else '', ('GATED', 'NON_GATING', 'TECHNICAL_REVIEW', 'RESOLVED', 'DUPLICATE', 'NOT_APPLICABLE'))
                    if class_problem:
                        problems.append(f'item {item_id}: ambiguous inventory classification: {class_problem}')
                status, status_problem = _unresolved_status(cells[status_col], classification, active)
                inventory[item_id] = {
                    'status': status,
                    'status_problem': status_problem,
                    'classification': classification,
                    'boundary': _named_cell(header, cells, 'affected boundary') or '',
                    'owner': _named_cell(header, cells, 'owner') or '',
                }

    details = {}
    for item_id, body in detail_blocks:
        if item_id in details:
            problems.append(f'item {item_id}: duplicate detail block (ambiguous item identity)')
            continue
        raw_fields = _md_fields(body, 'Current status')
        owner = inventory.get(item_id, {})
        references = [_md_plain(value).casefold() == 'see inventory summary' for value in raw_fields]
        fields = [_unresolved_status(value, owner.get('classification', ''), active) for value in raw_fields]
        if any(references):
            if len(raw_fields) != 1 or not owner.get('status') or owner.get('status_problem'):
                problems.append(f'item {item_id}: detail status reference lacks one readable owning inventory status')
            else:
                fields = [(owner['status'], None)]
        status, status_problem = fields[0] if fields else (None, 'has no Current status field')
        distinct = sorted({field_status for field_status, _problem in fields if field_status})
        if active and len(fields) > 1:
            problems.append(f'item {item_id}: more than one Current status field')
        if len(distinct) > 1:
            problems.append(f'item {item_id}: detail block has conflicting Current status fields ({", ".join(distinct)})')
            status, status_problem = None, None  # already reported; neither value is the current status
        details[item_id] = {'status': status, 'status_problem': status_problem, 'body': body}

    latest = {}
    previous_seq = None
    history_items = set()
    seq_style = None
    for section in _md_sections(register_text, 'Disposition History'):
        for header, data in _unresolved_tables(section, active or compact):
            if 'item id' not in header or 'disposition' not in header or 'seq' not in header:
                continue
            seq_col, id_col, disposition_col = header.index('seq'), header.index('item id'), header.index('disposition')
            source_col = next((i for i, name in enumerate(header) if name.startswith('decided by')), None)
            for cells in data:
                if len(cells) <= max(seq_col, id_col, disposition_col) or not any(cells):
                    continue
                seq = re.fullmatch(r'(D-)?(\d+)' if active else r'(\d+)', _md_plain(cells[seq_col]))
                if not seq:
                    problems.append(f'Disposition History row without a numeric Seq (ambiguous ordering): {_md_plain(cells[id_col])[:40]!r}')
                    continue
                style = bool(active and seq.group(1))
                if active and seq_style is not None and style != seq_style:
                    problems.append('Disposition History mixes numeric and D-number Seq formats')
                seq_style = style
                seq = int(seq.group(2) if active else seq.group(1))
                if previous_seq is not None and seq <= previous_seq:
                    problems.append(f'Disposition History Seq {seq} follows Seq {previous_seq}; the append-only history must be strictly increasing (ambiguous latest disposition)')
                previous_seq = seq
                item_ids, unknown_ids = _unresolved_item_refs(cells[id_col], inventory)
                history_items.update(item_ids)
                for unknown_id in unknown_ids:
                    problems.append(f'Disposition History Seq {seq} names item {unknown_id}, which has no Inventory Summary row')
                token = _leading_token(cells[disposition_col])
                if (active or compact) and token in _UNRESOLVED_DISPOSITION_STATUS:
                    _, disposition_problem = _leading_status(cells[disposition_col], _UNRESOLVED_DISPOSITION_STATUS)
                    if disposition_problem:
                        problems.append(f'Disposition History Seq {seq}: {disposition_problem}')
                if token not in _UNRESOLVED_DISPOSITION_STATUS:
                    continue
                if not item_ids and not unknown_ids:
                    problems.append(f'Disposition History Seq {seq} {token} names no Inventory Summary item: {_md_plain(cells[id_col])[:40]!r}')
                for item_id in item_ids:
                    latest[item_id] = {
                        'seq': seq,
                        'token': token,
                        'status': _UNRESOLVED_DISPOSITION_STATUS[token],
                        'source': _md_plain(cells[source_col]) if source_col is not None and len(cells) > source_col else '',
                    }

    controls = {}
    for section in _md_sections(register_text, 'Register Controls'):
        if active or compact:
            section = re.split(r'(?m)^#{1,6}[ \t]+', section, maxsplit=1)[0]
        for match in re.finditer(r'(?m)^ {0,3}[-*+][ \t]+[`*]*([^:\n`*]+?)[`*]*[ \t]*:[`*]*[ \t]*(.*)$', section):
            name, value = match.group(1).strip().lower(), _md_plain(match.group(2))
            if name in controls and controls[name] != value:
                problems.append(f'Register Controls "{name}" is recorded more than once with different values')
            controls.setdefault(name, value)
    # Resolve explicit non-authorizing count references only. Missing values,
    # placeholders, contradictory explicit mirrors and absent owners still fail
    # the same boundary checks. Preserve the independent ledger review counts.
    for label, classification in _UNRESOLVED_COUNT_CONTROLS.items():
        if controls.get(label, '').casefold() == 'derived from inventory summary':
            controls[label] = str(sum(item['classification'] == classification and
                                      item['status'] in ('OPEN', 'BLOCKED', 'CARRIED') for item in inventory.values()))
    resolved = 'resolved item count this session'
    if controls.get(resolved, '').casefold() == 'derived from disposition history':
        controls[resolved] = str(sum(item['status'] == 'RESOLVED' for item in latest.values()))
    if compact:
        # References are available at all boundaries, including triage and
        # archive. They cannot turn a missing owner into an empty register.
        for title, columns in (('Inventory Summary', ('item id', 'classification', 'affected boundary', 'current status')),
                               ('Disposition History', ('seq', 'item id', 'disposition'))):
            problems.extend(_unresolved_table_problems(register_text, title, columns))
    return inventory, details, latest, history_items, controls, problems



def _unresolved_boundary_kind(value):
    """Only an explicit later-only boundary can defer an affected gate."""
    text = _md_plain(value).lower().replace('_', ' ').replace('-', ' ')
    text = re.sub(r'^(?:before |at )', '', text).strip()
    if re.fullmatch(r'(?:session )?implementation (?:completion|review)', text):
        return 'completion'
    if re.fullmatch(r'(?:normal )?close(?:\s*\(limitations\))?|(?:accepted state|archive readiness|update system state)', text):
        return 'close'
    if re.fullmatch(r'iu\s+\d+(?:\s*[/,]\s*iu\s+\d+)*(?:\s+(?:execution|review|admission|handoff))?', text):
        return 'iu'
    if re.fullmatch(r'iu (?:plan(?: review| acceptance)?|planning)', text):
        return 'planning'
    if re.fullmatch(r'(?:(?:prospective |material )?pre edit(?: admission| gate)?|assignment(?: admission| readiness)?|dispatch|(?:material )?implementation(?: entry| execution)?|execution)', text):
        return 'entry'
    return 'unknown'  # includes baseline, scope, design and mixed boundaries


def _unresolved_table_problems(register_text, title, columns):
    sections = _md_sections(register_text, title)
    tables = [t for section in sections for t in _unresolved_tables(section, True)]
    # Earlier real no-item baselines used this explicit empty owner instead
    # of an empty inventory table. It grants no item authority and still
    # requires actual review, zero controls and history concordance.
    if title == 'Inventory Summary' and len(sections) == 1 and not tables and sections[0].strip() == 'There are no material unresolved items.':
        return []
    if len(sections) != 1 or len(tables) != 1 or any(tables[0][0].count(c) != 1 for c in columns):
        return [f'{title} lacks a single readable owning table']
    direct = re.split(r'(?m)^#{1,6}[ \t]+', sections[0], maxsplit=1)[0]
    header, data = tables[0]
    rows = [row for line in direct.splitlines() if (row := _md_row_cells(line)) is not None]
    if len(rows) != len(data) + 2 or any(len(row) != len(header) for row in data):
        return [f'{title} contains an unreadable, detached or incomplete row']
    if any(not _named_cell(header, row, columns[0]) for row in data if any(row)):
        return [f'{title} contains a row without {columns[0]}']
    return []


def _unresolved_review_family(value):
    text = _md_plain(value).casefold().replace('-', ' ')
    if re.search(r'\b(?:pre archive|pre close|close(?: readiness| time| triage)?)\b', text):
        return 'close'
    if re.search(r'\bimplementation (?:completion|review)\b', text):
        return 'completion'
    if re.search(r'\b(?:pre edit|admission|assignment|dispatch|execution|handoff)\b', text):
        return 'entry'
    if re.search(r'\biu plan(?:ning)?\b', text):
        return 'planning'
    if re.search(r'\b(?:baseline|implementation readiness|readiness)\b', text):
        return 'baseline'
    return ''


def _current_prospective_iu(ledger, number):
    """One named unit in the actual current prospective authority, not all planned IUs.

    The pass field/heading owns chronology; historical decision citations in the
    source are not additional current passes. This is not the full IU gate.
    """
    if type(number) is not int or number < 1:
        return None
    candidates = []
    records = _md_section_records(ledger, 'Pre-Material-Edit Ledger Row')
    for index, suffix, body in records:
        heading_passes = _iu_pass_citations(suffix)
        pass_fields = _md_fields(body, 'Continue pass') + _md_fields(body, 'Pass')
        field_passes = {int(_md_plain(v)) for v in pass_fields if _md_plain(v).isdecimal()}
        if number in heading_passes | field_passes:
            candidates.append((index, body, heading_passes, pass_fields, field_passes))
    if len(candidates) != 1:
        return None
    index, body, heading, fields, passes = candidates[0]
    if (index != records[-1][0] or heading - {number} or passes != {number} or len(fields) != 1
            or [_md_plain(v) for v in _md_fields(body, 'Authorization decision')] != ['IMPLEMENTATION_AUTHORIZED']):
        return None
    sources = _md_fields(body, 'Source authority') + _md_fields(body, 'Source phase/session authority')
    if len(sources) != 1 or re.search(r'(?i)\b(?:not authorized|not accepted|not sealed|unsealed|uncertain|pending|blocked|denied)\b', sources[0]):
        return None
    units = {u.upper() for u in re.findall(r'(?<![\w./-])(?:_hirmos/session/)?implementation-units/(IU-\d+)\.md(?![\w./-])', sources[0], re.I)}
    # The source must select exactly one unit. Any explicit different unit in
    # the source or its execution surface is a contradiction, not disjointness.
    surface = _md_fields(body, 'Authorized execution surface')
    if len(units) != 1 or len(surface) > 1:
        return None
    unit = next(iter(units))
    mentioned = {u.upper() for u in re.findall(r'\bIU-\d+\b', ' '.join(sources + surface), re.I)}
    if mentioned != {unit} or surface and re.search(r'(?i)\b(?:not authorized|no authorization|not permitted|pending decision|blocked)\b', surface[0]):
        return None
    return unit


def _unresolved_review_count_problems(header, row, inventory):
    problems = []
    for label, classification in (('gated count', 'GATED'), ('non-gating count', 'NON_GATING'), ('technical-review count', 'TECHNICAL_REVIEW')):
        expected = sum(item['classification'] == classification and item['status'] in _OPEN_ITEM_STATUSES for item in inventory.values())
        count = re.fullmatch(r'\d+', _named_cell(header, row, label) or '')
        if not count or int(count.group()) != expected:
            problems.append(f'latest ledger direct review {label} contradicts the open {classification.lower().replace("_", "-")} inventory (FACT: SESSION_LEDGER.md / Unresolved Register Direct Review Log / {label}; actual {_named_cell(header, row, label)!r}; expected {expected} from unresolved-items.md / Inventory Summary; reconcile actual review, not just its count)')
    return problems


def _unresolved_boundary_problems(register_text, ledger_text, scope_text, state, *, assignment=None):
    """Check the actual session register at an active boundary or assignment.

    Pending checkpoints and truthful holds are not approvals. The caller owns
    the wider lifecycle gates. This check does not prove discovery completeness,
    actual user approval, semantic adequacy or rendered checkpoint conformance.
    """
    if state.get('status') != 'active' or state.get('session_focus') == 'delivery_baseline':
        return []
    stage = state.get('lifecycle_stage')
    if stage not in ('implementation_readiness', 'implementation', 'implementation_complete', 'close_ready') and not assignment:
        return []
    number = state.get('continuation_pass')
    completion = stage in ('implementation_complete', 'close_ready')
    accepted = _l832z_scope_has_accepted_baseline(scope_text)
    entry = bool(assignment) or (stage == 'implementation' and (
        bool(_start_gate_rows(ledger_text, 'PRE_MATERIAL_EDIT_GATE')) and not _start_gate_problem(ledger_text, 'PRE_MATERIAL_EDIT_GATE')
        or _l832z_has_material_edit_signal('\n'.join(_material_start_evidence(ledger_text)))
        or any(_named_cell(header, row, 'gate') == 'IU_EXECUTION_AUTHORIZED'
               and _leading_status(_named_cell(header, row, 'status') or '', ('PASS', 'PENDING', 'BLOCKED', 'NOT_APPLICABLE'), approving='PASS') == ('PASS', None)
               for header, rows in _owner_tables(ledger_text, 'IU Planning / IU Execution Boundary Record') for row in rows)))
    advancing = entry or completion or accepted
    inventory, details, latest, history_items, controls, problems = _unresolved_records(register_text, active=True)
    def problem(message):
        problems.append(message)
    for title, columns in (('Inventory Summary', ('item id', 'classification', 'affected boundary', 'current status')),
                           ('Disposition History', ('seq', 'item id', 'disposition'))):
        problems.extend(_unresolved_table_problems(register_text, title, columns))
    if len(_md_sections(register_text, 'Register Controls')) != 1:
        problem('requires one owning Register Controls section')
    def control(name, allowed, *, approving):
        value, err = _leading_status(controls.get(name, ''), allowed, approving=approving)
        if err:
            problem(f'Register Controls {name}: {err}')
        return value
    direct = control('direct review required before every lifecycle boundary', ('YES', 'NO'), approving='YES')
    if direct != 'YES':
        problem('direct register review is required at this boundary')
    review = control('last direct review result', ('CLEAR', 'BLOCKED', 'PARTIAL', 'NOT_REVIEWED'), approving='CLEAR')
    blocking = control('blocking status', ('NOT_BLOCKED', 'BLOCKED'), approving='NOT_BLOCKED')
    boundary = controls.get('last direct review boundary', '')
    if _is_placeholder(boundary, or_negative=True):
        problem('no recorded current direct review boundary')
    if review == 'NOT_REVIEWED':
        problem('current unresolved register was not reviewed')
    if advancing and review != 'CLEAR':
        problem(f'current direct review is {review or "unreadable"}; affected advancement requires CLEAR')
    if advancing and blocking != 'NOT_BLOCKED':
        problem('current register blocking status does not permit advancement')
    citations = _iu_pass_citations(boundary)
    if citations and (type(number) is not int or citations != {number}):
        problem('Register Controls last direct review cites a different Continue pass')
    family = _unresolved_review_family(boundary)
    applicable = ('completion', 'close') if completion else ('entry',) if entry else ('baseline', 'planning', 'entry')
    if family not in applicable:
        problem(f'current direct review {boundary!r} does not establish the applicable boundary')
    # The last actual ledger review is independently recorded. Do not accept
    # prior positive rows, fenced examples or the template's unfilled row.
    logs = [ (header, row) for sec in _md_sections(ledger_text, 'Unresolved Register Direct Review Log')
             for header, rows in _unresolved_tables(sec, True) for row in rows ]
    if not logs or len(_md_sections(ledger_text, 'Unresolved Register Direct Review Log')) != 1:
        problem('missing current ledger Unresolved Register Direct Review Log')
    else:
        header, row = logs[-1]
        logged_boundary = _named_cell(header, row, 'boundary') or ''
        logged_status = _named_cell(header, row, 'blocking status') or ''
        logged_review = _named_cell(header, row, 'register reviewed directly?') or ''
        if _leading_status(logged_review, ('YES', 'NO'), approving='YES') != ('YES', None) or _is_placeholder(_named_cell(header, row, 'evidence pointer') or '', or_negative=True):
            problem('latest ledger direct review lacks affirmative review and recorded evidence')
        # Observed pending Session Baseline note describes a separate owner
        # decision, not a blocking unresolved-item result. Do not generalize
        # the approving status reader or accept the note after acceptance.
        if (_md_plain(logged_status) == 'NOT_BLOCKED by unresolved items. Session Baseline acceptance pending.'
                and family == 'baseline' and stage == 'implementation_readiness'
                and _baseline_scope_values(scope_text) == (['UNDER_BASELINE_REVIEW'], ['PENDING'])):
            logged_status = 'NOT_BLOCKED'
        if _leading_status(logged_status, ('NOT_BLOCKED', 'BLOCKED'), approving='NOT_BLOCKED') != (blocking, None) or blocking is None:
            problem('latest ledger direct review contradicts current register blocking status')
        logged_pass = _iu_pass_citations(logged_boundary)
        if logged_pass and (type(number) is not int or logged_pass != {number}):
            problem('latest ledger direct review cites a different Continue pass')
        # Labels may differ in prose, but the same current pass and boundary
        # family must be established. If neither records a pass, their actual
        # boundary labels must agree (ordinary historical no-pass labels).
        if (_unresolved_review_family(logged_boundary) != family or
                not (citations or logged_pass) and _md_plain(boundary).casefold() != _md_plain(logged_boundary).casefold()):
            problem('current register and latest ledger direct-review boundary disagree')
        if type(number) is int and number > 0 and not (citations or logged_pass):
            problem('current direct review must identify the current Continue pass')
    allowed_classes = ('GATED', 'NON_GATING', 'TECHNICAL_REVIEW', 'RESOLVED', 'DUPLICATE', 'NOT_APPLICABLE')
    open_gated = []
    for item_id, item in inventory.items():
        classification, status = item['classification'], item['status']
        detail = details.get(item_id)
        disposition = latest.get(item_id)
        if classification not in allowed_classes or item['status_problem']:
            problem(f'item {item_id}: unreadable inventory classification or status')
        if not detail and status != 'NOT_APPLICABLE':
            problem(f'item {item_id}: material item lacks its detail block')
        elif detail and (detail['status_problem'] or detail['status'] != status):
            problem(f'item {item_id}: detail status contradicts the inventory')
        if status != 'NOT_APPLICABLE' and item_id not in history_items:
            problem(f'item {item_id}: no disposition history')
        if status == 'RESOLVED' and (not disposition or disposition['status'] != 'RESOLVED'):
            problem(f'item {item_id}: RESOLVED without matching resolution history')
        if disposition and status != disposition['status'] and status != 'RESOLVED':
            # An observed older in-session producer records OPENED (non-gating)
            # followed by a separate actual assumption-carry row. Recognize that
            # explicit carry, never an OPENED token alone, or a GATED deferral.
            carried = (classification == 'NON_GATING' and status == 'CARRIED'
                       and disposition['token'] in ('OPENED', 'OPEN') and any(
                _named_cell(header, row, 'item id') == item_id and all(
                    not _is_placeholder(_named_cell(header, row, field) or '', or_negative=True)
                    for field in ('accepted/carry-forward statement', 'accepted by/source', 'scope', 'revalidation trigger'))
                for header, rows in _owner_tables(register_text, 'Accepted Assumptions and Carry-Forward Records') for row in rows))
            if not carried:
                problem(f'item {item_id}: current status contradicts latest disposition Seq {disposition["seq"]}')
        if status in ('OPEN', 'BLOCKED', 'CARRIED') and classification not in ('GATED', 'NON_GATING', 'TECHNICAL_REVIEW'):
            problem(f'item {item_id}: open obligation has contradictory classification {classification}')
        if classification == 'GATED' and status in ('OPEN', 'BLOCKED', 'CARRIED'):
            open_gated.append(item_id)
            if status == 'CARRIED':
                problem(f'item {item_id}: a GATED item cannot be silently carried')
            kind = _unresolved_boundary_kind(item['boundary'])
            if detail:
                detail_class = _md_fields(detail['body'], 'Classification')
                if detail_class and (len(detail_class) != 1 or _leading_token(detail_class[0]) != classification):
                    problem(f'item {item_id}: detail classification contradicts the gated inventory')
                detail_boundary = _md_fields(detail['body'], 'Affected lifecycle boundary')
                if detail_boundary and (len(detail_boundary) != 1 or _unresolved_boundary_kind(detail_boundary[0]) != kind or kind == 'iu' and set(re.findall(r'\bIU-\d+\b', detail_boundary[0], re.I)) != set(re.findall(r'\bIU-\d+\b', item['boundary'], re.I))):
                    kind = 'unknown'
                    problem(f'item {item_id}: detail and inventory affected boundaries disagree')
            # Later-only gates may remain open during unrelated work, but
            # an explicit unknown or mixed boundary is not later authority.
            later = (kind == 'close' and stage != 'close_ready' or kind == 'completion' and not completion
                     or kind == 'entry' and not entry and not completion
                     or kind == 'planning' and stage == 'implementation_readiness' and family == 'baseline')
            if kind == 'iu' and not completion:
                ids = set(re.findall(r'\bIU-\d+\b', item['boundary'], re.I))
                if not entry:
                    later = True  # baseline/IU planning is not execution
                else:
                    unit = _current_prospective_iu(ledger_text, number)
                    if assignment:
                        target = re.fullmatch(r'_hirmos/session/implementation-units/(IU-\d+)\.md', str(assignment))
                        # An assignment-specific target cannot override a
                        # contradictory or missing current prospective record.
                        unit = unit if target and target.group(1) == unit else None
                    later = bool(unit and ids) and unit not in {i.upper() for i in ids}
            if advancing and not later:
                problem(f'item {item_id}: unresolved GATED obligation affects {item["boundary"] or "unknown boundary"}')
        if classification in ('NON_GATING', 'TECHNICAL_REVIEW') and status in ('OPEN', 'BLOCKED', 'CARRIED') and detail:
            triggers = _md_fields(detail['body'], 'Revalidation point')
            if len(triggers) != 1 or _is_placeholder(triggers[0], or_negative=True) or re.match(r'(?i)^(?:unknown|not_applicable)\b', triggers[0]):
                problem(f'item {item_id}: {classification} lacks a recorded revalidation point')
        if detail and status in ('OPEN', 'BLOCKED', 'CARRIED') and classification == 'GATED':
            if _is_placeholder(item['owner'], or_negative=True) or _is_placeholder(item['boundary'], or_negative=True):
                problem(f'item {item_id}: GATED decision owner or affected boundary is unknown')
    for item_id in details.keys() - inventory.keys():
        problem(f'item {item_id}: detail block has no Inventory Summary row')
    # Counts describe the current live roster, not an alternate source of
    # authority. Later-boundary gates and carried assumptions remain counted.
    if stage == 'implementation_readiness' and open_gated:
        feed = _md_sections(register_text, 'Current Checkpoint Feed')
        gates = [table for section in feed for table in _owner_tables(section, 'Gated items to surface')]
        visible = {}
        fields = ('user-facing question', 'recommended baseline', 'why it matters', 'options / answer format', 'what happens after answer')
        for header, rows in gates:
            for row in rows:
                item_id = _named_cell(header, row, 'item id')
                if item_id not in open_gated:
                    continue
                if item_id in visible:
                    problem(f'item {item_id}: duplicate Current Checkpoint Feed gated row')
                visible[item_id] = True
                # An explicit statement that no safe recommendation exists
                # is valid; a missing or placeholder field is not.
                for field in fields:
                    value = _named_cell(header, row, field) or ''
                    if _is_placeholder(value) or field != 'recommended baseline' and re.fullmatch(r'(?i)(?:n/?a|none|not applicable|not_applicable)', value):
                        problem(f'item {item_id}: Current Checkpoint Feed lacks {field}')
        if len(feed) != 1 or not set(open_gated) <= visible.keys():
            problem('Current Checkpoint Feed does not surface every open gated item')
    count = re.match(r'\d+\b', controls.get('gated item count', ''))
    if not count or int(count.group()) != len(open_gated):
        problem('Register Controls gated item count contradicts the open gated inventory')
    if logs:
        problems.extend(_unresolved_review_count_problems(*logs[-1], inventory))
    problems.extend(_unresolved_coverage_problems(register_text, ledger_text, scope_text, state, assignment=assignment))
    return list(dict.fromkeys(problems))

# I3b: independent obligation coverage. The register remains the owner; neither
# the activity summary nor the checkpoint view grants an engineering decision.
_PRODUCER_OUTCOMES = ('ITEMS_FOUND', 'NONE_FOUND', 'NOT_APPLICABLE', 'BLOCKED')
_OPEN_ITEM_STATUSES = ('OPEN', 'BLOCKED', 'CARRIED')
_FEED_FIELDS = {
    'GATED': ('Gated items to surface', ('user-facing question', 'recommended baseline', 'why it matters', 'options / answer format', 'what happens after answer')),
    'NON_GATING': ('Non-gating assumptions to disclose', ('assumption', 'why it is safe enough for now', 'risk', 'scope', 'revalidation point')),
    'TECHNICAL_REVIEW': ('Technical review pointer', ('decision / assumption to inspect', 'artifact/path', 'why it matters', 'how to challenge or change it')),
}


def _recorded_value(value, *, negative=False, unknown=False):
    """A recorded value, not authenticity or semantic sufficiency of evidence."""
    text = _md_plain(value or '')
    if re.match(r'(?i)^UNKNOWN\b', text):
        # UNKNOWN must explain the uncertainty, not be a bare substitute for fact.
        return unknown and bool(re.search(r'(?i)^UNKNOWN\s*(?:[-:;—–(]|because\b)\s*\w', text))
    return not (_is_placeholder(text) or re.match(r'(?i)^(?:TBD|TODO|PENDING)\b', text)
                or re.fullmatch(r'(?i)(?:n/?a|none|not applicable|not_applicable|none yet|same|no)', text)
                or (negative and _is_placeholder(text, or_negative=True)))


def _unresolved_owned_table(text, title, required, problems):
    """One owning table, tolerating blank separators, never examples or fragments."""
    defects = _unresolved_table_problems(text, title, required)
    if defects:
        problems.extend(defects)
        return (), []
    tables = [t for section in _md_sections(text, title) for t in _unresolved_tables(section, True)]
    return tables[0] if tables else ((), [])


def _producer_name(value):
    # Capability/stage names may be followed by a recorded pass annotation.
    text = _md_plain(value or '').casefold()
    text = re.sub(r'\s*(?:\(|,\s*)(?:continue\s+)?pass\s+\d+\)?\s*$', '', text)
    return re.sub(r'[ _-]+', ' ', text).strip()


def _recorded_scope_amendments(scope_text, ledger_text):
    """Identify complete, unique scope-amendment annotations, not new items.

    An AM ID is not exempt merely because of its prefix. Its owning scope row
    and the corresponding typed continuation must both record the amendment.
    This is reference reconciliation, not independent proof of user approval.
    """
    required = ('amendment id', 'trigger / continue pass', 'change',
                'user approval / evidence', 'impact on criteria / validation / close satisfaction', 'ledger pointer')
    problems = []
    header, rows = _unresolved_owned_table(scope_text, 'Scope Amendments', required, problems)
    passes, pass_problems = _continuation_register(ledger_text)
    if problems or pass_problems:
        return set()
    result = set()
    ids = [_named_cell(header, row, 'amendment id') for row in rows]
    for row, amendment in zip(rows, ids):
        if not amendment or not re.fullmatch(r'AM-\d+', amendment) or ids.count(amendment) != 1:
            continue
        values = {col: _named_cell(header, row, col) or '' for col in required}
        if not all(_recorded_value(value, negative=col == 'user approval / evidence') for col, value in values.items()):
            continue
        cited = [_iu_pass_citations(values[col]) for col in ('trigger / continue pass', 'user approval / evidence', 'ledger pointer')]
        if len(cited[0]) != 1 or any(c != cited[0] for c in cited[1:]):
            continue
        number = next(iter(cited[0]))
        matching = [event for event in passes if event['number'] == number]
        if len(matching) != 1:
            continue
        event = matching[0]
        if (not _is_user_command(event['command'], 'hirmos continue') or 'SCOPE_AMENDMENT' not in event['types']
                or event['type_declined'] or _iu_pass_result_conflict(event['raw'])
                or not _recorded_value(event['evidence'], negative=True)
                or not re.search(r'(?<![A-Za-z0-9_-])' + re.escape(amendment) + r'(?![A-Za-z0-9_-])', event['scope_impact'])):
            continue
        result.add(amendment)
    return result


def _unresolved_producer_problems(register_text, ledger_text, scope_text, inventory, state, *, final=False):
    problems = []
    columns = ('contribution id', 'producer', 'lifecycle stage', 'source artifact/evidence', 'outcome')
    header, rows = _unresolved_owned_table(register_text, 'Producer Contributions', columns, problems)
    if not header:
        return problems
    # These are the existing full and compact header spellings in actual records.
    candidate_col = [name for name in header if name.startswith('candidate items')]
    rationale_col = [name for name in header if name in ('producer completeness rationale', 'completeness rationale')]
    if len(candidate_col) != 1 or len(rationale_col) != 1:
        return problems + ['Producer Contributions lacks unique candidate and completeness-rationale columns']
    seen, covered, stages, contributions = set(), set(), set(), []
    close_bindings = []
    amendments = _recorded_scope_amendments(scope_text, ledger_text)
    for row in rows:
        cid, producer, lifecycle, source, raw = [_named_cell(header, row, c) or '' for c in columns]
        if not _recorded_value(cid) or cid in seen:
            problems.append(f'Producer Contributions has missing or duplicate contribution ID {cid!r}')
        seen.add(cid)
        for name, value in (('producer', producer), ('lifecycle stage', lifecycle), ('source artifact/evidence', source), ('completeness rationale', _named_cell(header, row, rationale_col[0]))):
            if not _recorded_value(value):
                problems.append(f'contribution {cid}: missing recorded {name}')
        outcome, err = _leading_status(raw, _PRODUCER_OUTCOMES)
        if not err and any(token != outcome and re.search(r'\b'+token+r'\b', raw) for token in _PRODUCER_OUTCOMES):
            err = 'multiple producer outcomes'
        if err:
            problems.append(f'contribution {cid}: invalid producer outcome: {err}')
            continue
        candidates = _named_cell(header, row, candidate_col[0]) or ''
        # Explicit references in the candidate cell, not in rationale prose.
        ids, missing = _unresolved_item_refs(candidates, inventory)
        if outcome in ('ITEMS_FOUND', 'BLOCKED'):
            # The evidenced legacy form is an explicit "AM-N applied to ..."
            # annotation. Only a uniquely bound scope amendment is non-item
            # context; a bare AM ID, unknown amendment or discovery is not waived.
            annotated = [member.group(1) for part in candidates.split(';')
                         if (member := re.fullmatch(r'\s*`?(AM-\d+)`? applied to [^;]+\s*', part))]
            missing = [item for item in missing if item not in amendments or missing.count(item) != annotated.count(item)]
            if missing:
                problems.append(f'contribution {cid}: candidate(s) {", ".join(missing)} have no Inventory Summary item')
            if not ids:
                problems.append(f'contribution {cid}: {outcome} names no registered material item')
            covered.update(ids)
        else:
            if not candidates.strip() or _is_placeholder(candidates) or re.match(r'(?i)^(?:UNKNOWN|TBD|TODO|PENDING)\b', candidates):
                problems.append(f'contribution {cid}: {outcome} lacks explicit outcome statement')
            if outcome == 'NONE_FOUND' and (ids or missing):
                problems.append(f'contribution {cid}: NONE_FOUND contradicts candidate items')
        stage_name = _producer_name(lifecycle).split(',', 1)[0]
        # The retained producer used the same lifecycle stage with reversed
        # noun order. Normalize this alias only in the lifecycle-stage field.
        stages.add('understand system state' if stage_name == 'system state understanding' else stage_name)
        contributions.append((producer, outcome, _iu_pass_citations(producer) or _iu_pass_citations(source)))
        if _producer_name(producer) == 'update system state':
            close_bindings.append((producer, outcome, _iu_pass_citations(producer) | _iu_pass_citations(source)))
    if not rows:
        problems.append('Producer Contributions has no recorded producer outcome')
    for item_id, item in inventory.items():
        if item['status'] != 'NOT_APPLICABLE' and item_id not in covered:
            problems.append(f'item {item_id}: no independent producer contribution identifies this material item')
    # Actual stage floors; implementation need not be complete before its first
    # assignment. Only named activity records trigger additional capability checks.
    required = {'understand system state', 'design'}
    if state.get('lifecycle_stage') in ('implementation_complete', 'close_ready') or final:
        required.add('implementation')
    if final:
        required.add('update system state')
    for name in sorted(required - stages):
        problems.append(f'Producer Contributions lacks a recorded {name} stage outcome')
    activities = []
    for section in _md_sections(ledger_text, 'Capability / Stage Activity Summary'):
        for h, data in _unresolved_tables(section, True):
            # Legacy activity tables without an outcome column do not claim
            # producer outcomes. Independent stage/coverage checks still apply.
            if not {'unresolved-item producer outcome','producer outcome'}.intersection(h):
                continue
            for row in data:
                name = _named_cell(h, row, 'capability / stage') or _named_cell(h, row, 'capability') or ''
                value = _named_cell(h, row, 'unresolved-item producer outcome') or _named_cell(h, row, 'producer outcome') or ''
                terminal = _named_cell(h, row, 'terminal state / evidence') or ''
                activities.append((name, value, terminal))
    for name, value, terminal in activities:
        token = _leading_token(value)
        passes = _iu_pass_citations(name)
        normalized = _producer_name(name)
        # A close activity may identify the same update-system-state event by
        # its pass plus close suffix. Only that exact capability and explicit
        # pass annotation are supported; no fallback to an unbound contribution.
        close_alias = re.fullmatch(r'(?i)update-system-state \(Continue Pass (\d+) close\)', _md_plain(name))
        if close_alias:
            normalized = 'update system state'
        # A named pre-dispatch milestone is not a completed producer. This
        # narrowly evidenced representation is legal only at the current
        # implementation pass; it cannot supply a stage outcome or survive
        # into completion or close as though it were a result.
        pending = (not final and state.get('status') == 'active'
                   and state.get('lifecycle_stage') == 'implementation'
                   and normalized == 'implementation execution'
                   and passes == {state.get('continuation_pass')}
                   and value.casefold() == 'pending boundary outcome'
                   and terminal.casefold() == 'current assignment milestone reached, transport disposition pending')
        if token not in _PRODUCER_OUTCOMES:
            if _recorded_value(name) and not pending:
                problems.append(f'ledger producer {name!r} lacks a recorded valid producer outcome')
            continue
        named = [(p, o, c) for p, o, c in contributions if _producer_name(p) == normalized]
        # Accept the recorded pass in the contribution's own source citation
        # or name. An unannotated contribution can match a single unambiguous
        # activity only, never serve several passes as repeated evidence.
        single = (sum(_producer_name(n) == normalized for n, _, _ in activities) == 1 and len(named) == 1)
        match = [(p, o) for p, o, c in named if not passes or c == passes or (not c and single)]
        if close_alias:
            # Match exactly one contribution and one activity for the pass;
            # the close suffix must not coalesce separate or conflicting events.
            same_event = [(n, v) for n, v, _ in activities
                          if (not _iu_pass_citations(n) or _iu_pass_citations(n) & passes) and
                          (_producer_name(n) == normalized or re.fullmatch(r'(?i)update-system-state \(Continue Pass \d+ close\)', _md_plain(n)))]
            possible = [(p, o, c) for p, o, c in close_bindings if not c or c & passes]
            match = [(p, o) for p, o, c in possible if c == passes]
            if len(same_event) != 1 or len(possible) != 1 or len(match) != 1:
                match = []
        if not any(o == token for _, o in match):
            problems.append(f'ledger producer {name!r} outcome {token} has no matching Producer Contributions row')
    return problems


def _user_decision_event(source, date, passes, pass_problems):
    """Recognize a recorded user continuation shared by adjacent history rows."""
    match = re.fullmatch(r'user, Continue Pass (\d+)(?: \("[^"\n]+"\))?', source or '', re.I)
    if not match or _iu_pass_citations(date or '') != {int(match.group(1))} or not re.match(r'^\d{4}-\d{2}-\d{2} / pass \d+$', date or '', re.I):
        return None
    number = int(match.group(1))
    events = [r for r in passes if r['number'] == number]
    if pass_problems or len(events) != 1:
        return None
    event = events[0]
    if (not _is_user_command(event['command'], 'hirmos continue') or event['type_declined']
            or _iu_pass_result_conflict(event['raw']) or not _recorded_value(event['evidence'], negative=True)
            or not set(event['types']) & {'ACCEPTANCE_ONLY', 'SCOPE_AMENDMENT'}):
        return None
    return number, date.casefold()


def _unresolved_disposition_problems(register_text, inventory, ledger_text):
    problems = []
    required = ('seq', 'item id', 'disposition', 'decided by/source', 'date/sequence', 'evidence', 'what changed')
    header, rows = _unresolved_owned_table(register_text, 'Disposition History', required, problems)
    revalidated = {}
    previous = None
    passes, pass_problems = _continuation_register(ledger_text)
    for row in rows:
        seq = _named_cell(header, row, 'seq') or ''
        values = {c: _named_cell(header, row, c) or '' for c in required}
        number = int(seq.removeprefix('D-')) if re.fullmatch(r'(?:D-)?\d+', seq) else None
        event = _user_decision_event(values['decided by/source'], values['date/sequence'], passes, pass_problems)
        # "same" is only a shorthand for the shared ledger decision reference
        # in an adjacent, contiguous group of the same recorded user event.
        # Do not inherit an amendment-specific claim, another item result, an
        # automatic revalidation, a different actor/pass, or an unbound note.
        explicit_anchor = bool(event and re.match(r'(?i)^`?SESSION_LEDGER\.md`? Continue Pass ' + str(event[0]) + r'(?!\d)(?:\s*;|$)', values['evidence'])
                               and _iu_pass_citations(values['evidence']) == {event[0]})
        shared = (values['evidence'].casefold() == 'same' and event is not None and previous is not None
                  and number is not None and previous == (number - 1, event)
                  and _leading_token(values['disposition']) in ('RESOLVED', 'ACCEPTED', 'ACCEPTED_AS_BASELINE', 'CARRIED'))
        if shared:
            values['evidence'] = f'SESSION_LEDGER.md Continue Pass {event[0]}'
        previous = (number, event) if number is not None and event is not None and (explicit_anchor or shared) and all(_recorded_value(values[c], negative=c in ('decided by/source','evidence')) for c in required[2:]) else None
        ids, unknown_ids = _unresolved_item_refs(_named_cell(header, row, 'item id') or '', inventory)
        for missing in unknown_ids:
            problems.append(f'Disposition History Seq {seq}: unknown item {missing}')
        for field in required[2:]:
            if not _recorded_value(values[field], negative=field in ('decided by/source', 'evidence')):
                problems.append(f'Disposition History Seq {seq}: lacks recorded {field}')
        # Every disposition, including non-status-bearing revalidation, must
        # identify an actual item. The existing history checker owns ordering.
        if not ids:
            problems.append(f'Disposition History Seq {seq}: no registered item')
        if _leading_token(_named_cell(header, row, 'disposition') or '') in ('REVALIDATED', 'RESOLVED', 'RESOLVE', 'AUTO_RESOLVED_NOW', 'USER_RESOLVED_NOW', 'NO_LONGER_APPLIES', 'MARK_NOT_APPLICABLE'):
            if all(_recorded_value(values[field], negative=field in ('decided by/source', 'evidence')) for field in required[2:]):
                for item_id in ids:
                    revalidated.setdefault(item_id, []).append(values)
    return problems, revalidated


def _unresolved_feed_problems(register_text, inventory, *, final=False):
    problems = []
    feed = _md_sections(register_text, 'Current Checkpoint Feed')
    if len(feed) != 1:
        return ['requires one current Current Checkpoint Feed section']
    body = feed[0]
    for classification, (title, fields) in _FEED_FIELDS.items():
        needed = {i for i, row in inventory.items() if row['classification'] == classification and row['status'] in _OPEN_ITEM_STATUSES}
        sections = _md_sections(body, title)
        visible = set()
        if not sections:
            # Observed compact explicit-empty bullet feed is equivalent only for
            # an empty category. An item list in prose cannot replace its fields.
            label = {'GATED':'Gated items', 'NON_GATING':'Non-gating assumptions', 'TECHNICAL_REVIEW':'Technical-review items'}[classification]
            empty = [v for v in _md_fields(body, label) if re.match(r'(?i)^none(?:\b|[.])', v)]
            if needed or len(empty) != 1:
                problems.append(f'Current Checkpoint Feed lacks {title}')
            continue
        if len(sections) != 1:
            problems.append(f'Current Checkpoint Feed has ambiguous {title} sections')
            continue
        tables = _unresolved_tables(sections[0], True)
        if not tables:
            # A separate explicit empty statement is sufficient for an empty category.
            category = {'GATED':'gated', 'NON_GATING':'non-gating', 'TECHNICAL_REVIEW':'technical-review'}[classification]
            if needed or not re.search(r'(?im)^\s*(?:[-*]\s*)?(?:none\b|no (?:material |active |open )?'+category+r'\b)', sections[0]):
                problems.append(f'Current Checkpoint Feed {title} lacks recorded item rows or explicit empty statement')
            continue
        header, rows = _unresolved_owned_table(body, title, ('item id', *fields), problems)
        if not rows and not needed:
            # An empty canonical table is an explicit empty category at the record
            # level. The output contract still requires the rendered empty statement.
            continue
        for row in rows:
            item_id = _named_cell(header, row, 'item id') or ''
            if item_id.casefold() == 'none' and all(_is_placeholder(v, or_negative=True) for j, v in enumerate(row) if j != header.index('item id')):
                if needed:
                    problems.append(f'Current Checkpoint Feed {title} says none despite live items')
                continue
            if item_id not in needed:
                problems.append(f'Current Checkpoint Feed {title} contains stale, unknown or misclassified item {item_id!r}')
                continue
            if item_id in visible:
                problems.append(f'item {item_id}: duplicate Current Checkpoint Feed row in {title}')
            visible.add(item_id)
            for field in fields:
                value = _named_cell(header, row, field) or ''
                # I3c owner references are for internal mirrors only, not
                # substitutes for required actionable checkpoint content.
                reference_only = _md_plain(value).casefold() in (
                    'see inventory summary', 'derived from inventory summary',
                    'derived from disposition history', 'see detail block')
                if reference_only or not _recorded_value(value, unknown=classification == 'GATED' and field in ('recommended baseline','why it matters','user-facing question')):
                    problems.append(f'item {item_id}: Current Checkpoint Feed lacks {field}')
        for item_id in sorted(needed - visible):
            problems.append(f'item {item_id}: Current Checkpoint Feed does not disclose {classification} item')
    return problems


def _legacy_unresolved_view_problems(register_text, inventory):
    """Optional old category views never own status or discovery.

    Validate identifiable membership when retained; omission is not a failure.
    The required checkpoint feed and independent inventory/history still own
    complete coverage. Semantic equivalence of prose remains Runner review.
    """
    problems = []
    for title, classification in (('Active Gated Items', 'GATED'),
                                  ('Active Non-Gating Items', 'NON_GATING'),
                                  ('Technical Review Items', 'TECHNICAL_REVIEW')):
        seen = set()
        needed = {i for i, item in inventory.items() if item['classification'] == classification
                  and item['status'] in _OPEN_ITEM_STATUSES}
        for section in _md_sections(register_text, title):
            for header, rows in _unresolved_tables(section, True):
                if 'item id' not in header:
                    continue
                for row in rows:
                    item_id = _named_cell(header, row, 'item id') or ''
                    if not item_id or item_id.startswith('<'):
                        continue
                    if item_id.casefold() == 'none' and all(_is_placeholder(value, or_negative=True)
                        for n, value in enumerate(row) if n != header.index('item id')):
                        if needed:
                            problems.append(f'legacy {title} says none despite live items')
                        continue
                    if item_id not in needed or item_id in seen:
                        problems.append(f'legacy {title} contains stale, unknown, duplicate or misclassified item {item_id!r}')
                    seen.add(item_id)
    return problems


def _unresolved_coverage_problems(register_text, ledger_text, scope_text, state, *, final=False, assignment=None):
    """Prospective coverage and disclosure, independently of status/count concordance.

    This validates recorded facts; it does not prove that all uncertainties were
    discovered, that the user approved them, or that the checkpoint was rendered.
    """
    inventory, details, latest, history_items, controls, _existing_problems = _unresolved_records(register_text, active=True)
    problems = []  # existing active/close checks own status and history concordance
    problems.extend(_unresolved_producer_problems(register_text, ledger_text, scope_text, inventory, state, final=final))
    disposition_problems, revalidated = _unresolved_disposition_problems(register_text, inventory, ledger_text)
    problems.extend(disposition_problems)
    # Read the actual inventory fields (not duplicate values in a prose summary).
    index = {}
    for section in _md_sections(register_text, 'Inventory Summary'):
        for h, rows in _unresolved_tables(section, True):
            for row in rows:
                i = _named_cell(h, row, 'item id')
                if i in inventory:
                    index[i] = {c: _named_cell(h, row, c) or '' for c in h}
    for item_id, item in inventory.items():
        if item['status'] == 'NOT_APPLICABLE' and item_id not in details:
            if not latest.get(item_id) or latest[item_id]['status'] != 'NOT_APPLICABLE':
                problems.append(f'item {item_id}: NOT_APPLICABLE without recorded disposition')
            continue
        detail = details.get(item_id)
        if not detail:
            problems.append(f'item {item_id}: material item lacks detail block')
            continue
        body = detail['body']
        live = item['status'] in _OPEN_ITEM_STATUSES
        detail_ids = [_md_plain(v) for v in _md_fields(body,'ID')]
        if detail_ids and detail_ids != [item_id]:
            problems.append(f'item {item_id}: detail ID contradicts owning inventory')
        detail_classes = _md_fields(body,'Classification')
        if detail_classes and (len(detail_classes) != 1 or _leading_token(detail_classes[0]) != item['classification']):
            problems.append(f'item {item_id}: detail classification contradicts owning inventory')
        def field(name, *aliases, fallback='', unknown=False):
            values = [v for label in (name, *aliases) for v in _md_fields(body, label)]
            if len(values) > 1:
                problems.append(f'item {item_id}: ambiguous detail field {name}')
            value = values[0] if values else fallback
            if not _recorded_value(value, unknown=unknown):
                problems.append(f'item {item_id}: detail lacks recorded {name}')
            return value
        for label, col in (('Title','title'), ('Decision owner','owner'), ('Visibility posture','visibility'), ('Affected lifecycle boundary','affected boundary'), ('Current recommendation','current recommendation')):
            field(label, fallback=index.get(item_id, {}).get(col, ''), unknown=label == 'Current recommendation')
        if live:
            field('Description')
            field('Source producer/capability')
            field('Source evidence')
            field('Downstream impact')
            if item['classification'] == 'GATED':
                field('Options / valid answer shape when user input is required', 'Options / valid answer shape', 'Options')
                field('What happens after answer, if user input is required', 'What happens after answer')
            elif item['classification'] in ('NON_GATING', 'TECHNICAL_REVIEW'):
                trigger = field('Revalidation point')
                if item['classification'] == 'NON_GATING':
                    field('Assumption if carried')
                # At the actual affected boundary, require recorded result, not
                # an earlier unrelated positive note or merely a due trigger.
                kind = _unresolved_boundary_kind(trigger)
                if re.fullmatch(r'(?i)(?:before |at )?the affected boundary[.]?', trigger):
                    kind = _unresolved_boundary_kind(item['boundary'])
                stage = state.get('lifecycle_stage')
                # A prospective entry must not be confused with the later result
                # of an execution check. Only an explicitly pre-entry trigger is
                # due at admission; implementation/IU results are due at completion.
                completed = stage in ('implementation_complete','close_ready') or final
                due = (kind in ('entry','planning','iu','completion') and completed
                       or kind == 'entry' and stage == 'implementation' and bool(re.match(r'(?i)^before\b|^(?:pre[- ]edit|admission)', trigger))
                       or kind == 'close' and final)
                if due and item['status'] != 'BLOCKED' and not (final and latest.get(item_id, {}).get('token') == 'APPROVED_CARRY_FORWARD'):
                    matches = []
                    for h, rows in _owner_tables(register_text, 'Downstream Revalidation History'):
                        for row in rows:
                            ids, _ = _unresolved_item_refs(_named_cell(h, row, 'items revalidated') or '', inventory)
                            event_trigger = _named_cell(h, row, 'trigger') or ''
                            # Historical records annotate the exact trigger with
                            # its Continue pass. Interpret that observed form
                            # without discarding its chronology or accepting
                            # arbitrary trailing prose as a different boundary.
                            annotated = re.fullmatch(r'(.*?)\s+\((?:Continue )?Pass (\d+)\)', event_trigger, re.I)
                            event_kind = _unresolved_boundary_kind(annotated.group(1) if annotated else event_trigger)
                            if item_id in ids and event_kind == kind:
                                if kind == 'iu' and set(re.findall(r'\bIU-\d+\b', trigger, re.I)) != set(re.findall(r'\bIU-\d+\b', event_trigger, re.I)):
                                    continue
                                matches.append((h,row,int(annotated.group(2)) if annotated else None))
                    result = _named_cell(matches[-1][0],matches[-1][1],'result') or '' if matches else ''
                    affected = _named_cell(matches[-1][0],matches[-1][1],'controls affected') or '' if matches else ''
                    # Result cites the actual disposition event rather than a
                    # second unbound PASS. Event must follow the status-bearing
                    # disposition that established the currently live item.
                    cited = {int(n) for n in re.findall(r'(?i)\b(?:Disposition(?: History)?|register)\s+Seq\s+(?:D-)?(\d+)\b', result)}
                    current_seq = latest.get(item_id,{}).get('seq',0)
                    events = [event for event in revalidated.get(item_id,[]) if re.fullmatch(r'(?:D-)?\d+',event['seq']) and int(event['seq'].removeprefix('D-')) in cited and int(event['seq'].removeprefix('D-')) >= current_seq and _leading_token(event['disposition']) == 'REVALIDATED']
                    annotated_pass = matches[-1][2] if matches else None
                    if annotated_pass is not None:
                        number = state.get('continuation_pass')
                        if not (annotated_pass > 0 and type(number) is int and annotated_pass <= number):
                            events = []
                        else:
                            events = [e for e in events if _iu_pass_citations(' '.join((e['disposition'], e['date/sequence'], e['evidence']))) == {annotated_pass}]
                    # Current-boundary revalidation in a continuation must cite
                    # the actual pass. Earlier completed plan/IU results can be
                    # retained; a new disposition makes old results stale.
                    if kind in ('entry','completion','close'):
                        number = state.get('continuation_pass')
                        if type(number) is int and number > 0:
                            events = [e for e in events if _iu_pass_citations(' '.join((e['disposition'], e['date/sequence'], e['evidence']))) == {number}]
                    verdict, verdict_problem = _leading_status(result, ('PASS','REVALIDATED','SATISFIED','PARTIAL','BLOCKED','FAIL','NOT_RUN','NOT_APPLICABLE'))
                    if any(re.search(r'(?i)\b'+word+r'\b', result) for word in ('FAIL','BLOCKED','NOT_RUN')) or (verdict in ('PASS','REVALIDATED','SATISFIED') and re.search(r'(?i)\b(?:PARTIAL|NOT_APPLICABLE)\b', result)):
                        verdict_problem = 'contradictory revalidation verdict'
                    if not matches or not events or verdict_problem or verdict not in ('PASS','REVALIDATED','SATISFIED') or not _recorded_value(affected):
                        problems.append(f'item {item_id}: due revalidation lacks recorded result and disposition evidence at {kind} (FACT: Downstream Revalidation History / Result and Disposition History; actual verdict {verdict or "missing/unreadable"}; expected applicable reconciled PASS/REVALIDATED/SATISFIED with bound evidence; current Continue pass {state.get("continuation_pass")!r}; matching result {bool(matches)}, matching disposition {bool(events)}, controls recorded {_recorded_value(affected)})')
                        if verdict in ('PARTIAL', 'NOT_APPLICABLE'):
                            problems.append(f'item {item_id}: {verdict.lower().replace("_", "-")} revalidation requires reconciliation before affected advancement')
        else:
            # Earlier real parcel records combine description/source and
            # assumption/downstream impact on one line. The producer/history
            # records preserve independent source and disposition provenance.
            field('Description', 'Description and source')
            combined_impact = re.search(r'(?im)^- Assumption if carried:.*?\bDownstream impact:\s*(.+)$', body)
            field('Downstream impact', fallback=combined_impact.group(1) if combined_impact else '')
            if not latest.get(item_id):
                problems.append(f'item {item_id}: terminal status lacks disposition history')
        if final and item['status'] in _OPEN_ITEM_STATUSES:
            token = latest.get(item_id, {}).get('token')
            verdicts = {_leading_token(v) for sec in _md_sections(scope_text,'Close verdict') for v in _md_fields(sec,'Verdict')}
            ledger_results = {_leading_token(v) for v in _md_fields(_md_content(ledger_text),'Close result')}
            nonnormal = (bool(verdicts & {'PARTIAL','BLOCKED','FAILED'} or ledger_results & {'CLOSED_PARTIAL','CLOSED_BLOCKED','CLOSED_FAILED'}) and 'ACCEPTED' not in verdicts and 'CLOSED_ACCEPTED' not in ledger_results)
            if not (item['status'] == 'CARRIED' and token == 'APPROVED_CARRY_FORWARD' or nonnormal and item['status'] == 'BLOCKED' and token in ('BLOCKING_UNRESOLVED','BLOCKED')):
                problems.append(f'item {item_id}: live obligation has no eligible final close disposition')
    problems.extend(_legacy_unresolved_view_problems(register_text, inventory))
    problems.extend(_unresolved_feed_problems(register_text, inventory, final=final))
    if final and state.get('status') == 'active':
        boundary = controls.get('last direct review boundary','')
        logs = [(h,row) for sec in _md_sections(ledger_text,'Unresolved Register Direct Review Log') for h,rows in _unresolved_tables(sec,True) for row in rows]
        if not logs or _unresolved_review_family(boundary) != 'close':
            problems.append('final close requires current close-boundary direct register review and ledger record')
        else:
            h,row = logs[-1]
            problems.extend(_unresolved_review_count_problems(h, row, inventory))
            logged = _named_cell(h,row,'boundary') or ''
            number = state.get('continuation_pass')
            citations = _iu_pass_citations(boundary) | _iu_pass_citations(logged)
            if (_unresolved_review_family(logged) != 'close' or (type(number) is int and number > 0 and citations != {number})
                    or _leading_status(_named_cell(h,row,'register reviewed directly?') or '', ('YES','NO'), approving='YES') != ('YES',None)
                    or not _recorded_value(_named_cell(h,row,'evidence pointer'))
                    or _leading_token(_named_cell(h,row,'blocking status') or '') != _leading_token(controls.get('blocking status',''))):
                problems.append('final close direct-review ledger does not establish current close boundary, pass and recorded review')
        accepted = any(_leading_token(v)=='ACCEPTED' for sec in _md_sections(scope_text,'Close verdict') for v in _md_fields(sec,'Verdict')) or any(_leading_token(v)=='CLOSED_ACCEPTED' for v in _md_fields(_md_content(ledger_text),'Close result'))
        if accepted and (_leading_status(controls.get('last direct review result',''),('CLEAR','BLOCKED','PARTIAL','NOT_REVIEWED'),approving='CLEAR') != ('CLEAR',None)
                         or _leading_status(controls.get('blocking status',''),('NOT_BLOCKED','BLOCKED'),approving='NOT_BLOCKED') != ('NOT_BLOCKED',None)):
            problems.append('accepted close requires actual CLEAR and NOT_BLOCKED direct review')
    return list(dict.fromkeys(problems))


# Delivery uses its own existing feed, disposition and inheritance owners. It
# does not acquire a second session inventory or a new checkpoint format.
_DELIVERY_FEED_FIELDS = {
    'GATED': ('Gated delivery items', ('Question / decision needed', 'Recommendation', 'Why this matters', 'Options / answer format', 'Downstream impact if unresolved'), ('OPEN', 'ANSWERED', 'DEFERRED', 'BLOCKED', 'NOT_APPLICABLE'), ('OPEN', 'BLOCKED')),
    'NON_GATING': ('Non-gating delivery assumptions', ('Assumption', 'Why non-gating', 'Risk', 'Revalidation point'), ('CARRIED', 'REVALIDATED', 'SUPERSEDED', 'BLOCKED'), ('CARRIED', 'BLOCKED')),
    'TECHNICAL_REVIEW': ('Technical-review delivery items', ('Decision / assumption', 'Why it matters', 'Inspectable artifact/path', 'Challenge/change path'), ('REVIEWABLE', 'ACCEPTED', 'CHANGED', 'BLOCKED'), ('REVIEWABLE', 'BLOCKED')),
}
_DELIVERY_SCOPE_PATH = r'_hirmos/system/delivery/([A-Za-z0-9][A-Za-z0-9._-]*)/DELIVERY_SCOPE\.md'
_DELIVERY_REGISTER_PATH = r'_hirmos/system/delivery/[A-Za-z0-9][A-Za-z0-9._-]*/unresolved-items\.md'


def _delivery_unresolved_records(text):
    """Read the delivery template's actual bullet fields and independent tables."""
    problems, visible, dispositions, inheritance = [], {}, {}, []
    live_dispositions = set()
    feeds = _md_sections(text, 'Current Checkpoint Feed')
    if len(feeds) != 1:
        problems.append('delivery requires one Current Checkpoint Feed')
    else:
        for classification, (title, fields, permitted, live_statuses) in _DELIVERY_FEED_FIELDS.items():
            sections = _md_sections(feeds[0], title)
            if len(sections) != 1:
                problems.append(f'delivery Current Checkpoint Feed requires one {title} section')
                continue
            section = sections[0]
            blocks = re.split(r'(?im)^ {0,3}(?:[-*+]\s+)?[`*]*ID[`*]*\s*:[`*]*\s*', section)
            if len(blocks) == 1:
                if not re.search(r'(?im)^\s*(?:[-*]\s*)?(?:none\.?|no (?:material |active |open )?(?:gated|non-gating|technical-review)\b.*)$', section):
                    problems.append(f'delivery Current Checkpoint Feed {title} lacks items or explicit empty category')
                continue
            if re.search(r'(?im)^\s*(?:[-*]\s*)?none\.?\s*$', blocks[0]):
                problems.append(f'delivery Current Checkpoint Feed {title} contradicts its explicit empty category')
            for block in blocks[1:]:
                item_id, _, body = block.partition('\n')
                item_id = _md_plain(item_id)
                if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_.-]*', item_id) or item_id.lower() in ('none', 'unknown', 'tbd'):
                    problems.append(f'delivery {title} lacks a concrete item ID')
                    continue
                if item_id in visible:
                    problems.append(f'delivery item {item_id}: duplicate Current Checkpoint Feed identity')
                    continue
                values = _md_fields(body, 'Status')
                status, error = _leading_status(values[0], permitted) if len(values) == 1 else (None, 'missing or ambiguous status')
                if error:
                    problems.append(f'delivery item {item_id}: {error}')
                visible[item_id] = (classification, status in live_statuses, status)
                for field in fields:
                    vals = _md_fields(body, field)
                    if len(vals) != 1 or not _recorded_value(vals[0], unknown=classification == 'GATED' and field in ('Recommendation', 'Question / decision needed', 'Why this matters')) or _md_plain(vals[0]).casefold() in ('see inventory summary', 'see disposition', 'see detail block'):
                        problems.append(f'delivery item {item_id}: Current Checkpoint Feed lacks {field}')
    # These tables are the independent delivery owners, not an invented roster.
    # A ready checkpoint needs actual disposition and inheritance owners even
    # when the current rows are empty; incomplete preparation is checked separately.
    for title, columns in (
        ('Delivery Baseline Disposition', ('item id', 'classification', 'decision / disposition', 'reflected in delivery authority?', 'evidence / pointer')),
        ('Phase / Session Inheritance', ('item id', 'affects phase/session', 'required inheritance action', 'session unresolved item needed?', 'status')),
    ):
        header, rows = _unresolved_owned_table(text, title, columns, problems)
        for row in rows:
            item = {c: _named_cell(header, row, c) or '' for c in columns}
            iid = item['item id']
            if not iid or iid.casefold() == 'none':
                if any(not _is_placeholder(v,or_negative=True) for c,v in item.items() if c!='item id'):
                    problems.append(f'delivery {title} has an item row without concrete identity')
                continue
            if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_.-]*',iid):
                problems.append(f'delivery {title} has invalid item identity {iid!r}')
                continue
            if title == 'Delivery Baseline Disposition':
                cl = item['classification'].upper().replace('-', '_')
                reflected, err = _leading_status(item['reflected in delivery authority?'], ('YES','NO','NOT_APPLICABLE'), approving='YES')
                if iid in dispositions or cl not in _DELIVERY_FEED_FIELDS or err or not all(_recorded_value(item[c]) for c in ('decision / disposition', 'evidence / pointer')):
                    problems.append(f'delivery item {iid}: incomplete, conflicting or duplicate disposition')
                else:
                    dispositions[iid] = (cl, reflected)
                    if _leading_token(item['decision / disposition']) in ('OPEN','PENDING','CARRIED','REVIEWABLE','BLOCKED'):
                        live_dispositions.add(iid)
            else:
                needed, err = _leading_status(item['session unresolved item needed?'], ('YES','NO'), approving='YES')
                if err or not all(_recorded_value(item[c]) for c in ('affects phase/session', 'required inheritance action')) or (_leading_token(item['status']) != 'PENDING' and not _recorded_value(item['status'])):
                    problems.append(f'delivery item {iid}: incomplete inheritance record')
                else:
                    inheritance.append((iid, item['affects phase/session'], needed, item['status']))
    for iid, (cl, live, status) in visible.items():
        if iid not in dispositions or dispositions[iid][0] != cl:
            problems.append(f'delivery item {iid}: feed lacks matching independent disposition classification')
        elif not live and (dispositions[iid][1] == 'NO' or iid in live_dispositions):
            problems.append(f'delivery item {iid}: terminal feed contradicts unreflected disposition')
    for iid, (cl, reflected) in dispositions.items():
        if (reflected == 'NO' or iid in live_dispositions) and (iid not in visible or not visible[iid][1]):
            problems.append(f'delivery item {iid}: Current Checkpoint Feed omits pending {cl} item')
    keys = set()
    for iid, target, needed, status in inheritance:
        key = (iid, target.casefold())
        if key in keys:
            problems.append(f'delivery item {iid}: duplicate inheritance relation for {target}')
        keys.add(key)
        if iid not in dispositions:
            problems.append(f'delivery item {iid}: inheritance lacks owning disposition')
        if needed == 'YES' and _leading_token(status) == 'PENDING' and (iid not in visible or not visible[iid][1]):
            problems.append(f'delivery item {iid}: pending inheritance lacks current feed disclosure')
    return visible, dispositions, inheritance, problems


# Delivery close uses the same existing independent disposition and inheritance
# owners as delivery readiness. The five close classifications are already in
# the delivery register protocol; do not read them out of instructional prose.
_DELIVERY_CLOSE_RESULTS = {
    'ACCEPTED':'full', 'CLOSED':'full', 'PASS':'full', 'CLOSED_ACCEPTED':'full',
    'COMPLETE':'full', 'COMPLETED':'full', 'PARTIAL':'partial',
    'CLOSED_PARTIAL':'closed_partial', 'ACCEPTED_WITH_LIMITATIONS':'closed_partial',
    'NOT_READY':'hold', 'BLOCKED':'hold', 'FAILED':'hold', 'REJECTED':'hold',
    'DEFERRED':'hold', 'CANCELLED':'hold', 'SUPERSEDED':'hold',
}
_DELIVERY_CLOSE_TOKENS = ('RECONCILED', 'CARRY_FORWARD', 'BLOCKING', 'SUPERSEDED', 'NOT_APPLICABLE',
                          'ANSWERED', 'REVALIDATED', 'ACCEPTED', 'CHANGED')
_CF_ID = r'(?<![A-Za-z0-9_-])CF-\d{8}-\d{3}(?![A-Za-z0-9_-])'


def _delivery_close_values(scope_text):
    """Filled values from the owning close sections; not arbitrary prose."""
    direct = re.split(r'(?m)^## ', _md_content(scope_text), maxsplit=1)[0]
    sections = [direct, *_md_sections(scope_text, 'Delivery Close Verification')]
    values = [v for body in sections for label in ('Close result','Delivery result','Delivery verdict','Delivery status','Final delivery result') for v in _md_fields(body,label)]
    for section in _md_sections(scope_text,'Compact Derived Delivery Close Posture'):
        for h,rows in _unresolved_tables(section,True):
            values.extend(_named_cell(h,row,'value') or '' for row in rows if (_named_cell(h,row,'posture field') or '').casefold()=='delivery result')
    return values


def _delivery_close_posture(scope_text, plan_text, delivery_id):
    """Actual close-result owner, compact derived row and explicit completed index.

    An accepted baseline, an accepted phase, and an instructional choice list
    are not a claim of delivery closure. PARTIAL can be a nonterminal outcome.
    """
    values = _delivery_close_values(scope_text)
    outcomes, problems = set(), []
    for v in values:
        raw = _md_plain(v).upper().removeprefix('DERIVED_')
        # Filled status values only; an unfilled template list is not a verdict.
        token, error = _leading_status(raw, tuple(_DELIVERY_CLOSE_RESULTS), approving=_leading_token(raw))
        if not error:
            outcomes.add(_DELIVERY_CLOSE_RESULTS[token])
        elif _DELIVERY_CLOSE_RESULTS.get(_leading_token(raw)) in ('full','partial','closed_partial'):
            problems.append('ambiguous actual delivery-close result')
    path = f'_hirmos/system/delivery/{delivery_id}/DELIVERY_SCOPE.md'
    for section in _md_sections(plan_text,'Delivery Index'):
        for h,rows in _unresolved_tables(section,True):
            for row in rows:
                if _named_cell(h,row,'delivery id') != delivery_id or _named_cell(h,row,'scope file') != path:
                    continue
                # "accepted" can mean baseline accepted. Only explicit
                # completed/closed labels claim terminal delivery here.
                value = (_named_cell(h,row,'status') or '').upper()
                if value in ('COMPLETE','COMPLETED','CLOSED','CLOSED_ACCEPTED','CLOSED_PARTIAL','ACCEPTED_WITH_LIMITATIONS'):
                    outcomes.add(_DELIVERY_CLOSE_RESULTS[value])
    # A compact PARTIAL posture can accompany a specifically CLOSED_PARTIAL
    # result, but full and partial or hold claims must never override each other.
    if outcomes == {'partial','closed_partial'}:
        outcomes = {'closed_partial'}
    if outcomes & {'full','partial','closed_partial'} and len(outcomes)>1:
        return None, problems+['conflicting actual delivery-close results']
    return next(iter(outcomes),None), problems


def _delivery_completion_signals(scope_text, plan_text, delivery_id):
    """Terminal delivery claims only, not proof of successful closure.

    A roadmap terminal claim is still checked by the close-disposition guard.
    No number of accepted *materialized* phases proves that all planned work
    has closed. A nonterminal PARTIAL remains distinct from CLOSED_PARTIAL.
    """
    posture, problems = _delivery_close_posture(scope_text, plan_text, delivery_id)
    signals = [f"recorded delivery close claim: {posture}"] if posture in ('full', 'closed_partial') and not problems else []
    return signals, problems


def _delivery_authority_values(scope_text):
    direct = re.split(r'(?m)^## ', _md_content(scope_text), maxsplit=1)[0]
    return [_md_plain(v) for v in (_md_fields(direct, 'Authority status') or _md_fields(direct, 'Status'))]


def _phase_lifecycle(text):
    """The leading phase-owner metadata, not a lifecycle word in later prose."""
    direct = re.split(r'(?m)^## ', _md_content(text), maxsplit=1)[0]
    values = _md_fields(direct, 'Lifecycle status')
    return _md_plain(values[0]).upper() if len(values) == 1 else 'UNKNOWN'


def _phase_status_pointer_problems(root, plan_text, state_text):
    """Check existing phase status projections against fully qualified owners.

    Preserve the two observed older projections: a phase path in Delivery Index
    and a compact phase/status note on its own delivery status row. Explicit
    phase tables are authoritative navigation caches when present. During the
    active prearchive transaction the selected phase can have its terminal
    owner status staged; its live pointer must remain until publication.
    """
    try:
        state = json.loads(state_text) if state_text else {}
    except (TypeError, ValueError):
        state = {}
    problems = []
    owners = {'_hirmos/' + p.relative_to(root).as_posix(): _phase_lifecycle(p.read_text(errors='ignore'))
              for p in sorted((root / 'system/delivery').glob('*/phases/PHASE-*.md')) if p.is_file()}
    terminal = {'ACCEPTED', 'CLOSED', 'PARTIAL'}
    known = set(owners)
    explicit = []
    explicit_tables = 0
    for header, rows in _owner_tables(plan_text, 'Delivery Status Pointer Index'):
        # Actual observed Phase / Final status / Owning phase file form.
        # Recognize an incomplete table as a defect, not an excuse to fall
        # back to unrelated prose.
        if any(c in header for c in ('phase', 'owning phase file', 'final status')):
            explicit_tables += 1
            if any(header.count(c) != 1 for c in ('phase', 'final status', 'owning phase file')):
                problems.append('incomplete or ambiguous phase status pointer columns')
                continue
            explicit.extend(((_named_cell(header, r, 'phase') or '',
                              _named_cell(header, r, 'owning phase file') or '',
                              _named_cell(header, r, 'final status') or '') for r in rows))
    if explicit_tables > 1:
        problems.append('multiple current phase status pointer tables')
    projected = {}
    for identity, path, status in explicit:
        if path not in known or Path(path).stem != identity:
            problems.append(f'phase status pointer {identity}: missing or wrong owning phase file {path}')
            continue
        if path in projected:
            problems.append(f'duplicate phase status pointer for {path}')
        projected[path] = status.upper()
        if status.upper() != owners[path]:
            problems.append(f'phase status pointer {path}: observed {status!r}, owner {owners[path]}')
    # Legacy path-bearing rows still identify exactly one phase.
    legacy = {}
    for identity, path, status in _delivery_index_rows(plan_text):
        # An earlier path-bearing Phase row may point to its containing
        # DELIVERY_SCOPE.md rather than directly to the phase. Resolve only
        # that exact parent and ID, never a similarly numbered other phase.
        if (re.fullmatch(r'PHASE-[A-Za-z0-9._-]+', identity) and
                re.fullmatch(r'_hirmos/system/delivery/[^/]+/DELIVERY_SCOPE\.md', path)
                and (root / path.removeprefix('_hirmos/')).is_file()):
            path = path.rsplit('/', 1)[0] + f'/phases/{identity}.md'
        if path in known and identity == Path(path).stem:
            legacy.setdefault(path, []).append(status.upper())
    notes = {}
    for header, rows in _owner_tables(plan_text, 'Delivery Status Pointer Index'):
        for row in rows:
            identity = _named_cell(header, row, 'delivery') or ''
            source = _named_cell(header, row, 'owning status source') or ''
            note = _named_cell(header, row, 'notes') or ''
            if source == f'_hirmos/system/delivery/{identity}/DELIVERY_SCOPE.md':
                notes.setdefault(identity, []).append(note)
    for path, status in owners.items():
        if status not in terminal:
            continue
        identity = Path(path).stem
        delivery = Path(path).parts[-3]
        old = legacy.get(path, [])
        if path in projected:
            if old and old != [status]:
                problems.append(f'phase status pointer {path}: legacy row contradicts owner {status}')
            continue
        if explicit_tables:
            problems.append(f'missing close/status row for {path}')
            continue
        if old:
            if old != [status]:
                problems.append(f'phase status pointer {path}: legacy row disagrees with owner {status}')
            continue
        matches = [m[1].upper() for note in notes.get(delivery, []) for m in re.finditer(
            r'(?i)(?:^|;\s*)' + re.escape(identity) + r'\s+(accepted|closed|partial)(?=$|[;.,\s])', note)]
        if matches == [status]:
            continue
        if (not matches and state.get('status') == 'active' and state.get('lifecycle_stage') == 'close_ready'
                and state.get('active_phase') == path and state.get('recommended_next_command') == 'hirmos close'):
            continue
        problems.append(f'missing close/status row for {path} (owner {status})')
    for path, status in owners.items():
        if status not in terminal:
            continue
        scope = root / (path.rsplit('/phases/', 1)[0] + '/DELIVERY_SCOPE.md').removeprefix('_hirmos/')
        if not scope.is_file():
            continue
        values = []
        recognized = False
        for header, rows in (table for title in ('Phase Plan', 'Phase Plan / Phase Coverage Plan')
                             for table in _owner_tables(scope.read_text(errors='ignore'), title)):
            id_col = 'phase id' if 'phase id' in header else 'phase'
            status_col = 'lifecycle status' if 'lifecycle status' in header else 'status'
            path_col = next((c for c in ('future file path', 'phase file', 'phase path') if c in header), '')
            if not path_col or not all(c in header for c in (id_col, status_col)):
                continue
            recognized = True
            for row in rows:
                if _named_cell(header, row, id_col) == Path(path).stem:
                    values.append((_named_cell(header, row, path_col), (_named_cell(header, row, status_col) or '').upper()))
        if recognized and values != [(path, status)]:
            problems.append(f'parent Phase Plan pointer {path}: expected one row with owner {status}, found {values!r}')
    return problems


def _delivery_index_rows(plan_text):
    for section in _md_sections(plan_text, 'Delivery Index'):
        for header, rows in _unresolved_tables(section, True):
            for row in rows:
                identity = _named_cell(header, row, 'delivery id') or ''
                if re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', identity):
                    yield identity, _named_cell(header, row, 'scope file') or '', _named_cell(header, row, 'status') or ''


def _delivery_roadmap_problems(root, plan_text):
    """Structural concordance of the current project-coverage representation.

    Semantic completeness against raw sources is a Design/owner review, not a
    parser assertion. Older roadmap matrices remain readable. This check is
    triggered by the actual new coverage table, not by a version marker.
    """
    columns = ('request source / scope', 'delivery id(s)', 'planning disposition', 'evidence / rationale and reconsideration boundary')
    matrices = [(h, rows) for body in _md_sections(plan_text, 'Delivery Coverage Matrix')
                for h, rows in _unresolved_tables(body, True) if any(c in h for c in columns[:3])]
    if not matrices:
        return []
    if len(matrices) != 1 or any(matrices[0][0].count(c) != 1 for c in columns):
        return ['ambiguous or incomplete project delivery coverage table']
    problems, indexed = [], {}
    for identity, path, status in _delivery_index_rows(plan_text):
        expected = f'_hirmos/system/delivery/{identity}/DELIVERY_SCOPE.md'
        if identity in indexed:
            problems.append(f'duplicate delivery index identity {identity}')
        indexed[identity] = (path, status.upper())
        scope = root / expected.removeprefix('_hirmos/')
        if path != expected or not scope.is_file() or scope.resolve() != scope.absolute():
            problems.append(f'delivery {identity}: index lacks actual canonical scope')
            continue
        values = _delivery_authority_values(scope.read_text(encoding='utf-8'))
        if status.upper() == 'PLANNED':
            if len(values) != 1 or values[0].upper() not in ('DRAFT','PROPOSED'):
                problems.append(f'delivery {identity}: planned index requires preliminary, unaccepted scope')
            if list((scope.parent / 'phases').glob('PHASE-*.md')):
                problems.append(f'delivery {identity}: preliminary planned scope has materialized phase authority')
    h, rows = matrices[0]
    dispositions = ('ALLOCATED','SHARED','CONDITIONAL','DEFERRED','EXCLUDED','UNRESOLVED')
    sources, mapped = set(), set()
    for row in rows:
        source, targets, disposition, reason = [(_named_cell(h,row,c) or '') for c in columns]
        if not all((source, disposition, reason)) or any(_is_placeholder(v) for v in (source,reason)):
            problems.append('project delivery coverage row lacks source, disposition or rationale')
            continue
        if source in sources:
            problems.append(f'duplicate project delivery coverage source: {source}')
        sources.add(source)
        if disposition.upper() not in dispositions:
            problems.append(f'project delivery coverage {source}: invalid or ambiguous disposition')
            continue
        # IDs are individually exact, not substring matches. Empty/none is
        # valid for a real unresolved or excluded allocation.
        ids = [] if targets.casefold() in ('','none','n/a','not applicable','-','—') else [v.strip().strip('`*') for v in re.split(r'[,;]', targets)]
        unknown = set(ids)-set(indexed)
        if unknown:
            problems.append(f'project delivery coverage {source}: unknown delivery identity')
        if disposition.upper() in ('ALLOCATED','SHARED') and not ids:
            problems.append(f'project delivery coverage {source}: allocated scope lacks delivery identity')
        mapped.update(set(ids)&set(indexed))
    if not sources:
        problems.append('project delivery coverage table has no actual source allocation')
    if not indexed:
        problems.append('project delivery coverage table has no defined delivery')
    # Historical completed/excluded entries can remain in the index, even if
    # outside the scope of this new request; do not demand their reallocation.
    for identity, (_,status) in indexed.items():
        if status in ('PLANNED','PROPOSED','READY_FOR_BASELINE_REVIEW') and identity not in mapped:
            problems.append(f'delivery {identity}: planned/candidate scope lacks request allocation')
    return list(dict.fromkeys(problems))


def _delivery_has_proposed_requirement_rows(scope_text):
    """Read the actual legacy requirement status column, not decision prose."""
    for header, rows in _md_tables(_md_content(scope_text)):
        if 'status' not in header or not ('requirement' in header or 'requirement id' in header):
            continue
        key = 'requirement id' if 'requirement id' in header else 'id'
        for row in rows:
            identity = _named_cell(header, row, key) or ''
            if re.fullmatch(r'(?:FR|NFR)-[A-Za-z0-9_.-]+', identity, re.I) and (_named_cell(header, row, 'status') or '').upper() == 'PROPOSED':
                return True
    return False

def _delivery_close_cf_problem(root, parent, item_id, cfid, carry_text, delivery_items):
    """Bind a transfer to the existing durable target and actual close triage.

    Use the existing session/local source reference or archive reference. A
    delivery-only candidate names the register and item in the ledger; an
    inherited local candidate may instead use its existing bound parent link.
    This checks recorded authority, not authenticity of user approval.
    """
    active_fields = ('cf id','type','owner','future-session instruction','evidence needed','source session','source local id','source ref','approval / deferral source','status')
    resolved_fields = ('cf id','source ref','resolution basis','evidence posture','resolved at','resolved by / authority','current-state update pointer')
    matches, problems = [], []
    for active,title,fields in ((True,'Active Carry-Forward Register',active_fields),(False,'Resolved Carry-Forward Register',resolved_fields)):
        h,rows = _unresolved_owned_table(carry_text,title,fields,problems)
        matches.extend((active,{c:_named_cell(h,row,c) or '' for c in fields}) for row in rows if _named_cell(h,row,'cf id')==cfid)
    if problems or len(matches)!=1:
        return 'requires exactly one readable durable target '+cfid
    active,row = matches[0]
    ref = row['source ref']
    local = re.fullmatch(r'([A-Za-z0-9][A-Za-z0-9._-]*):([A-Za-z][A-Za-z0-9_.-]*)',ref)
    archive = re.fullmatch(r'_hirmos/system/history/sessions/([A-Za-z0-9][A-Za-z0-9._-]*)',ref)
    if not (local or archive):
        return 'durable target lacks an actual close-session source identity'
    sid = (local or archive)[1]
    if not all(_recorded_value(v,negative=k in ('approval / deferral source','resolved by / authority')) or k=='source local id' and not local and _is_placeholder(v,or_negative=True) for k,v in row.items()):
        return 'durable target lacks complete recorded obligation/evidence fields'
    if active and (row['source session']!=sid or (row['source local id']!=local[2] if local else not _is_placeholder(row['source local id'],or_negative=True)) or row['status']!='ACTIVE'):
        return 'durable target source session/local identity or status contradicts Source ref'
    # Prefer the actual active source only when its session identity matches;
    # later resolution retains the original archived source without rewriting it.
    session = root/'session'
    if _session_state_value(session,'session_id')==sid and _session_state_value(session,'status')=='active':
        if not active or _session_state_value(session,'lifecycle_stage') not in ('implementation_complete','close_ready'):
            return 'new delivery deferral requires an active durable target at close'
    else:
        session = root/'system/history/sessions'/sid
        if _session_state_value(session,'status') not in ('closed','archived','accepted','closed_accepted','closed_partial'):
            return 'durable target lacks a closed or archived source session'
    ledger = session/'SESSION_LEDGER.md'
    if not ledger.is_file() or _session_state_value(session,'session_id')!=sid:
        return 'durable target lacks its actual close-session ledger'
    # If using a local inherited item, prove the parent link from that item's
    # own source fields, not an unrelated appearance in the ledger.
    linked = False
    if local:
        reg = session/'unresolved-items.md'
        if reg.is_file():
            inventory,details,latest,_,_,_ = _unresolved_records(reg.read_text(encoding='utf-8'),active=True)
            detail = details.get(local[2],{})
            source = ' '.join(_md_fields(detail.get('body',''),'Source evidence')+_md_fields(detail.get('body',''),'Description and source'))
            linked = local[2] in inventory and set(re.findall(_DELIVERY_REGISTER_PATH,source))=={parent} and _unresolved_known_ids_in(source,delivery_items)==[item_id]
            if not linked or latest.get(local[2],{}).get('token')!='APPROVED_CARRY_FORWARD':
                return 'durable local source lacks matching approved inherited item'
        else:
            return 'durable local source register is missing'
    approvals = []
    h,rows = _unresolved_owned_table(ledger.read_text(encoding='utf-8'),'Close-Time Carry-Forward Candidate Review',('candidate','disposition','user approval for deferral','evidence pointer'),problems)
    for r in rows:
        candidate = _named_cell(h,r,'candidate') or ''
        paths = set(re.findall(_DELIVERY_REGISTER_PATH,candidate))
        match = paths=={parent} and _unresolved_known_ids_in(candidate,delivery_items)==[item_id]
        if not match and not (linked and not paths and local[2] in _unresolved_known_ids_in(candidate,{local[2]:None})):
            continue
        token,error = _leading_status(_named_cell(h,r,'disposition') or '',('APPROVED_CARRY_FORWARD','AUTO_RESOLVED_NOW','USER_RESOLVED_NOW','BLOCKING_UNRESOLVED','NO_LONGER_APPLIES'),approving='APPROVED_CARRY_FORWARD')
        pointer = _named_cell(h,r,'evidence pointer') or ''
        approval = _named_cell(h,r,'user approval for deferral') or ''
        valid = not error and token=='APPROVED_CARRY_FORWARD' and set(re.findall(_CF_ID,pointer))=={cfid} and _recorded_value(approval,negative=True) and approval.casefold() not in {'direct user response approving deferral','accepted partial-close decision','accepted baseline clause','approval / deferral source','explicit approval/deferral source'}
        approvals.append(approval if valid else None)
    if problems or len(approvals)!=1 or not approvals[0] or active and row['approval / deferral source']!=approvals[0]:
        return 'requires matching item-specific approved close triage and durable approval source'
    return None


def _delivery_close_problems(root, scope_path, plan_text):
    posture, problems = _delivery_close_posture(scope_path.read_text(encoding='utf-8'),plan_text,scope_path.parent.name)
    if posture not in ('full','partial','closed_partial'):
        return problems
    register = scope_path.with_name('unresolved-items.md')
    if not register.is_file() or register.resolve()!=register.absolute():
        return problems+['required delivery unresolved register missing at delivery close']
    text = register.read_text(encoding='utf-8')
    visible,dispositions,inheritance,defects = _delivery_unresolved_records(text)
    problems.extend(defects)
    if defects:
        return problems
    parent = '_hirmos/'+register.relative_to(root).as_posix()
    carry = root/'system/accepted-state/CARRY_FORWARD.md'
    carry_text = carry.read_text(encoding='utf-8') if carry.is_file() else ''
    used_targets = set()
    h,rows = _unresolved_owned_table(text,'Delivery Baseline Disposition',('item id','classification','decision / disposition','reflected in delivery authority?','evidence / pointer'),problems)
    for row in rows:
        iid = _named_cell(h,row,'item id') or ''
        if iid not in dispositions:
            continue
        classification,reflected = dispositions[iid]
        raw = _named_cell(h,row,'decision / disposition') or ''
        evidence = _named_cell(h,row,'evidence / pointer') or ''
        token,error = _leading_status(raw,_DELIVERY_CLOSE_TOKENS,approving=_leading_token(raw) if _leading_token(raw)!='BLOCKING' else None)
        _,live,feed_status = visible.get(iid,('',False,None))
        if error or not _recorded_value(evidence,negative=True) or evidence.casefold() in ('evidence / pointer','accepted phase/session work','source pointer'):
            problems.append(f'delivery item {iid}: lacks actual recorded close disposition and evidence (FACT: unresolved-items.md / Delivery Baseline Disposition / Decision / disposition and Evidence / pointer; actual disposition {token or "missing/unreadable"}; expected an applicable recorded outcome and actual supporting evidence)')
            continue
        if token=='BLOCKING':
            if posture!='partial' or not live:
                problems.append(f'delivery item {iid}: blocking obligation contradicts delivery close claim')
            continue
        if token=='CARRY_FORWARD':
            if reflected=='NO':
                problems.append(f'delivery item {iid}: carry-forward disposition is not reflected in delivery authority')
            ids=set(re.findall(_CF_ID,raw+' '+evidence))
            if len(ids)!=1 or ids & used_targets:
                problems.append(f'delivery item {iid}: requires one distinct global carry-forward target')
            else:
                cfid=next(iter(ids)); used_targets.add(cfid)
                problem=_delivery_close_cf_problem(root,parent,iid,cfid,carry_text,dispositions)
                if problem:problems.append(f'delivery item {iid}: {problem}')
            if feed_status not in (None,{'GATED':'DEFERRED','NON_GATING':'CARRIED','TECHNICAL_REVIEW':'REVIEWABLE'}[classification]):
                problems.append(f'delivery item {iid}: feed status contradicts carry-forward disposition')
            allowed_inheritance=('CARRY_FORWARD','DEFERRED','RECONCILED','RESOLVED','SUPERSEDED','NOT_APPLICABLE')
        else:
            category_status={'GATED':('ANSWERED',),'NON_GATING':('REVALIDATED',),'TECHNICAL_REVIEW':('ACCEPTED','CHANGED')}[classification]
            if live or feed_status=='DEFERRED' or reflected=='NO' or token not in ('RECONCILED','SUPERSEDED','NOT_APPLICABLE',*category_status):
                problems.append(f'delivery item {iid}: unreconciled current obligation contradicts delivery close claim')
            allowed_inheritance=('RECONCILED','RESOLVED','ACCEPTED','REVALIDATED','SUPERSEDED','NOT_APPLICABLE')
        for item,target,needed,status in inheritance:
            if item==iid and _leading_token(status) not in allowed_inheritance:
                problems.append(f'delivery item {iid}: unresolved inheritance for {target} contradicts close disposition')
    return list(dict.fromkeys(problems))

def _delivery_scope_candidates(state, adoption, baseline):
    """Current selected parent paths from machine state and adopted authority."""
    declared = [state.get('active_delivery_scope'), state.get('active_authority') if baseline else None]
    declared += [p for label in ('Delivery scope','Delivery scope path') for val in _md_fields(adoption,label) for p in re.findall(_DELIVERY_SCOPE_PATH.replace('(', '(?:', 1),val)]
    paths = {p for p in declared if isinstance(p,str) and p}
    identity = state.get('active_delivery_id')
    if isinstance(identity,str) and identity:
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*',identity) or identity in ('.','..'):
            return set(), 'invalid active delivery identity'
        paths.add(f'_hirmos/system/delivery/{identity}/DELIVERY_SCOPE.md')
    return paths, None


def _delivery_baseline_statuses(scope_text):
    direct = re.split(r'(?m)^## ', _md_content(scope_text), maxsplit=1)[0]
    return _md_fields(direct, 'Authority status') + _md_fields(direct, 'Status')


def _delivery_baseline_ready(state, ledger, scope_text=''):
    """Same applicable boundary for parent register and navigation checks."""
    if state.get('status') != 'active' or state.get('session_focus') != 'delivery_baseline':
        return False
    return (state.get('lifecycle_stage') == 'implementation_readiness'
            or bool(re.search(r'(?im)^Checkpoint:.*Delivery Baseline', _md_content(ledger)))
            or any(_leading_token(v) in ('READY_FOR_BASELINE_REVIEW','BASELINED','ACCEPTED')
                   for v in _delivery_baseline_statuses(scope_text)))


def _delivery_unresolved_problems(project, state, scope_text, ledger_text, register_text='', *, bound_inputs=None):
    """Applicable delivery readiness and parent/local inheritance concordance.

    project is the project root. Consult only the selected delivery; an isolated
    assignment must bind the exact parent bytes before this reader consults them.
    The ordinary validator separately owns delivery/phase routing and closure.
    """
    if state.get('status') != 'active':
        return []
    scope_text, ledger_text = _md_content(scope_text), _md_content(ledger_text)
    baseline = state.get('session_focus') == 'delivery_baseline'
    stage = state.get('lifecycle_stage')
    active_boundary = stage in ('implementation_readiness','implementation','implementation_complete','close_ready') or bound_inputs is not None
    adoption = '\n'.join(sec for title in ('Active Durable Phase Adoption','Delivery-Governed Adoption') for sec in _md_sections(scope_text, title))
    paths, path_problem = _delivery_scope_candidates(state, adoption, baseline)
    if path_problem:
        return [path_problem]
    # Explicit source references also require real parent authority. Only
    # consult owned source fields, never historical examples or arbitrary prose.
    inventory, details, latest, _, _, _ = _unresolved_records(register_text, active=True)
    references = {iid: ' '.join(_md_fields(detail['body'],'Source evidence') + _md_fields(detail['body'],'Description and source')) for iid,detail in details.items()}
    parent_paths = {p for value in references.values() for p in re.findall(_DELIVERY_REGISTER_PATH,value)}
    if not baseline and not active_boundary:
        return []
    checkpoint_ready = _delivery_baseline_ready(state, ledger_text)
    if not paths:
        return ['delivery unresolved register lacks actual active delivery authority'] if parent_paths or baseline and (stage == 'implementation_readiness' or checkpoint_ready) else []
    if len(paths) != 1 or not re.fullmatch(_DELIVERY_SCOPE_PATH, next(iter(paths))):
        return ['ambiguous or invalid active delivery identity for unresolved register']
    project = project.resolve()
    scope_path = next(iter(paths)); parent = scope_path.rsplit('/',1)[0] + '/unresolved-items.md'
    if baseline:
        # DRAFT/PROPOSED preparation is not a ready checkpoint. The actual
        # readiness authority or an explicit rendered checkpoint triggers it.
        f = project / scope_path
        if not f.is_file():
            return ['delivery baseline readiness lacks its delivery scope'] if checkpoint_ready or stage == 'implementation_readiness' else []
        scope_body = f.read_text(encoding='utf-8')
        statuses = _delivery_baseline_statuses(scope_body)
        if not _delivery_baseline_ready(state, ledger_text, scope_body):
            return []
    if parent_paths - {parent}:
        return ['local inherited item references a different delivery unresolved register']
    if bound_inputs is not None and parent not in bound_inputs:
        return ['missing bound parent delivery unresolved register']
    if not baseline and bound_inputs is not None:
        if scope_path not in bound_inputs:
            return ['missing bound parent delivery scope']
        if not (project / scope_path).is_file():
            return ['missing actual parent delivery scope']
    if not baseline and (project / scope_path).is_file():
        authority = _delivery_authority_values((project / scope_path).read_text(encoding='utf-8'))
        if any(_leading_token(v.upper()) in ('DRAFT','PROPOSED','READY_FOR_BASELINE_REVIEW','CANCELLED','SUPERSEDED') for v in authority):
            return ['parent delivery scope is preliminary or otherwise unaccepted; requires applicable accepted baseline before adoption']
    p = project / parent
    if not p.is_file() or p.resolve() != p.absolute():
        return ['required parent delivery unresolved register missing or invalid: ' + parent]
    visible, dispositions, inheritance, problems = _delivery_unresolved_records(p.read_text(encoding='utf-8'))
    if baseline:
        if any(_leading_token(v) in ('BASELINED','ACCEPTED') for v in statuses) and any(cl == 'GATED' and live for cl,live,_ in visible.values()):
            problems.append('accepted delivery baseline retains a pending gated decision')
        return problems
    # Resolve exact adopted phase identity, not merely a substring in prose.
    phase_paths = {v for label in ('Active phase','Active phase path') for val in _md_fields(adoption,label) for v in re.findall(r'_hirmos/system/delivery/[A-Za-z0-9._-]+/phases/PHASE-[A-Za-z0-9._-]+\.md',val) if not v.endswith('/PHASE-xx.md')}
    if state.get('active_phase'):
        phase_paths.add(state['active_phase'])
    if len(phase_paths)>1 or any(not isinstance(v,str) or not v.startswith(scope_path.rsplit('/',1)[0]+'/phases/') for v in phase_paths):
        problems.append('parent inheritance phase conflicts with active phase authority')
    phase = next(iter(phase_paths)).rsplit('/',1)[-1].removesuffix('.md') if len(phase_paths)==1 else None
    local_by_parent = {}
    for iid, source in references.items():
        if parent not in source:
            continue
        named = _unresolved_known_ids_in(source, dispositions)
        if len(named) != 1 or iid not in inventory:
            problems.append(f'local item {iid}: missing, unknown or ambiguous parent item identity')
            continue
        local_by_parent.setdefault(named[0],[]).append(iid)
    applicable_parents = set()
    for iid,target,needed,status in inheritance:
        # An explicitly named other phase/session is not an obligation of this
        # phase. The generic session target is applicable; delivery-close is not
        # automatically a session gate. Ambiguous target requires reconciliation.
        normalized = _md_plain(target)
        phases = set(re.findall(r'\bPHASE-[A-Za-z0-9_-]+\b', normalized))
        applicable = normalized.casefold() == 'session' or normalized == state.get('session_id') or phase in phases
        if not applicable and not phases and normalized.casefold() != 'delivery-close' and not re.fullmatch(r'\d{4}-\d{2}-\d{2}-[A-Za-z0-9_-]+',normalized):
            if needed == 'YES' and (visible.get(iid, ('', False, None))[1] or _leading_token(status) == 'PENDING'):
                problems.append(f'delivery item {iid}: ambiguous inheritance target {target}')
            continue
        if applicable:
            applicable_parents.add(iid)
        if applicable and needed == 'YES' and (visible.get(iid, ('', False, None))[1] or _leading_token(status) == 'PENDING'):
            ids = local_by_parent.get(iid,[])
            if len(ids) != 1:
                problems.append(f'delivery item {iid}: required inheritance lacks one local session item')
                continue
            local = inventory[ids[0]]
            cl = dispositions.get(iid, ('',None))[0]
            if local['status'] in _OPEN_ITEM_STATUSES:
                if local['classification'] != cl and local['classification'] != 'GATED':
                    problems.append(f'delivery item {iid}: inherited local classification weakens parent obligation')
            elif (not latest.get(ids[0]) or latest[ids[0]]['status'] != local['status'] or local['status'] != 'RESOLVED'
                  or _leading_token(status) not in ('RESOLVED','RECONCILED','ACCEPTED','SUPERSEDED','REVALIDATED')):
                problems.append(f'delivery item {iid}: inherited local obligation lacks explicit valid disposition')
    for iid, ids in local_by_parent.items():
        if len(ids)>1:
            problems.append(f'delivery item {iid}: duplicate local inherited obligations')
        if iid not in applicable_parents:
            problems.append(f'delivery item {iid}: local inheritance lacks applicable parent relationship')
    # The existing session validator/helper enforce actual local item coverage,
    # required disclosure fields, decisions and affected boundary authority.
    return list(dict.fromkeys(problems))


def _unresolved_transfer_problems(register_text, carry_text, session_id, *, ledger_text="", archived=False):
    """Check the *current* durable handoff of recorded approved local deferrals.

    Before archive/reset the target must be active. Later maintenance may move
    the same source identity into Resolved without mutating the source archive.
    The local register is the source, not an invented matching approval string.
    """
    inventory, _, latest, _, _, _ = _unresolved_records(register_text, active=True)
    approved = {i: d for i, d in latest.items() if d['token'] == 'APPROVED_CARRY_FORWARD'}
    # A new active target cannot be manufactured for a locally resolved item.
    related = any((_named_cell(h,row,'source session') or '') == session_id and (_named_cell(h,row,'source local id') or '') in inventory
                  for h, rows in _owner_tables(carry_text,'Active Carry-Forward Register') for row in rows)
    ledger_only = []
    for h,rows in _owner_tables(ledger_text,'Close-Time Carry-Forward Candidate Review'):
        for row in rows:
            candidate = _named_cell(h,row,'candidate') or ''
            if _leading_token(_named_cell(h,row,'disposition') or '') != 'APPROVED_CARRY_FORWARD' or _unresolved_known_ids_in(candidate, inventory):
                continue
            local = set(re.findall(r'(?<![A-Za-z0-9_-])CF-\d{2,3}(?![A-Za-z0-9_-])', candidate))
            pointer = _named_cell(h,row,'evidence pointer') or ''
            approval = next((_named_cell(h,row,c) or '' for c in h if c.startswith('user approval')), '')
            ledger_only.append((candidate, local, pointer, approval))
    if not approved and not related and not ledger_only:
        return []
    problems = []
    if not _recorded_value(session_id):
        return ['approved carry-forward lacks session identity']
    active_fields = ('cf id', 'type', 'owner', 'future-session instruction', 'evidence needed', 'source session', 'source local id', 'source ref', 'approval / deferral source', 'status')
    resolved_fields = ('cf id', 'source ref', 'resolution basis', 'evidence posture', 'resolved at', 'resolved by / authority', 'current-state update pointer')
    records = []
    for title, fields, active in (('Active Carry-Forward Register', active_fields, True), ('Resolved Carry-Forward Register', resolved_fields, False)):
        h, rows = _unresolved_owned_table(carry_text, title, fields, problems)
        for row in rows:
            cfid = _named_cell(h,row,'cf id') or ''
            if cfid.lower() == 'none' and all(_is_placeholder(v, or_negative=True) for v in row):
                continue
            records.append((active, {c: _named_cell(h,row,c) or '' for c in fields}))
    for item_id, disposition in approved.items():
        ref = f'{session_id}:{item_id}'
        matches = [(active,r) for active,r in records if r['source ref'] == ref]
        if len(matches) != 1:
            problems.append(f'item {item_id}: APPROVED_CARRY_FORWARD requires exactly one durable target with Source ref {ref} (found {len(matches)})')
            continue
        active, row = matches[0]
        cfid = row['cf id']
        refs = set()
        for h, rows in _owner_tables(register_text,'Disposition History'):
            for drow in rows:
                seq = (_named_cell(h,drow,'seq') or '').removeprefix('D-')
                if seq != str(disposition['seq']):
                    continue
                ids, _ = _unresolved_item_refs(_named_cell(h,drow,'item id') or '', inventory)
                if item_id in ids:
                    for col in ('evidence','what changed'):
                        refs.update(re.findall(r'(?<![A-Za-z0-9_-])CF-\d{8}-\d{3}(?![A-Za-z0-9_-])', _named_cell(h,drow,col) or ''))
        if (refs or not archived) and refs != {cfid}:
            problems.append(f'item {item_id}: approved disposition must identify the same unique global CF ID as durable target')
        if not re.fullmatch(r'CF-\d{8}-\d{3}', cfid) or sum(r['cf id'] == cfid for _,r in records) != 1:
            problems.append(f'item {item_id}: carry-forward target requires one unique global CF ID')
        if not active and not archived:
            problems.append(f'item {item_id}: newly approved deferral requires an active durable target before archive')
        if active and (row['source session'] != session_id or row['source local id'] != item_id):
            problems.append(f'item {item_id}: durable source session/local ID contradicts Source ref')
        for field, value in row.items():
            if not _recorded_value(value, negative=field in ('approval / deferral source','resolved by / authority')):
                problems.append(f'item {item_id}: durable target {cfid} lacks recorded {field}')
        if active and row['status'] != 'ACTIVE':
            problems.append(f'item {item_id}: durable target {cfid} must have actual ACTIVE status')
        # The active source must identify the same recorded approval or cite
        # the exact owning disposition. A category of acceptable authority is
        # not itself approval. Later resolved rows retain the exact source ref.
        if active:
            source = row['approval / deferral source']
            if (_md_plain(source) != disposition['source'] and not re.fullmatch(r'(?i)(?:disposition(?: history)?|register)\s+Seq\s+(?:D-)?' + str(disposition['seq']), _md_plain(source))):
                problems.append(f'item {item_id}: durable target {cfid} approval source does not identify its recorded disposition')
    for candidate, local, pointer, approval in ledger_only:
        ref = f'{session_id}:{next(iter(local))}' if len(local)==1 else f'_hirmos/system/history/sessions/{session_id}'
        ids = set(re.findall(r'(?<![A-Za-z0-9_-])CF-\d{8}-\d{3}(?![A-Za-z0-9_-])', pointer))
        matches = [(a,r) for a,r in records if r['source ref'] == ref and (not ids or r['cf id'] in ids)]
        if len(local)>1 or len(matches)!=1 or not archived and len(ids)!=1:
            problems.append(f'ledger-only candidate {candidate!r}: approved deferral lacks one exact durable source/global CF identity')
            continue
        active,row = matches[0]
        if (not archived and not active or not re.fullmatch(r'CF-\d{8}-\d{3}',row['cf id']) or sum(r['cf id']==row['cf id'] for _,r in records)!=1
                or active and (row['source session'] != session_id or len(local)==1 and row['source local id'] != next(iter(local)) or row['status']!='ACTIVE' or _md_plain(row['approval / deferral source'])!=_md_plain(approval))
                or not all(_recorded_value(v,negative=k in ('approval / deferral source','resolved by / authority')) or k=='source local id' and not local and _is_placeholder(v,or_negative=True) for k,v in row.items())):
            problems.append(f'ledger-only candidate {candidate!r}: invalid durable target {row["cf id"]}')
    # Prevent a second or invented active transfer from this session from
    # outliving an item that is not approved (including a locally resolved one).
    for active, row in records:
        if active and row['source session'] == session_id and row['source local id'] in inventory and row['source local id'] not in approved:
            problems.append(f'item {row["source local id"]}: durable target {row["cf id"]} has no approved local deferral')
    return problems

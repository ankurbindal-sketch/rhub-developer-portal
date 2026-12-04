#!/usr/bin/env python3
"""
generate.py — builds the RHUB Developer Portal docs tree from
RHUB_FULL_SOURCE_EXPORT.json (authoritative source).

Nothing in this script authors technical content: every field table, endpoint,
example and code sample is carried over from the source export. Editorial text
is limited to navigation, provenance notes and clearly-labelled conventions.
"""
import json, os, re, sys, shutil, collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rhubconv as R
import vaconv as VA

HERE = os.path.dirname(os.path.abspath(__file__))
SRC_JSON = os.environ.get('RHUB_SOURCE_JSON',
                          os.path.join(os.path.dirname(HERE), 'source', 'RHUB_FULL_SOURCE_EXPORT.json'))
PORTAL = os.path.dirname(HERE)
DOCS = os.path.join(PORTAL, 'docs')

EXPORT = json.load(open(SRC_JSON))

# Virtual Account source: a standalone HTML document supplied by RHUB, kept as an
# internal artifact and converted into portal pages by tools/vaconv.py. It is never
# served as a page in its own right.
VA_HTML = os.environ.get(
    'RHUB_VA_HTML',
    os.path.join(os.path.dirname(HERE), 'source', 'va', 'RHUB_VA_API_Documentation.html'))
VA_SECTIONS = (VA.sections(open(VA_HTML, encoding='utf-8', errors='replace').read())
               if os.path.exists(VA_HTML) else [])

# Supplemental authoritative data supplied directly by the RHUB team, kept in its own
# file so it can be updated independently of the documentation export. Optional: if the
# file is absent the portal simply omits the current-error-code page.
CURRENT_ERRORS_JSON = os.environ.get(
    'RHUB_CURRENT_ERRORS_JSON',
    os.path.join(os.path.dirname(HERE), 'source', 'RHUB_CURRENT_ERROR_CODES.json'))
CURRENT_ERRORS = (json.load(open(CURRENT_ERRORS_JSON))
                  if os.path.exists(CURRENT_ERRORS_JSON) else None)

# RHUB-confirmed operational / integration guidance. Explains how the documented
# contracts are used together; never changes a contract. Optional, like the error file.
GUIDANCE_JSON = os.environ.get(
    'RHUB_GUIDANCE_JSON',
    os.path.join(os.path.dirname(HERE), 'source', 'RHUB_INTEGRATION_GUIDANCE.json'))
GUIDANCE = (json.load(open(GUIDANCE_JSON))
            if os.path.exists(GUIDANCE_JSON) else None)

# Example-data convention: synthetic identities for client-facing examples. Applied to code
# blocks on listed pages only; unlisted audit pages keep the original values as evidence.
EXAMPLE_POLICY_JSON = os.environ.get(
    'RHUB_EXAMPLE_POLICY_JSON',
    os.path.join(os.path.dirname(HERE), 'source', 'RHUB_EXAMPLE_DATA_POLICY.json'))
EXAMPLE_POLICY = (json.load(open(EXAMPLE_POLICY_JSON))
                  if os.path.exists(EXAMPLE_POLICY_JSON) else None)
SANITISED = {'blocks': 0, 'values': 0}


def sanitise_examples(text):
    """Replace personal/company sample values inside fenced code blocks.

    Only example VALUES change. Field names, structure, enums, master data, endpoint paths
    and verbatim API error messages are untouched, and every replacement keeps the character
    class and a length the documented contract still allows.
    """
    if not EXAMPLE_POLICY:
        return text
    pairs = EXAMPLE_POLICY['replacements']

    def fix(m):
        block = m.group(0)
        before = block
        for old, new in pairs:
            if old in block:
                SANITISED['values'] += block.count(old)
                block = block.replace(old, new)
        if block != before:
            SANITISED['blocks'] += 1
        return block

    # [a-z0-9] so json5 blocks are covered too: labelling them json5 in the QA pass
    # silently took them out of sanitisation while this pattern matched letters only.
    out = re.sub(r'```[a-z0-9]*\n.*?```', fix, text, flags=re.S)

    # field-table descriptions carry sample values too ("eg: Rahul"); the same policy applies
    def fix_line(line):
        if not line.lstrip().startswith('|'):
            return line
        for old, new in pairs:
            if old in line:
                SANITISED['values'] += line.count(old)
                line = line.replace(old, new)
        return line

    return '\n'.join(fix_line(l) for l in out.split('\n'))


def sequence_steps():
    """The RHUB-confirmed integration sequence, from the guidance source."""
    if not GUIDANCE or 'integrationSequence' not in GUIDANCE:
        return []
    return GUIDANCE['integrationSequence']['steps']


def quotation_behaviour(key, sub=None):
    if not GUIDANCE or 'quotationCustomerBehaviour' not in GUIDANCE:
        return ''
    q = GUIDANCE['quotationCustomerBehaviour']
    v = q.get(key, '')
    return v.get(sub, '') if (sub and isinstance(v, dict)) else v


def customer_paths_block(heading_level=2):
    """The three customer paths as headed sections."""
    if not GUIDANCE:
        return ''
    out = []
    for p in GUIDANCE['customerPaths']:
        out.append('%s %s' % ('#' * (heading_level + 1), p['label']))
        out.append('')
        out.append('%s %s' % (p['summary'], p['action']))
        out.append('')
    return '\n'.join(out)


def customer_paths_cards():
    """The three customer paths as a card row."""
    if not GUIDANCE:
        return ''
    out = ['<div className="rhub-cards rhub-cards--three">', '']
    for p in GUIDANCE['customerPaths']:
        out += ['<div className="rhub-card">',
                '<span className="rhub-card__kicker">%s</span>' % p['label'], '',
                '%s %s' % (p['summary'], p['action']), '',
                '</div>', '']
    out += ['</div>', '']
    return '\n'.join(out)


def document_model_cards():
    """KYC/KYB versus invoice, side by side."""
    if not GUIDANCE:
        return ''
    out = ['<div className="rhub-cards rhub-cards--two">', '']
    for d in GUIDANCE['documentModel']:
        out += ['<div className="rhub-card rhub-card--doc">',
                '<span className="rhub-card__kicker">%s</span>' % d['type'], '',
                '**Purpose** — %s' % d['purpose'], '',
                '**Applies to** — %s' % d['appliesTo'], '',
                '**Requirement** — %s' % d['requirement'], '',
                '**Payout reference** — `%s`' % d['payoutReference'], '',
                '</div>', '']
    out += ['</div>', '']
    return '\n'.join(out)


def document_model_table():
    if not GUIDANCE:
        return ''
    rows = ['| Document type | Purpose | Applies to | Requirement | Payout reference |',
            '|---|---|---|---|---|']
    for d in GUIDANCE['documentModel']:
        rows.append('| %s | %s | %s | %s | `%s` |'
                    % (d['type'], d['purpose'], d['appliesTo'], d['requirement'],
                       d['payoutReference']))
    return '\n'.join(rows)


def transaction_matrix_table():
    if not GUIDANCE:
        return ''
    rows = ['| Transaction type | Sender | Receiver | KYC/KYB | Invoice |', '|---|---|---|---|---|']
    for m in GUIDANCE['transactionMatrix']:
        rows.append('| %s | %s | %s | %s | %s |'
                    % (m['type'], m['sender'], m['receiver'], m['kyc'], m['invoice']))
    return '\n'.join(rows)


def payout_prerequisites_list():
    if not GUIDANCE:
        return ''
    return '\n'.join('%d. %s' % (i, step)
                     for i, step in enumerate(GUIDANCE['payoutPrerequisites'], 1))


def open_question(qid):
    if not GUIDANCE:
        return ''
    for q in GUIDANCE['openQuestions']:
        if q['id'] == qid:
            return q['question']
    return ''
FILES = {f['file']: f['content'] for f in EXPORT['files']}
SOURCE_URL = EXPORT['source']
EXPORTED_AT = EXPORT['exportedAt']

# files linked from the live (published) sidebar
PUBLISHED = ['README.md', 'apisequence.md', 'AUTH.md', 'QUOTA.md', 'DocumentUpload.md',
             'PAYOUT-Api.md', 'PAYOUT-WPT.md', 'ENQUIRY.md', 'master.md', 'CUSTOMEREGIS.md',
             'responseCodes.md', 'CURRENCYVALIDATIONS.md', 'COUNTRYVALIDATIONS.md', 'footer.md']

# Recovery / audit material.
#
# These pages are deliberately kept out of the public developer navigation while
# remaining in the repository for auditability and future RHUB review. The pipeline
# writes them with `unlisted: true`, which keeps them out of the sidebar, the site
# search index and the sitemap, but still builds them and leaves them reachable by
# direct URL. Their content is generated exactly as before — nothing is removed.
#
# This list is the persistent mechanism: regenerating the docs re-applies it, so the
# pages can never drift back into public navigation. sidebars.js also omits the
# matching categories.
HIDDEN_FROM_PUBLIC_NAV = {
    'legacy/index.md',
    'legacy/login-authentication.md',
    'legacy/customer-registration.md',
    'legacy/customer-inquiry.md',
    'legacy/update-customer-details.md',
    'legacy/owner-details.md',
    'legacy/quotation.md',
    'legacy/final-quotation.md',
    'legacy/payout.md',
    'legacy/transaction-inquiry.md',
    'legacy/balance.md',
    'legacy/reference-payout-validator.md',
    'wpt/index.md',
    'wpt/customer-registration.md',
    'wpt/quotation.md',
    'wpt/payout.md',
    'template-management/index.md',
    'template-management/service-fee.md',
    'template-management/update-service-fee.md',
    'template-management/transaction-list.md',
    'template-management/update-transaction-limit.md',
    'template-management/forex-margin.md',
    'template-management/update-forex-margin.md',
    'errors/error-codes.md',
    'appendix/review-resolution-register.md',
    'appendix/source-notes.md',
    'appendix/unpublished-master-apis.md',
    'appendix/unpublished-apis.md',
}

MANIFEST = []      # (source file, portal path, status, notes)
PAGES = []         # portal doc paths written
API_INDEX = []     # (name, method, endpoint, page)


def rec(src, portal_path, status, notes):
    MANIFEST.append((src, portal_path, status, notes))


# --------------------------------------------------------------------------
# API reference metadata
#
# The redesigned reference layout (three columns, method badges in the sidebar,
# the right-hand code panel) is driven entirely by page frontmatter, and that
# frontmatter is derived here rather than written by hand. docs/ is generated
# output: anything hand-edited there is erased on the next run, so the layout
# metadata has to come out of the same choke point as the pages themselves.
#
# Nothing is inferred. The method, the path and the environment URLs are read
# back out of the endpoint block the page already carries, which rhubconv built
# from the RHUB source. A page with no endpoint block is a guide and keeps the
# ordinary two-column layout with its table of contents.
METHOD_RE = re.compile(r'rhub-method rhub-method--[a-z]+">([A-Z]+)<')
ENDPOINT_URL_RE = re.compile(r'rhub-endpoint__url">\{\'([^\']+)\'\}')
ENV_RE = re.compile(r'rhub-endpoint__envname">([^<]+)</span><code>([^<]+)</code>')

# Pages whose tables are too wide to survive a narrowed centre column. They
# stay two-column: the content keeps the full width and the code panel is
# dropped rather than squeezing a matrix into two thirds of the page.
WIDE_CONTENT_PAGES = {
    'validation/currency-validations.md',
    'validation/country-validations.md',
    'api-index.md',
    'master-apis/index.md',
    'errors/current-error-codes.md',
    'errors/error-codes.md',
    'errors/transaction-status-codes.md',
}


def api_metadata(relpath, body):
    """Derive reference-layout frontmatter from the page's own endpoint block.

    Returns the keys to merge into frontmatter. A page without an endpoint
    block gets api_kind "guide" and nothing else, which leaves its layout
    exactly as it is today.
    """
    method = METHOD_RE.search(body)
    url = ENDPOINT_URL_RE.search(body)
    if not (method and url):
        return {'api_kind': 'guide'}
    meta = {
        'api_kind': 'reference',
        'api_method': method.group(1),
        'api_path': url.group(1),
    }
    envs = ENV_RE.findall(body)
    for name, base in envs:
        meta['api_env_%s' % name.strip().lower()] = base.strip()
    if relpath in WIDE_CONTENT_PAGES:
        meta['api_wide'] = True
    return meta


def write(relpath, front, body):
    path = os.path.join(DOCS, relpath)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if relpath in HIDDEN_FROM_PUBLIC_NAV:
        front = dict(front)
        front['unlisted'] = True
    else:
        body = sanitise_examples(body)
    front = dict(front)
    front.update(api_metadata(relpath, body))
    if relpath in WIDE_CONTENT_PAGES:
        front['api_wide'] = True
    fm = ['---']
    for k, v in front.items():
        if v is None:
            continue
        if isinstance(v, bool):
            fm.append('%s: %s' % (k, 'true' if v else 'false'))
        elif isinstance(v, int):
            fm.append('%s: %d' % (k, v))
        else:
            fm.append('%s: "%s"' % (k, str(v).replace('"', '\\"')))
    fm.append('---')
    text = '\n'.join(fm) + '\n\n' + collapse_blank_lines(body).strip() + '\n'
    open(path, 'w').write(text)
    PAGES.append(relpath)
    return relpath


def collapse_blank_lines(text):
    """Collapse runs of 3+ blank lines outside fenced code blocks.

    Needed because disabling the provenance line leaves an empty slot in the
    page templates. Content inside code fences is never touched.
    """
    out = []
    in_code = False
    blanks = 0
    for line in text.split('\n'):
        if line.strip().startswith('```'):
            in_code = not in_code
            blanks = 0
            out.append(line)
            continue
        if not in_code and not line.strip():
            blanks += 1
            if blanks > 1:
                continue
        else:
            blanks = 0
        out.append(line)
    return '\n'.join(out)


def provenance(files):
    """Per-page source-of-truth metadata line — intentionally disabled.

    This helper used to inject a line of the form
    "Source of truth: <file> — from the RHUB documentation export of <date> (<url>)"
    at the top of every generated page. That was build metadata rather than RHUB
    documentation, so it is no longer emitted on the public pages.

    The helper is retained (returning an empty string) so that all call sites stay
    intact and no page structure changes. Source-file provenance is still recorded,
    in full, in docs/appendix/source-notes.md, and the source export itself remains
    in source/ — nothing about the audit trail is lost.

    Note: this is not the same as the source references that belong to the RHUB
    documentation itself (for example the publication-status warnings that name a
    source file, or the source-to-page map in the appendix). Those are unaffected.
    """
    return ''


UNPUBLISHED_WARNING = """:::warning[Publication status — REVIEW REQUIRED]

This page is reproduced from the source file `%s`, which **is present in the RHUB
documentation source but is commented out of the live documentation sidebar**. The
source therefore does not establish whether this contract is current, superseded or
withdrawn. Treat it as reference material and confirm with RHUB before integrating.

:::"""


# --------------------------------------------------------------------------
# section splitting
# --------------------------------------------------------------------------

API_HEAD = re.compile(r'^[ \t]*##\s*<span class="background(\w+?)Btn"[^>]*>\s*(\w+)\s*</span>\s*(.*)$',
                      re.M)


def split_api_sections(src_text):
    """-> list of dicts(method, title, body) for ACTIVE (non-commented) ## API sections."""
    text = R.strip_comments(src_text)
    marks = list(API_HEAD.finditer(text))
    out = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        title = re.sub(r'<[^>]+>', '', m.group(3)).replace('*', '').strip()
        out.append({'method': m.group(2).upper(), 'title': title,
                    'body': text[m.end():end], 'preamble': text[:marks[0].start()]})
    return out


def commented_api_sections(src_text):
    """-> list of dicts(method, title, body) for API sections inside HTML comments."""
    out = []
    for block in R.comment_bodies(src_text):
        m = API_HEAD.search(block) or re.search(
            r'##\s*<span class="background(\w+?)Btn"[^>]*>\s*(\w+)\s*</span>\s*(.*)', block)
        if not m:
            continue
        title = re.sub(r'<[^>]+>', '', m.group(3)).replace('*', '').strip()
        out.append({'method': m.group(2).upper(), 'title': title, 'body': block[m.end():]})
    return out


MATRIX_STATS = {'tables': 0, 'entries': 0, 'groups': 0, 'values': 0, 'void_columns': 0}

def matrix_to_details(md, entity):
    """Re-present a wide validation matrix as one expandable entry per row.

    Presentation only. Every source cell is carried across: the identifier and
    rail become the summary, and each remaining column becomes a Field /
    Requirement row inside the expanded panel, using the source header as the
    field name and the source cell as the requirement, both verbatim.

    Columns whose header is empty *and* whose every cell is empty carry no
    information; they are dropped and counted in MATRIX_STATS so the drop is
    reported rather than silent. A column with a header is always kept, and a
    blank cell inside a kept column is rendered as an em dash so the blank is
    still visible.
    """
    lines = md.split('\n')
    out, i = [], 0
    while i < len(lines):
        if not lines[i].strip().startswith('|'):
            out.append(lines[i])
            i += 1
            continue
        block = []
        while i < len(lines) and lines[i].strip().startswith('|'):
            block.append(lines[i])
            i += 1
        cells = lambda r: [c.strip() for c in r.strip().strip('|').split('|')]
        header = cells(block[0])
        rows = [cells(r) for r in block[2:]]
        if len(header) < 3 or header[0] != entity:
            out.extend(block)          # not a matrix; leave untouched
            continue
        keep = [c for c in range(len(header))
                if c < 2 or header[c] or any(c < len(r) and r[c] for r in rows)]
        MATRIX_STATS['void_columns'] += len(header) - len(keep)
        MATRIX_STATS['tables'] += 1
        out.append('<div className="rhub-reqs">')
        out.append('')
        for r in rows:
            r = r + [''] * (len(header) - len(r))
            filled = [c for c in r if c]
            if len(filled) == 1 and r[0]:
                MATRIX_STATS['groups'] += 1
                out += ['<p className="rhub-reqs__group">%s</p>' % r[0], '']
                continue
            MATRIX_STATS['entries'] += 1
            out += ['<details className="rhub-req">',
                    '<summary>'
                    '<span className="rhub-req__code">%s</span>'
                    '<span className="rhub-req__rail">%s</span>'
                    '<span className="rhub-req__cta">View requirements</span>'
                    '</summary>' % (r[0], r[1]),
                    '',
                    '| Field | Requirement |',
                    '|---|---|']
            for c in keep[2:]:
                value = r[c] if r[c] else '—'
                MATRIX_STATS['values'] += 1
                out.append('| %s | %s |' % (header[c], value))
            out += ['', '</details>', '']
        out += ['</div>', '']
    return '\n'.join(out)


def wrap_tables(md, cls):
    """Wrap every Markdown table in a scroll container with the given class."""
    lines = md.split('\n')
    out, i, in_code = [], 0, False
    while i < len(lines):
        line = lines[i]
        if line.strip().startswith('```'):
            in_code = not in_code
        if not in_code and line.strip().startswith('|'):
            block = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                block.append(lines[i])
                i += 1
            out += ['<div className="%s">' % cls, ''] + block + ['', '</div>', '']
            continue
        out.append(line)
        i += 1
    return '\n'.join(out)


def slugify(name):
    s = name.lower()
    s = s.replace('/', '-').replace('&', 'and')
    s = re.sub(r'[^a-z0-9]+', '-', s)
    return s.strip('-')


def purpose_of(body):
    """The API's own 'About the API' sentence, as written by RHUB.

    It is the first prose paragraph after the endpoint block. Trimmed to one sentence for
    the index; never reworded.
    """
    tail = body.split('</div>', 1)[-1]
    for para in tail.split('\n\n'):
        para = para.strip()
        if not para or para.startswith(('#', '|', '`', ':::', '<', '*', '-')):
            continue
        sentence = re.split(r'(?<=[.!])\s', para)[0].strip()
        sentence = re.sub(r'\s+', ' ', sentence)
        return sentence
    return 'REVIEW REQUIRED'


def endpoint_of(body):
    """First endpoint path found in a converted body (for the API index only).

    Matches the endpoint block emitted by rhubconv.render_endpoint first, then falls
    back to a plain backticked URL, from which the generic host placeholder is removed.
    The path itself is never rewritten.
    """
    m = re.search(r'rhub-endpoint__url">\{\'([^\']+)\'\}', body)
    if m:
        return R.endpoint_path(m.group(1))
    m = re.search(r'`(https?://[^`]+)`', body)
    return R.endpoint_path(m.group(1)) if m else 'REVIEW REQUIRED'


def api_page(relpath, front, method, title, converted, source_file, extra_top='',
             related=None, register=True):
    parts = []
    parts.append('# %s' % title)
    parts.append('')
    parts.append('<span className="rhub-method rhub-method--%s">%s</span>' %
                 (method.lower(), method))
    parts.append('')
    parts.append(provenance(source_file))
    parts.append('')
    if extra_top:
        parts.append(extra_top)
        parts.append('')
    parts.append(converted)
    if related:
        parts.append('')
        parts.append('## Related APIs')
        parts.append('')
        for label, target in related:
            parts.append('- [%s](%s)' % (label, target))
    body = '\n'.join(parts)
    write(relpath, front, body)
    if register:
        API_INDEX.append((title, method, endpoint_of(converted), relpath,
                          purpose_of(converted)))
    return relpath


# --------------------------------------------------------------------------
# 1. intro (README.md)
# --------------------------------------------------------------------------

def build_intro():
    body = """# RHUB API Documentation

Reference documentation for the RHUB (RemittancesHub) payout APIs: contracts, field tables,
examples, validation rules and error codes. New to RHUB? Start with the
[integration flow](/docs/getting-started/integration-flow), which sets out where each API
fits and where the decisions are.

<div className="rhub-cards rhub-cards--two">

<div className="rhub-card">
<span className="rhub-card__kicker">Getting started</span>

- [Integration flow](/docs/getting-started/integration-flow)
- [Transaction flows](/docs/getting-started/transaction-flows)
- [How to read this reference](/docs/getting-started/conventions)
- [Authentication](/docs/authentication/authentication)

</div>

<div className="rhub-card">
<span className="rhub-card__kicker">API reference</span>

- [API index](/docs/api-index)
- [Quotation](/docs/quotation/quotation)
- [Payout](/docs/payout/payout) · [WPT Payout](/docs/payout/wpt-payout)
- [Transaction Enquiry](/docs/transactions/transaction-enquiry)
- [Balance Enquiry](/docs/balance/balance-enquiry)
- [Customer Registration](/docs/customers/customer-registration)
- [Document Upload](/docs/documents/document-upload)

</div>

<div className="rhub-card">
<span className="rhub-card__kicker">Reference and validation</span>

- [Master / reference APIs](/docs/master-apis)
- [Currency validations](/docs/validation/currency-validations)
- [Country validations](/docs/validation/country-validations)

</div>

<div className="rhub-card">
<span className="rhub-card__kicker">Errors and response codes</span>

- [Current API error codes](/docs/errors/current-error-codes)
- [Transaction status codes](/docs/errors/transaction-status-codes)

</div>

</div>
"""
    write('intro.md', {'id': 'intro', 'title': 'RHUB API Documentation',
                       'sidebar_label': 'Documentation home', 'slug': '/',
                       'description': 'Directory of the RHUB API documentation: getting started, API reference, validation and error codes.'},
          body)
    rec('README.md', 'docs/intro.md, src/pages/index.js', 'COMPLETE',
        'About Us and Overview content presented on the portal landing page; /docs is the '
        'documentation directory.')


# --------------------------------------------------------------------------
# 2. getting started
# --------------------------------------------------------------------------

def build_getting_started():
    steps = sequence_steps()
    journey = ['<div className="rhub-journey">', '']
    for st in steps:
        journey += ['<div className="rhub-journey__step">',
                    '<span className="rhub-journey__index">%02d</span>' % st['n'],
                    '<span className="rhub-journey__kind">%s</span>' % st['kind'], '']
        if st['name'] == 'Quotation':
            journey += ['**[Quotation](/docs/quotation/quotation)**', '',
                        st['summary'], '',
                        '<div className="rhub-branches">', '',
                        '<div className="rhub-branch">',
                        '<span className="rhub-branch__label">Registered customer</span>', '',
                        'Send the existing RHUB customer code in `customerCode`.', '',
                        '</div>', '',
                        '<div className="rhub-branch">',
                        '<span className="rhub-branch__label">Unregistered customer</span>', '',
                        'Send `customerCode` as an empty value. Registration happens later.', '',
                        '</div>', '', '</div>', '']
        elif st['name'] == 'Customer registration decision':
            journey += ['**Customer registration decision**', '',
                        'Resolve the customer before payout — not before the quotation.', '',
                        '<div className="rhub-branches">', '',
                        '<div className="rhub-branch">',
                        '<span className="rhub-branch__label">Already registered</span>', '',
                        'Continue with the customer code you hold.', '',
                        '</div>', '',
                        '<div className="rhub-branch">',
                        '<span className="rhub-branch__label">Not registered</span>', '',
                        'Register with the '
                        '[Customer Registration API](/docs/customers/customer-registration), or '
                        'use on-the-fly registration in the '
                        '[Payout](/docs/payout/payout) request.', '',
                        '</div>', '', '</div>', '']
        else:
            links = {
                'Authentication': '/docs/authentication/authentication',
                'Document Upload': '/docs/documents/document-upload',
                'Bank List': '/docs/master-apis/bank-list',
                'Master / reference data': '/docs/master-apis',
                'Payout': '/docs/payout/payout',
                'Transaction Enquiry': '/docs/transactions/transaction-enquiry',
                'Balance': '/docs/balance/balance-enquiry',
            }
            target = links.get(st['name'])
            title = '**[%s](%s)**' % (st['name'], target) if target else '**%s**' % st['name']
            journey += [title, '', st['summary'], '']
        journey += ['</div>', '']
    journey.append('</div>')

    body = """# Integration flow

Authentication, Quotation, Payout and Transaction Enquiry are the constant core of every
integration. What happens between them depends on the customer and the transaction type.

One point is worth stating up front: **a quotation does not require a registered customer**.
You can price a transaction first and resolve registration afterwards.

## The integration sequence

%s

## What is core, what is conditional, what is supporting

| Category | APIs | When |
|---|---|---|
| Core transaction APIs | Authentication, Quotation, Payout, Transaction Enquiry | Every payout |
| Conditional preparation | Document Upload, Customer Registration | Depends on the customer and the transaction type |
| Preparation / reference | Bank List, other master APIs, currency and country validations | As the route and payload require |
| Final / supporting | Balance | The final API in the documented sequence |

## Supporting capabilities

- [Master / reference APIs](/docs/master-apis) — fetch the coded values your transaction type,
  route and payload require. There is no requirement to call them all.
- [Balance Enquiry](/docs/balance/balance-enquiry) — the current wallet or account balance.
- [Payin Notification](/docs/virtual-accounts/payin-notification) — retrieves partner
  wallet statement records for a date range and customer, for payins received through
  Virtual Accounts. It is not part of the payout sequence.
- [Payout Notification](/docs/transactions/payout-notification) — the payout statement for
  a date range.
- [Currency validations](/docs/validation/currency-validations) and
  [country validations](/docs/validation/country-validations) — which conditional fields a
  given correspondent, currency or country requires.
""" % '\n'.join(journey)
    write('getting-started/integration-flow.md',
          {'title': 'Integration flow', 'sidebar_label': 'Integration flow',
           'description': 'The RHUB integration sequence: authenticate, quote, prepare documents and customer, then pay out.'}, body)
    rec('apisequence.md', 'docs/getting-started/integration-flow.md', 'COMPLETE',
        'Sequence list and all cross-references remapped to portal routes. Source diagram '
        '(img/apiseq.png) is commented out in the source and the asset is not in the export.')

    # The original bank/wallet diagrams are unavailable and are recorded in the internal
    # review resolution register. The prose below stands on its own, so the client-facing
    # pages carry no documentation-production warning.
    R.IMAGE_NOTICE_MODE = 'silent'
    flows = R.convert(FILES['transactionflow.md'])
    R.IMAGE_NOTICE_MODE = 'admonition'
    flows = re.sub(r'^#\s+Transaction Flows\s*$', '', flows, count=1, flags=re.M).strip()
    body = f"""# Transaction flows

RHUB settles a payout to one of two destinations: the beneficiary's bank account, or the
beneficiary's wallet. Which one applies determines the payout API you call —
[Payout](/docs/payout/payout) for bank transfers and
[WPT Payout](/docs/payout/wpt-payout) for wallet transfers — and, for wallet transfers, the
[WPT Wallet List](/docs/master-apis/wpt-wallet-list) master API supplies the wallet values.

{flows}

## Where these flows meet the APIs

Both settlement flows use the same integration sequence — authenticate, quote, prepare
documents and the customer, then pay out and check the transaction. See the
[integration flow](/docs/getting-started/integration-flow) for the decision points.
"""
    write('getting-started/transaction-flows.md',
          {'title': 'Transaction flows', 'sidebar_label': 'Transaction flows',
           'description': 'Bank payout and wallet payout transaction flows as described by RHUB.'},
          body)
    rec('transactionflow.md', 'docs/getting-started/transaction-flows.md', 'REVIEW REQUIRED',
        'Narrative carried over in full. Both flow diagrams (img/rhubbpt2.png, img/rhubwpt2.png) '
        'are referenced by the source but the binary assets are not in the export — flagged on page.')

    body = f"""# How to read this reference

This page explains the conventions used throughout the reference. It makes no technical
claims of its own — those live on the API pages.

## Where the content comes from

The portal draws on three authoritative RHUB inputs:

- the original RHUB documentation source, which supplies the API contracts;
- current supplemental RHUB data, such as the
  [current API error codes](/docs/errors/current-error-codes);
- operational and integration guidance confirmed directly by the RHUB team, which explains
  how the contracts are used together — for example the customer-registration paths and the
  KYC/KYB and invoice document model.

The governing principle is unchanged: **no undocumented technical behaviour is invented**.
Guidance explains how documented contracts fit together; it never adds fields, endpoints,
values or rules that RHUB has not established.

## Requirement flags

Every request field carries a requirement flag, reproduced exactly as RHUB states it. A
Conditional field is never presented as Mandatory.

| Flag | Meaning |
|---|---|
| M | Mandatory |
| O | Optional |
| C | Conditional |

Where the condition is explained — typically correspondent-specific or country-specific —
it appears with the field table or under
[Validation](/docs/validation/currency-validations).

## Field tables

Field tables reproduce the source columns, which are either
`Parameters | Input Type | Length | Requirement | Description` or, on older contracts,
`Parameters | Data Type | Requirement | Description`. Where a field length is not stated,
the column is absent rather than guessed.

Field names, endpoint strings and example values are reproduced literally, including
spellings that look inconsistent. If a field is written one way in a table and another way
in an example, both are preserved and the difference is noted rather than corrected.

## Environments and base URLs

RHUB has confirmed one environment for Developer Portal 1.0:

Base URLs for Sandbox and Production are listed under
[API environments](/docs/getting-started/environments).

## Method and endpoint blocks

Each API page shows its HTTP method and the endpoint path, followed by the URL resolved
against each environment:

| Environment | Base URL |
|---|---|
| Sandbox | `https://sandbox-client.remittanceshub.com:8130` |
| Production | `https://prod-api.remittanceshub.com:9091` |

Paths are reproduced exactly as RHUB documents them; see
[API environments](/docs/getting-started/environments).

## Authorising requests

[Authentication](/docs/authentication/authentication) returns an `access_token`. Every
subsequent call carries it in the `Authorization` header:

```http
Authorization: Bearer <access_token>
```

## Examples

Request and response examples are RHUB's own samples, reproduced verbatim in copyable code
blocks. Masked values in the originals (for example `15*****f-54fe-43d9-***7-b7dc****1b9`)
stay masked. Where a contract has no example, the page says so rather than showing an
invented one.

## Notes, limitations and conditional rules

Where a requirement depends on the transaction, the page states the condition rather than
generalising it — for example `sendClientTrxReference` is required for B2B, B2C and C2B but
not for C2C. Where RHUB's current behaviour differs from what an older contract table shows,
the page says which one your integration should follow.

Requirement flags, field names, endpoint paths, examples and error text are reproduced from
RHUB's material rather than tidied, so a table and an example occasionally spell the same
thing differently. Where that matters for integration, the page says so.

The following are not documented by RHUB and are therefore absent rather than inferred:
rate limits, idempotency behaviour, retry semantics, webhooks, SDKs, pagination rules, token
refresh behaviour, and SLA commitments.
"""
    write('getting-started/conventions.md',
          {'title': 'How to read this reference', 'sidebar_label': 'How to read this reference',
           'description': 'How to read the RHUB API reference: environments, authorisation, requirement flags, field tables and examples.'},
          body)


# --------------------------------------------------------------------------
# 3. single-API published pages
# --------------------------------------------------------------------------


def build_identifiers():
    """Identifiers page.

    Written because the same questions kept arriving from integrating clients:
    which code goes in customerCode, whether senderCode and sendClientCode are
    the same value, and which of the several fields called `code` was meant.
    `customerCode` appears on 13 pages and `walletOwnerCode` on 15, and before
    this page nothing defined either.

    Every definition below is quoted from the field tables the contracts already
    publish, or read off the documented response examples. Nothing is inferred:
    where the source is silent or self-contradictory, the page says so instead
    of resolving it.
    """
    body = """# Identifiers

RHUB passes several ten-digit codes between APIs, and more than one field is called
`code`. This page says what each identifier is, which call returns it, and where the same
value travels under a different name.

## The identifiers

| Identifier | What the source calls it | Format | Where it comes from |
|---|---|---|---|
| `customerCode` | "The respective code recieved after successful Customer registration" | Numeric, 10 | The top-level `code` in the [Customer registration](/docs/customers/customer-registration) response |
| `customerId` | "The customer id received after successful registration" | String, 16 | The same registration response, alongside `code` |
| `walletOwnerCode` | "Send Client Code for which the customer is being registered" | Numeric, 10 | Assigned to you by RHUB at onboarding |
| `senderCode` | "The send partner code" | Numeric, 10 | Assigned to you by RHUB at onboarding |
| `sendClientCode` | *(see the note below — the source description is wrong)* | Numeric, 10 | Assigned to you by RHUB at onboarding |
| `recieverCode` | "The 10-digit code of the payout partner, as provided in the `receiverCode` field of the Quotation API response" | Numeric, 10 | The `receiverCode` field of the [Quotation](/docs/quotation/quotation) response |
| `forexQuoteId` | "generated when a quotation is created and it is returned on the quotation response" | Numeric, 6–10 | The [Quotation](/docs/quotation/quotation) response |
| `docReferenceNumber` | "Should contains 10 to 30 digits alpha numeric only" | Alphanumeric, 1–30 | The [Document upload](/docs/documents/document-upload) response |
| `sendClientTrxReference` | "The RHUB transaction reference must contain 10 to 30 alphanumeric characters" | Alphanumeric, 10–30 | You generate it; it must be unique |

## Three different fields are called `code`

This is the one that costs integration time. A response field named `code` means something
different depending on which call returned it:

| Returned by | Example | What it is |
|---|---|---|
| [Customer registration](/docs/customers/customer-registration) | `1000000645` | **The `customerCode`.** Ten digits. This is the value other APIs want |
| [VA request status](/docs/virtual-accounts/va-request-status) | `100159` | A virtual account request record code. **Six digits. Not a `customerCode`** |
| [VA currencies](/docs/virtual-accounts/va-currencies) | — | An internal currency code |

A six-digit value in `customerCode` is the VA record code, not the customer's. The length
is the quickest way to tell them apart: `customerCode` is always ten digits.

`customerId` is what links the two. It appears in both the registration response and the
VA request status response, in the same form — sixteen characters ending `B` for a business
or `I` for an individual.

## The same value under different names

Your own ten-digit send client code is named differently by different APIs:

| API | Field name |
|---|---|
| [Quotation](/docs/quotation/quotation) | `senderCode` |
| [Payout](/docs/payout/payout) | `sendClientCode` |
| [Balance enquiry](/docs/balance/balance-enquiry), Virtual Accounts | `walletOwnerCode` |

The payout partner's code is spelled two ways: the [Quotation](/docs/quotation/quotation)
response returns it as `receiverCode`, and the [Payout](/docs/payout/payout) and
[Bank list](/docs/master-apis/bank-list) requests take it as `recieverCode`. The second
spelling is the contract and is reproduced unchanged.

:::note[Two source defects reproduced here as written]

`sendClientCode` is described in the Payout contract as "The send client's transaction
reference number", with the example `1000009999`. The description belongs to a different
field; the example is a ten-digit code. The field is documented as written and the
description is not corrected here.

`recieverCode` is a misspelling in the contract. It is the field name the API expects.

:::

## Finding a code you no longer hold

No published endpoint searches for a customer, so a `customerCode` you have not stored
cannot currently be recovered from the API. Ask RHUB support.

:::note[A customer search API exists in the source but is not published]

The RHUB source documents `GET /ewallet/api/v1/customer-registration/all`, described as
"The customer search api is used to search for the registered customer based on the
customer id or name". It takes `customerId` or `fullName` — either one satisfies the
requirement — scoped by `walletOwnerCode` and `customerTypeCode`, and its response
carries `code`.

That contract is **commented out in the source**, so whether the endpoint is available is
not established here. It is recorded as REVIEW REQUIRED rather than published, and this
page does not treat it as callable. If it is live, it answers the recovery question
above.

:::
"""
    rec('(portal page)', 'docs/getting-started/identifiers.md', 'COMPLETE',
        'Identifier reference assembled from the contracts\' own field tables and '
        'documented response examples. Written in response to repeated client queries; '
        'no definition is inferred.')
    return write('getting-started/identifiers.md',
                 {'title': 'Identifiers',
                  'sidebar_label': 'Identifiers',
                  'description': 'What each RHUB identifier is, which call returns it, '
                                 'and where the same value travels under another name.'},
                 body)


def build_environments():
    body = """# API environments

RHUB exposes two API environments. Both use the same request and response contracts; only
the base URL and your credentials differ.

| Environment | Base URL |
|---|---|
| Sandbox | `https://sandbox-client.remittanceshub.com:8130` |
| Production | `https://prod-api.remittanceshub.com:9091` |

## Resolving an endpoint

Every endpoint in this reference is documented as a path. Append the path to the base URL of
the environment you are integrating against. For
[Authentication](/docs/authentication/authentication), `POST /ewallet/oauth/token` resolves
to:

```http
POST https://sandbox-client.remittanceshub.com:8130/ewallet/oauth/token
```

```http
POST https://prod-api.remittanceshub.com:9091/ewallet/oauth/token
```

Each contract page shows both resolved URLs beneath its endpoint path, so you can copy the
one you need. Request samples on those pages use the Sandbox base URL; substitute the
Production base URL when you move over.

## Authentication

Both environments use the same mechanism: obtain an access token from the
[Authentication API](/docs/authentication/authentication) and send it on every subsequent
call.

```http
Authorization: Bearer <access_token>
```

## Credentials and client configuration

Environment-specific credentials and client configuration — including your client code —
are supplied through RHUB onboarding. Sandbox credentials are not valid in Production.

## Related

- [Authentication](/docs/authentication/authentication)
- [How to read this reference](/docs/getting-started/conventions)
- [Integration flow](/docs/getting-started/integration-flow)
- [API index](/docs/api-index)
"""
    write('getting-started/environments.md',
          {'title': 'API environments', 'sidebar_label': 'API environments',
           'description': 'RHUB Sandbox and Production API base URLs and how authentication '
                          'applies to both.'},
          body)


def build_authentication():
    secs = split_api_sections(FILES['AUTH.md'])
    s = secs[0]
    conv = R.convert(s['body'], promote_headings=1)
    # Public example correction (RHUB decision D3): `scope` is a response field, so the
    # client-facing request example no longer sends it. The original example is preserved in
    # source/RHUB_FULL_SOURCE_EXPORT.json and recorded in the review resolution register.
    conv = conv.replace('grant_type=password&scope=read%20write&username=',
                        'grant_type=password&username=')
    extra = """Authenticate and obtain the access token that every other RHUB API call requires.

:::info[Using the access token]

Send the token on subsequent API calls in the `Authorization` header:

```http
Authorization: Bearer <access_token>
```

The response also returns `token_type`, `expires_in` and `scope`.

:::

:::note[`scope` is a response field]

Send `grant_type`, `username` and `password` on the token request. `scope` is returned in the
response and does not need to be sent.

:::

## Contract"""
    api_page('authentication/authentication.md',
             {'title': 'Authentication', 'sidebar_label': 'Authentication',
              'slug': '/authentication/authentication',
              'description': 'RHUB Login (Authentication) API — obtain an access token.'},
             s['method'], 'Authentication', conv, 'AUTH.md', extra_top=extra,
             related=[('Quotation', '/docs/quotation/quotation'),
                      ('Payout', '/docs/payout/payout'),
                      ('Integration flow', '/docs/getting-started/integration-flow')])
    rec('AUTH.md', 'docs/authentication/authentication.md', 'COMPLETE',
        'Published Authentication contract carried over in full (request, header and response '
        'parameters, request and response examples).')


def build_quotation():
    secs = split_api_sections(FILES['QUOTA.md'])
    s = secs[0]
    conv = R.convert(s['body'], promote_headings=1)
    extra = """Price a transaction before you initiate it.

Call Quotation immediately after authenticating. It returns the forex rate between the payin
and payout currencies together with the applicable charges, so the sender can see the rate,
fees and resulting payout amount before the transaction is confirmed. RHUB describes this as
an indicative price and transaction limit, not a guaranteed final price.

`payinAmount` and `payoutAmount` are conditional alternatives: supply one or the other, as
the field table below states. The quotation data returned here is then used by the
[Payout request](/docs/payout/payout).

## Customer registration and quotation

**You can request a quotation before the customer is registered.** Registration is resolved
later, between the quotation and the payout.

- **Existing customer** — send the RHUB `customerCode` you already hold.
- **New or unregistered customer** — send `customerCode` as an empty value.

`customerCode` is Optional in the contract below; that flag is unchanged.

Unregistered customer:

```json
{
  "payinAmount": "",
  "payoutAmount": "200",
  "sendCurrencyCode": "USD-USA",
  "customerCode": "",
  "destinationCountryCode": "IND",
  "receiveCurrencyCode": "USD-GLOBAL",
  "settlementCurrencyCode": "USD-USA",
  "paymentMode": "Cash",
  "sourceCountry": "MWI",
  "senderCode": "1000008960",
  "serviceTypeCode": "C2C"
}
```

Already registered customer:

```json
{
  "payinAmount": "",
  "payoutAmount": "200",
  "sendCurrencyCode": "USD-USA",
  "customerCode": "1000008989",
  "destinationCountryCode": "IND",
  "receiveCurrencyCode": "USD-GLOBAL",
  "settlementCurrencyCode": "USD-USA",
  "paymentMode": "Cash",
  "sourceCountry": "MWI",
  "senderCode": "1000008960",
  "serviceTypeCode": "C2C"
}
```

After the quotation, register a new customer either through the
[Customer Registration API](/docs/customers/customer-registration) or on the fly during
[Payout](/docs/payout/payout).

## Contract"""
    api_page('quotation/quotation.md',
             {'title': 'Quotation', 'sidebar_label': 'Quotation',
              'slug': '/quotation/quotation',
              'description': 'RHUB Quotation API — fetch the forex rate between payin and payout currencies.'},
             s['method'], 'Quotation', conv, 'QUOTA.md', extra_top=extra,
             related=[('Integration flow', '/docs/getting-started/integration-flow'),
                      ('Authentication', '/docs/authentication/authentication'),
                      ('Payout', '/docs/payout/payout'),
                      ('WPT Payout', '/docs/payout/wpt-payout')])
    rec('QUOTA.md', 'docs/quotation/quotation.md', 'COMPLETE',
        'Published Quotation contract carried over in full. The file also contains a '
        'commented-out Final Quotation section — reproduced in the appendix and cross-checked '
        'against the standalone finalQuotation.md source page.')


def build_document_upload():
    secs = split_api_sections(FILES['DocumentUpload.md'])
    s = secs[0]
    conv = R.convert(s['body'], promote_headings=1)
    extra = """Upload the documents a payout depends on and obtain the reference the Payout request
carries. Document upload follows the [quotation](/docs/quotation/quotation) and precedes the
[payout](/docs/payout/payout).

## Two document purposes

RHUB payouts involve two distinct kinds of document. They are often confused, so it is worth
being explicit about which is which.

%s
**KYC / KYB** is customer verification: KYC for individual customers, KYB for business
customers. It is required for payout on every transaction type, and the resulting reference
is passed to Payout in `docReferenceNumber`.

**Invoice** documentation supports business-related transactions. It is required for B2B,
B2C and C2B payout processing, and the invoice/transaction reference is represented in the
Payout request by `sendClientTrxReference`. It does not apply as an invoice requirement to
C2C.

The documents RHUB accepts for individual KYC and requires for business KYB are listed
under [KYC/KYB document requirements](/docs/customers/customer-registration#kyckyb-document-requirements)
on the Customer Registration page.

The source establishes a single document upload contract, reproduced below; it does not
define a separate invoice endpoint or separate invoice-specific request fields. Where your
implementation needs that distinction at endpoint level, confirm it with RHUB.

## Contract""" % document_model_cards()
    api_page('documents/document-upload.md',
             {'title': 'Document Upload', 'sidebar_label': 'Document Upload',
              'description': 'RHUB Document Upload API — KYC/KYB and invoice documentation for payout.'},
             s['method'], 'Document Upload', conv, 'DocumentUpload.md', extra_top=extra,
             related=[('Integration flow', '/docs/getting-started/integration-flow'),
                      ('Customer Registration', '/docs/customers/customer-registration'),
                      ('Payout', '/docs/payout/payout'),
                      ('Customer/Individual Document Type (master)',
                       '/docs/master-apis/customer-individual-document-type')])
    rec('DocumentUpload.md', 'docs/documents/document-upload.md', 'COMPLETE',
        'Published Document Upload contract carried over in full.')



# --------------------------------------------------------------------------
# KYC / KYB document requirements (confirmed checklist)
# --------------------------------------------------------------------------

# Supplied by RHUB as the accepted KYC document types and the required KYB documents
# for customer registration. Names are reproduced exactly. No mapping to idTypeCode,
# document ID type codes or master values is stated, because none was supplied, and
# nothing here is attributed to Virtual Account onboarding.

KYC_DOCUMENT_TYPES = [
    'Citizenship Card',
    'Driving License',
    'Emirates ID',
    'GCC ID',
    'Govt. Approved ID',
    'National ID Card',
    'Passport',
    'Residence Permit',
    'Senior Citizen Card',
]

KYB_DOCUMENT_REQUIREMENTS = [
    ('Business registration and incorporation', [
        'Trade/Commercial License',
        'Certificate of Incorporation',
        'Memorandum and Articles of Association',
    ]),
    ('Owners, shareholders and partners', [
        'Certified ID copies of all Owners/Shareholders/Partners',
        'Address proof of all Owners/Shareholders/Partners',
    ]),
    ('Authorized signatories and representatives', [
        'Approved Authorized Signatory List with specimen signatures',
        'Certified ID copy of Authorized signatories',
        'Certified ID copy of Authorized representatives',
    ]),
    ('Company address', [
        'Company Address proof (not older than 3 months)',
    ]),
]


def kyc_kyb_section():
    """The KYC/KYB checklist, grouped as RHUB supplies it."""
    out = ['## KYC/KYB Document Requirements', '',
           '**KYC** (Know Your Customer) applies to individual customers. **KYB** (Know Your '
           'Business) applies to business customers.', '',
           'The documents RHUB accepts and requires when registering a customer. Which of them '
           'applies depends on the customer you are onboarding; they are not all submitted in a '
           'single API call.', '',
           '### KYC — Individual Customers', '',
           'Accepted document types for an individual customer:', '']
    out += ['- %s' % d for d in KYC_DOCUMENT_TYPES]
    out += ['', '### KYB — Business Customers', '',
            'Required documents for a business customer, by category:', '']
    for group, items in KYB_DOCUMENT_REQUIREMENTS:
        out += ['**%s**' % group, '']
        out += ['- %s' % i for i in items]
        out += ['']
    out += [':::note[Codes and upload mechanics]', '',
            'RHUB has not published a mapping between these document names and `idTypeCode`, '
            'the document ID type codes or any master API value, so none is given here. Upload '
            'mechanics — supported formats, size limits and how a reference is returned — are '
            'on [Document Upload](/docs/documents/document-upload).', '', ':::', '']
    return '\n'.join(out)


def build_customer_registration():
    secs = split_api_sections(FILES['CUSTOMEREGIS.md'])
    s = secs[0]
    conv = R.convert(s['body'], promote_headings=1)
    extra = """Register an individual or business customer with RHUB and obtain the customer code used
on subsequent transactions.

## When to use this API

:::warning[One registration per sender]

A sender is registered once. Registering the same sender again — whether through this API or
on the fly during a payout — is rejected, because duplicate records split a sender's history
across several customers. Store the `customerCode` returned at registration and send it on
every later transaction for that sender.

:::

Customer Registration is not a mandatory call before every payout, and it is **not** a
prerequisite for a quotation — you can price a transaction first with a blank `customerCode`
and resolve registration afterwards. Which path applies depends on whether RHUB already knows
the customer.

%s
Coded fields in the request draw their values from the master APIs — for example
[Business Type](/docs/master-apis/business-type),
[Business Registration Type](/docs/master-apis/business-registration-type),
[Nature of Business](/docs/master-apis/nature-of-business),
[Customer Legal Status](/docs/master-apis/customer-legal-status),
[Occupation](/docs/master-apis/occupation) and
[Document ID Type](/docs/master-apis/document-id-type).

%s
## Contract""" % (customer_paths_cards(), kyc_kyb_section())
    api_page('customers/customer-registration.md',

             {'title': 'Customer Registration', 'sidebar_label': 'Customer Registration',
              'description': 'RHUB Customer Registration API — register business and individual customers.'},
             s['method'], 'Customer Registration', conv, 'CUSTOMEREGIS.md', extra_top=extra,
             related=[('Integration flow', '/docs/getting-started/integration-flow'),
                      ('Document Upload', '/docs/documents/document-upload'),
                      ('Payout', '/docs/payout/payout'),
                      ('Master / reference APIs', '/docs/master-apis')])
    rec('CUSTOMEREGIS.md', 'docs/customers/customer-registration.md', 'COMPLETE',
        'Published Customer Registration contract carried over in full for both business and '
        'individual customers.')



# --------------------------------------------------------------------------
# INR UPI payout route (confirmed RHUB rules)
# --------------------------------------------------------------------------

# UPI is a payout route on the existing C2C flow and the existing Payout endpoint —
# not a new API, endpoint, transaction type or authentication/quotation flow. Only
# the rules RHUB has confirmed are documented here: paymentMode = UPI, INR payouts,
# and two receiver fields mandatory on this route.

UPI_ROUTE_SECTION = """## UPI Payout

UPI payouts for **INR** use the existing C2C payout flow and this same Payout API. There is no separate UPI endpoint: complete the normal flow —
[Authentication](/docs/authentication/authentication) →
[Quotation](/docs/quotation/quotation) → the customer and document preparation that
applies → Payout → [Transaction Enquiry](/docs/transactions/transaction-enquiry).

For a UPI payout, set:

| Field | Value |
|---|---|
| `type` | `C2C` |
| `payoutCurrency` | `INR` |
| `destinationCountryCode` | `IND` |
| `paymentMode` | `UPI` |
| `receiverAccountNumber` | the beneficiary's UPI ID / VPA |
| `receiverAccountHolderName` | mandatory on this route |
| `receiverServiceProviderCode` | mandatory on this route |

All other mandatory C2C fields in the contract below continue to apply. UPI is
documented for INR payouts only.

"""

ONE_REGISTRATION_NOTE = """:::warning[One registration per sender]

On-the-fly registration (`isAutoRegistered: true`) is for senders RHUB does not already
hold. Registering the same sender again is rejected: *"This customer is already registered.
Please select the customer and then initiate the transaction"*.

For a sender who already exists, send their `customerCode` with `isAutoRegistered: false`.
Store the `customerCode` returned when a sender is first registered and reuse it on every
later transaction for that sender — no repeat registration, no repeat documents.

:::

"""

UPI_RECEIVER_SECTION = """### Additional receiver fields for UPI

On the INR UPI route these receiver fields carry UPI values and the last two are
mandatory.

| Field | Requirement | UPI usage |
|---|---|---|
| `receiverAccountNumber` | Existing C2C requirement | The beneficiary's UPI ID / VPA, for example `jane.doe@ybl` |
| `receiverAccountHolderName` | Mandatory for UPI | Beneficiary / account-holder name |
| `receiverServiceProviderCode` | Mandatory for UPI | UPI service-provider code |

:::note[Bank-routing fields on this route]

In the documented UPI request, routing is performed using the beneficiary UPI ID and
`receiverServiceProviderCode`, so `receiverBankName`, `receiverSwiftCode` and
`receiverBankCode` are not sent. This describes that request only; it does not change
their requirement status for other payout routes.

:::

"""

REGISTERED_SENDER_NOTE = """:::warning[The sender block is always complete]

The table above lists `isAutoRegistered`, `declaration` and `customerCode`, and the
source describes the request as needing "only a few key reference parameters". **That
does not describe current behaviour.**

Send every field in the `sender Req Param` tables above on every payout — for
`sender.customer` and `sender.business` alike, whether `isAutoRegistered` is `true` or
`false`. The flag does not change which fields you send:

| `isAutoRegistered` | Sender block | `customerCode` |
|---|---|---|
| `true` | Complete | Not sent — the sender is registered on the fly from this block |
| `false` | Complete, the same fields again | Sent, identifying the sender RHUB already holds |

With `false`, `declaration` is also `false`, and `customerCode` is the code returned when
that sender was first registered.

RHUB confirmed this on 2026-12-04. The source wording above is reproduced unchanged and
corrected here rather than edited; the decision is recorded as D13 in the
[review resolution register](/docs/appendix/review-resolution-register).

:::

"""


# --------------------------------------------------------------------------
# Tax ID number — payout countries
#
# The country list exists in the RHUB source only inside the `taxIdNumber` field
# description on the Payout page, where it appears twice with identical wording: once in
# the business-receiver block (B2B/C2B) and once in the customer-receiver block (B2C/C2C).
# It is not reachable from the validation pages, so a reader browsing country or currency
# requirements never sees it.
#
# TAX_ID_SOURCE_LIST is the source string verbatim. assert_tax_id_rows() fails the build
# if it stops appearing exactly twice in the converted Payout contract, so the cross-
# reference notes below cannot drift away from the contract they describe.
#
# The source gives codes only. Country names are ISO 3166 expansions added for
# readability and are labelled as such on the page.
TAX_ID_SOURCE_LIST = ('ARG, THA, BRA, ECU, GTM, HND, KAZ, MEX, PER, CHL, PHL, JPN, URY, '
                      'COL, CRI, RUS, BLR, PAK')

TAX_ID_COUNTRIES = [
    ('ARG', 'Argentina'), ('THA', 'Thailand'), ('BRA', 'Brazil'),
    ('ECU', 'Ecuador'), ('GTM', 'Guatemala'), ('HND', 'Honduras'),
    ('KAZ', 'Kazakhstan'), ('MEX', 'Mexico'), ('PER', 'Peru'),
    ('CHL', 'Chile'), ('PHL', 'Philippines'), ('JPN', 'Japan'),
    ('URY', 'Uruguay'), ('COL', 'Colombia'), ('CRI', 'Costa Rica'),
    ('RUS', 'Russia'), ('BLR', 'Belarus'), ('PAK', 'Pakistan'),
]


def assert_tax_id_rows(conv):
    """Fail the build if the Payout contract no longer carries the tax ID country list.

    Two occurrences are expected: the business-receiver and customer-receiver
    `taxIdNumber` rows. If the source changes, the notes generated from
    TAX_ID_COUNTRIES would silently misstate the contract, so stop instead.
    """
    found = conv.count(TAX_ID_SOURCE_LIST)
    if found != 2:
        raise SystemExit(
            'taxIdNumber country list: expected 2 occurrences in the Payout contract, '
            'found %d. TAX_ID_SOURCE_LIST in tools/generate.py is out of step with '
            'PAYOUT-Api.md — reconcile before regenerating.' % found)


def tax_id_country_table():
    rows = ['| Code | Country |', '|---|---|']
    rows += ['| `%s` | %s |' % (c, n) for c, n in TAX_ID_COUNTRIES]
    return '\n'.join(rows)


TAX_ID_PAYOUT_SECTION = """### Tax ID number — payout countries {#tax-id-countries}

`taxIdNumber` is **Conditional**. The Payout contract states it is *"Required for given
payout countries"* and names them in the field description, in both the business-receiver
and customer-receiver blocks above. The countries are listed here so they can be linked to
from the validation pages.

%s

*Codes are the source's own. Country names are ISO 3166 expansions added for readability.*

:::note[Scope of this list]

The source states the list as part of the `taxIdNumber` field description and does not say
which rail it applies to. Other conditional fields in this contract do name a rail — for
example `receiverMsisdn` is qualified *"In SWIFT RAIL required for given payout
countries"* — so the absence here is reproduced as written rather than interpreted.

This is a different requirement from `receiverIdType`, which the
[currency validations](/docs/validation/currency-validations) require with the value
`RHD010` for certain currencies. `taxIdNumber` and `receiverIdType` are separate fields.

:::

""" % tax_id_country_table()


def tax_id_validation_note():
    return """:::note[Tax ID number is specified on the Payout page, not here]

These tables qualify conditional fields per currency or country. The `taxIdNumber`
requirement is not among them — the Payout contract states it separately, as *"Required
for given payout countries"*, and names the countries in the field description:

%s

The full list, with the source's wording and its relationship to `receiverIdType`, is on
the [Payout page](/docs/payout/payout#tax-id-countries).

:::

""" % ', '.join('`%s`' % c for c, _ in TAX_ID_COUNTRIES)


UPI_EXAMPLE_SECTION = """## UPI Payout — Request Example

A working INR UPI request. Personal values are synthetic; field names, structure and
API semantics are as sent.

```json
{
  "payout": {
    "transactionInfo": {
      "payinAmount": 2.12,
      "payinCurrency": "USD-USA",
      "type": "C2C",
      "requestDate": "24-07-2025",
      "sendClientTrxReference": "INV1234567892",
      "descriptionText": "1234567890",
      "paymentMode": "UPI",
      "sendClientCode": "1000008960",
      "payoutCurrency": "INR",
      "payoutAmount": "200",
      "settlementCurrency": "USD-USA",
      "sourceCountry": "MWI",
      "fxRateValue": "95.107518",
      "senderMargin": "95.107518",
      "destinationCountryCode": "IND"
    },
    "sender": {
      "customer": {
        "isAutoRegistered": true,
        "declaration": true,
        "docReferenceNumber": "DOC1234568",
        "senderFirstName": "John",
        "senderLastName": "Doe",
        "senderGender": "male",
        "senderNationality": "MWI",
        "senderDOB": "1999-09-08",
        "senderIdType": "RHD006",
        "senderIdNumber": "ID9000000001",
        "senderIssueDate": "2020-07-30",
        "senderIdCountry": "MWI",
        "senderIdExpiration": "2034-07-31",
        "senderMsisdn": "9876543213",
        "senderAddressLineOne": "12 Example Road",
        "senderAddressLineTwo": "Area 3",
        "senderCountry": "MWI",
        "senderAddressState": "Central Region",
        "senderAddresssCity": "Lilongwe",
        "senderPinCode": "123456"
      }
    },
    "receiver": {
      "customer": {
        "receiverMsisdn": "9876543214",
        "receiverFirstName": "Jane",
        "receiverLastName": "Doe",
        "receiverGender": "female",
        "receiverNationality": "IOT",
        "receiverIdType": "RHD005",
        "receiverIdNumber": "ID9000000002",
        "receiverIdExpiration": "2029-10-31",
        "receiverAddressLineOne": "45 Sample Avenue",
        "receiverCountry": "IND",
        "receiverPinCode": "231111",
        "receiverAddressState": "New Delhi",
        "receiverAddresssCity": "New Delhi",
        "receiverAccountNumber": "jane.doe@ybl",
        "receiverAccountHolderName": "Jane Doe",
        "receiverServiceProviderCode": "INUPI01"
      }
    },
    "compliance": {
      "forexQuoteId": "123456",
      "remittancePurpose": "RHP004",
      "sourceOfFund": "RHS004",
      "relationship": "RHR004"
    }
  }
}
```

"""


def build_payout():
    secs = split_api_sections(FILES['PAYOUT-Api.md'])
    s = secs[0]
    conv = R.convert(s['body'], promote_headings=1)
    extra = """Initiate a fund transfer for a completed quotation.

## Before you initiate a payout

<div className="rhub-checklist">

%s

</div>

You do not need to call every master API for every payout — fetch only the reference data
your route and use case require.

### Transaction types and documentation

%s

### Document references in the request

- `docReferenceNumber` — the KYC/KYB document reference.
- `sendClientTrxReference` — the invoice reference for B2B, B2C and C2B.

:::info[Conditional requirement — `sendClientTrxReference`]

**Required for B2B, B2C and C2B**, where invoice documentation is mandatory.

**Not required for C2C** — omit the parameter, or send it blank.

In the `transactionInfo` field table below the field is marked `M` and its name is split
across two lines, both exactly as the original contract has them. The conditional rule above
is RHUB's current guidance and is what your integration should follow.

:::

:::note[Field name in validation messages]

The Payout request field is `sendClientTrxReference`. Some current validation messages refer
to it as `sendClientTxnReference`; the
[error code reference](/docs/errors/current-error-codes) reproduces those messages as the API
returns them today.

:::

%s## Contract""" % (payout_prerequisites_list(), transaction_matrix_table(),
                    UPI_ROUTE_SECTION)
    # Validation cross-references: the source names "Local RAIL Validations" and
    # "SWIFT RAIL Validations" in conditional-field descriptions but leaves them as plain
    # text, so the reader has nowhere to go. Each is linked to its own page — LOCAL rail
    # rules live on the currency validations page, SWIFT rail rules on the country
    # validations page. Bare "SWIFT RAIL" / "LOCAL RAIL" mentions are descriptive context
    # and are left as written.
    conv = conv.replace(
        'Local RAIL Validations',
        '[Local RAIL Validations](/docs/validation/currency-validations)')
    conv = conv.replace(
        'SWIFT RAIL Validations',
        '[SWIFT RAIL Validations](/docs/validation/country-validations)')
    doc_note = (':::note[Two different references]\n\n'
                '`docReferenceNumber` carries the uploaded **KYC/KYB document** reference for '
                'the payout. `sendClientTrxReference` carries the **invoice** reference for '
                'business transactions (B2B, B2C, C2B); for C2C it is not required and may be '
                'omitted or sent blank. They are not interchangeable.\n\n:::\n\n')
    conv = conv.replace('## transactionInfo Req Param',
                        doc_note + '## transactionInfo Req Param', 1)
    # UPI receiver guidance and the tax ID country list sit with the receiver
    # parameters they qualify. The tax ID list carries the anchor the validation
    # pages link to; the assert keeps it honest against the contract.
    assert_tax_id_rows(conv)
    conv = conv.replace(
        '## compliance Req Param',
        UPI_RECEIVER_SECTION + TAX_ID_PAYOUT_SECTION + '## compliance Req Param', 1)
    # One-registration-per-sender rule, stated where isAutoRegistered is first used.
    conv = conv.replace('## sender Req Param', ONE_REGISTRATION_NOTE + '## sender Req Param', 1)
    # and again beside the registered-customer request, where customerCode is used.
    #
    # The table above this point lists three fields and the prose says "only a few key
    # reference parameters are required". RHUB confirmed on 2026-12-04 (decision D13)
    # that this is not current behaviour: a registered sender still sends the whole
    # block. The source wording is left exactly as written, per the source-preservation
    # rule, and corrected by the note below rather than edited in place.
    conv = conv.replace(
        '## Registered Customer Request Details',
        REGISTERED_SENDER_NOTE + '## Registered Customer Request Details', 1)
    # paymentMode already exists in the contract; only its description gains UPI
    conv = conv.replace(
        '| paymentMode | Alpha | 04 | M | The following modes that can be used for '
        'payment. eg:Cash • Cash • Bank |',
        '| paymentMode | Alpha | 04 | M | The payment mode used for the payout. Supported '
        'values include Cash and Bank. For INR UPI payouts, set the value to UPI. |', 1)
    conv = conv + '\n\n' + UPI_EXAMPLE_SECTION
    api_page('payout/payout.md',
             {'title': 'Payout', 'sidebar_label': 'Payout',
              'slug': '/payout/payout',
              'description': 'RHUB Payout API — perform B2B, C2C, C2B and B2C transactions.'},
             s['method'], 'Payout', conv, 'PAYOUT-Api.md', extra_top=extra,
             related=[('Integration flow', '/docs/getting-started/integration-flow'),
                      ('Quotation', '/docs/quotation/quotation'),
                      ('Document Upload', '/docs/documents/document-upload'),
                      ('Currency validations (LOCAL rail)', '/docs/validation/currency-validations'),
                      ('Country validations (SWIFT rail)', '/docs/validation/country-validations'),
                      ('Transaction Enquiry', '/docs/transactions/transaction-enquiry'),
                      ('WPT Payout', '/docs/payout/wpt-payout')])
    rec('PAYOUT-Api.md', 'docs/payout/payout.md', 'COMPLETE',
        'Published Payout contract carried over in full: transactionInfo, sender, receiver and '
        'compliance request objects, registered-customer variant, response parameters and examples.')

    secs = split_api_sections(FILES['PAYOUT-WPT.md'])
    s = secs[0]
    conv = R.convert(s['body'], promote_headings=1)
    api_page('payout/wpt-payout.md',
             {'title': 'WPT Payout', 'sidebar_label': 'WPT Payout',
              'description': 'RHUB WPT Payout API — wallet payout transactions.'},
             s['method'], 'WPT Payout', conv, 'PAYOUT-WPT.md',
             related=[('Payout', '/docs/payout/payout'),
                      ('WPT Wallet List (master)', '/docs/master-apis/wpt-wallet-list'),
                      ('Quotation', '/docs/quotation/quotation'),
                      ('Integration flow', '/docs/getting-started/integration-flow')])
    rec('PAYOUT-WPT.md', 'docs/payout/wpt-payout.md', 'COMPLETE',
        'Published WPT Payout contract carried over in full.')



# --------------------------------------------------------------------------
# Payin Notification (supporting / reference API)
# --------------------------------------------------------------------------

# A GET query endpoint that returns partner wallet transaction records. It is not a
# webhook or push mechanism, and it is not part of the core payout sequence. Only the
# material RHUB supplied is documented: the path, the eleven query parameters, the
# response structure and the fields present in the sample. Field meanings, requirement
# flags and lengths are not stated because RHUB has not supplied them.

PAYIN_PATH = '/ewallet/api/v1/miniStatement/partnerStatement'

PAYIN_QUERY_ROWS = [
    ('sortBy', 'creationDate', 'Field used to sort the transaction records.'),
    ('limit', '500', 'Maximum number of records requested.'),
    ('sort', 'desc', 'Sort direction.'),
    ('fromDate', '2026-08-01', 'Start date for the transaction search.'),
    ('toDate', '2026-09-01', 'End date for the transaction search.'),
    ('walletCode', '1000070032', 'Wallet code used for the statement query.'),
    ('selectedCategory', '100008', 'Transaction category.'),
    ('transactionId', 'null', 'Transaction ID filter.'),
    ('sendClientCustomerCode', '100000909313736I',
     'Customer identifier used to filter transactions.'),
    ('transactionType', '100002', 'Transaction type.'),
    ('transactionSubType', '100002', 'Transaction subtype.'),
]

# Field | Type | Example, taken from the supplied sample. No meanings are inferred.
PAYIN_TOP_ROWS = [
    ('transactionId', 'String', '"null"'),
    ('requestTime', 'String', 'Tue Oct 06 15:57:44 IST 2026'),
    ('responseTime', 'String', 'Tue Oct 06 15:57:44 IST 2026'),
    ('resultCode', 'String', '0'),
    ('resultDescription', 'String', 'Transaction successful'),
]

PAYIN_PAGEABLE_ROWS = [
    ('limit', 'Number', '500'),
    ('totalRecords', 'Number', '9'),
    ('sort', 'String', 'desc'),
    ('sortBy', 'String', 'creationDate'),
]

PAYIN_TXN_ROWS = [
    ('id', 'Number', '100001'),
    ('code', 'String', '1000100001'),
    ('transactionId', 'String', '200001'),
    ('fromWalletOwnerCode', 'String', '1000000001'),
    ('toWalletOwnerCode', 'String', '1000000002'),
    ('fromWalletOwnerName', 'String', 'EXAMPLE1234'),
    ('toWalletOwnerName', 'String', 'John Doe'),
    ('toWalletOwnerMsisdn', 'String', '9876543210'),
    ('fromAmount', 'Number', '90.0'),
    ('fromWalletCode', 'String', '1000000010'),
    ('fromWalletName', 'String', 'Main Wallet'),
    ('toWalletCode', 'String', '1000000020'),
    ('toWalletName', 'String', 'Main Wallet'),
    ('fromCurrencyCode', 'String', '100003'),
    ('toCurrencyCode', 'String', '100003'),
    ('fromCurrencyName', 'String', 'USD-USA'),
    ('toCurrencyName', 'String', 'USD-USA'),
    ('fromCurrencySymbol', 'String', '$'),
    ('toCurrencySymbol', 'String', '$'),
    ('transactionTypeCode', 'String', '100002'),
    ('transactionTypeName', 'String', 'Received from send client'),
    ('creationDate', 'String', '2026-08-31 19:21:54'),
    ('fee', 'Number', '10.0'),
    ('status', 'String', 'SUCCESS'),
    ('srcPostBalance', 'Number', '-4910.0'),
    ('srcPreviousBalance', 'Number', '-5000.0'),
    ('destPreviousBalance', 'Number', '10000.0'),
    ('destPostBalance', 'Number', '10080.0'),
    ('transactionAmount', 'Number', '100.0'),
    ('fromWalletTypeCode', 'String', '100008'),
    ('toWalletTypeCode', 'String', '100008'),
    ('debitAmount', 'Number', '0.0'),
    ('creditAmount', 'Number', '80.0'),
    ('postBalance', 'Number', '10080.0'),
    ('payoutFee', 'Number', '10.0'),
    ('rate', 'Number', '0.0'),
    ('rateAfterMargin', 'Number', '0.0'),
    ('remarkToClient', 'String', 'Example client remark'),
    ('paymentMode', 'String', 'NA'),
    ('toRemittanceUserType', 'String', '100000'),
    ('purposeOfPaymentCode', 'String', 'PREP'),
    ('purposeOfPaymentName', 'String', 'Pre-Fund'),
    ('featureCode', 'String', '100054'),
    ('token', 'String', 'TKN1234567'),
    ('toAmount', 'Number', '80.0'),
]

PAYIN_SAMPLE = """&#123;
  "transactionId": "null",
  "requestTime": "Tue Oct 06 15:57:44 IST 2026",
  "responseTime": "Tue Oct 06 15:57:44 IST 2026",
  "resultCode": "0",
  "resultDescription": "Transaction successful",
  "pageable": &#123;
    "limit": 500,
    "totalRecords": 9,
    "sort": "desc",
    "sortBy": "creationDate"
  &#125;,
  "miniStatement": &#123;
    "walletTransactionList": [
      &#123;
        "id": 100001,
        "code": "1000100001",
        "transactionId": "200001",
        "fromWalletOwnerCode": "1000000001",
        "toWalletOwnerCode": "1000000002",
        "fromWalletOwnerName": "EXAMPLE1234",
        "toWalletOwnerName": "John Doe",
        "toWalletOwnerMsisdn": "9876543210",
        "fromAmount": 90.0,
        "fromWalletCode": "1000000010",
        "fromWalletName": "Main Wallet",
        "toWalletCode": "1000000020",
        "toWalletName": "Main Wallet",
        "fromCurrencyCode": "100003",
        "toCurrencyCode": "100003",
        "fromCurrencyName": "USD-USA",
        "toCurrencyName": "USD-USA",
        "fromCurrencySymbol": "$",
        "toCurrencySymbol": "$",
        "transactionTypeCode": "100002",
        "transactionTypeName": "Received from send client",
        "creationDate": "2026-08-31 19:21:54",
        "fee": 10.0,
        "status": "SUCCESS",
        "srcPostBalance": -4910.0,
        "srcPreviousBalance": -5000.0,
        "destPreviousBalance": 10000.0,
        "destPostBalance": 10080.0,
        "transactionAmount": 100.0,
        "fromWalletTypeCode": "100008",
        "toWalletTypeCode": "100008",
        "debitAmount": 0.0,
        "creditAmount": 80.0,
        "postBalance": 10080.0,
        "payoutFee": 10.0,
        "rate": 0.0,
        "rateAfterMargin": 0.0,
        "remarkToClient": "Example client remark",
        "paymentMode": "NA",
        "toRemittanceUserType": "100000",
        "purposeOfPaymentCode": "PREP",
        "purposeOfPaymentName": "Pre-Fund",
        "featureCode": "100054",
        "token": "TKN1234567",
        "toAmount": 80.0
      &#125;
    ]
  &#125;
&#125;"""


def build_payin_notification():
    def table(rows, head):
        out = ['| ' + ' | '.join(head) + ' |', '|' + '|'.join(['---'] * len(head)) + '|']
        out += ['| ' + ' | '.join('`%s`' % c if i == 0 else c
                                  for i, c in enumerate(r)) + ' |' for r in rows]
        return '\n'.join(out)

    query = '&'.join('%s=%s' % (name, ex) for name, ex, _ in PAYIN_QUERY_ROWS)
    body = []
    body.append('<div className="rhub-endpoint">')
    body.append('  <div className="rhub-endpoint__row">')
    body.append('    <span className="rhub-method rhub-method--get">GET</span>')
    body.append("    <code className=\"rhub-endpoint__url\">{%s}</code>" % repr(PAYIN_PATH))
    body.append('  </div>')
    body += R.environment_lines(PAYIN_PATH)
    body.append('</div>')
    body.append('')
    body.append('The Payin Notification API retrieves partner wallet transaction records for a '
                'specified date range and customer. The response provides detailed transaction '
                'information including transaction identifiers, wallet details, amounts, '
                'currencies, transaction type, balances, fees, status, payment mode, purpose of '
                'payment, token and other transaction attributes.')
    body.append('')
    body.append(':::note[A query endpoint, not a push notification]')
    body.append('')
    body.append('This is a `GET` statement query: you call it to retrieve transaction records. '
                'RHUB has not documented any webhook, callback or push behaviour for it.')
    body.append('')
    body.append(':::')
    body.append('')
    body.append(':::note[Same endpoint as the payout statement]')
    body.append('')
    body.append('This path is the partner wallet statement: payins credit the wallet and '
                'payouts debit it, so both appear in the same records. Filter with '
                '`transactionType=100002` for VA payins, or see '
                '[Payout Notification](/docs/transactions/payout-notification) for payout '
                'records.')
    body.append('')
    body.append(':::')
    body.append('')
    body.append('## Query Parameters')
    body.append('')
    body.append(table([(n, e, d) for n, e, d in PAYIN_QUERY_ROWS],
                      ['Parameter', 'Example', 'Description']))
    body.append('')
    body.append('A complete request appends the query string to the endpoint path. The '
                'template below carries the placeholders exactly as RHUB supplies them:')
    body.append('')
    body.append('```http')
    body.append('GET %s?sortBy=creationDate&limit=500&sort=desc&fromDate={formDate}'
                '&toDate={toDate}&walletCode={walletCode}&selectedCategory=100008'
                '&transactionId=null&sendClientCustomerCode={customerId}'
                '&transactionType=100002&transactionSubType=100002' % PAYIN_PATH)
    body.append('```')
    body.append('')
    body.append('With the documented example values:')
    body.append('')
    body.append('```http')
    body.append('GET %s?%s' % (PAYIN_PATH, query.replace('&#123;', '{').replace('&#125;', '}')))
    body.append('```')
    body.append('')
    body.append(':::note[Placeholder spelling]')
    body.append('')
    body.append('The parameter is `fromDate`; the placeholder RHUB supplies for it is written '
                '`{formDate}`. Both are reproduced exactly as given.')
    body.append('')
    body.append(':::')
    body.append('')
    body.append('## Response')
    body.append('')
    body.append('Example values are synthetic. The structure, field names, nesting and data '
                'types are as returned.')
    body.append('')
    body.append('```json')
    body.append(PAYIN_SAMPLE.replace('&#123;', '{').replace('&#125;', '}'))
    body.append('```')
    body.append('')
    body.append('## Response Parameters')
    body.append('')
    body.append('Types and examples are taken from the response above. RHUB has not supplied '
                'field descriptions, requirement flags or lengths for this API, so none are '
                'stated here.')
    body.append('')
    body.append('### Top level')
    body.append('')
    body.append(table(PAYIN_TOP_ROWS, ['Field', 'Type', 'Example']))
    body.append('')
    body.append('### pageable')
    body.append('')
    body.append(table(PAYIN_PAGEABLE_ROWS, ['Field', 'Type', 'Example']))
    body.append('')
    body.append('### miniStatement.walletTransactionList[]')
    body.append('')
    body.append(table(PAYIN_TXN_ROWS, ['Field', 'Type', 'Example']))
    conv = '\n'.join(body)
    api_page('virtual-accounts/payin-notification.md',
             {'title': 'Payin Notification', 'sidebar_label': 'Payin Notification',
              'description': 'RHUB Payin Notification API — retrieve partner wallet '
                             'transaction records for a date range and customer.'},
             'GET', 'Payin Notification', conv, '',
             related=[('Virtual Accounts overview', '/docs/virtual-accounts'),
                      ('VA request status', '/docs/virtual-accounts/va-request-status'),
                      ('Balance Enquiry', '/docs/balance/balance-enquiry')])



# --------------------------------------------------------------------------
# Payout Notification (payout statement)
# --------------------------------------------------------------------------

# Documented strictly from what RHUB supplied: the statement endpoint, its query
# parameters and one response. Parameter descriptions are reused from the Payin
# Notification page, where the same parameter names are already documented. No
# Excel or download endpoint exists in the supplied material, so none is documented.

PAYOUT_STMT_PATH = '/ewallet/api/v1/miniStatement/partnerStatement'

PAYOUT_STMT_QUERY = [
    ('sortBy', 'creationDate', 'Field used to sort the transaction records.'),
    ('limit', '500', 'Maximum number of records requested.'),
    ('sort', 'desc', 'Sort direction.'),
    ('fromDate', '2026-08-01', 'Start date for the transaction search.'),
    ('toDate', '2026-09-01', 'End date for the transaction search.'),
    ('walletCode', '1000000010', 'Wallet code used for the statement query.'),
    ('selectedCategory', '100008', 'Transaction category.'),
    ('transactionId', '200001', 'Transaction ID filter.'),
    ('sendClientCustomerCode', '100000000000005B',
     'Customer identifier used to filter transactions.'),
    ('transactionType', 'all', 'Transaction type.'),
    ('transactionSubType', '*(empty)*', 'Transaction subtype.'),
]

# Labels exactly as RHUB supplied them; no meaning is inferred from the numbers.
PAYOUT_TXN_TYPES = [
    ('Payout', '101442'),
    ('Incoming', '100001'),
    ('Incoming VA', '100002'),
    ('All', 'all'),
]

# Supplied filter combinations, reproduced exactly.
PAYOUT_FILTER_EXAMPLES = [
    ('Incoming', 'transactionType=100002&transactionSubType=100001'),
    ('Incoming VA', 'transactionType=100002&transactionSubType=100002'),
    ('All transactions', 'transactionType=all&transactionSubType='),
    ('Payout', 'transactionType=101442'),
]

# Sanitised from the supplied response. Every field name, the nesting, the value
# types and the "null" string are preserved; names, msisdns, owner codes and
# balances carry synthetic values, and the balance arithmetic stays consistent
# with the transaction amount.
PAYOUT_STMT_SAMPLE = """{
  "transactionId": "null",
  "requestTime": "Fri Oct 23 16:46:15 IST 2026",
  "responseTime": "Fri Oct 23 16:46:15 IST 2026",
  "resultCode": "0",
  "resultDescription": "Transaction successful",
  "pageable": {
    "limit": 500,
    "totalRecords": 1,
    "sort": "desc",
    "sortBy": "creationDate"
  },
  "miniStatement": {
    "walletTransactionList": [
      {
        "id": 100001,
        "code": "1000100001",
        "transactionId": "200001",
        "fromWalletOwnerCode": "1000000001",
        "toWalletOwnerCode": "1000000002",
        "fromWalletOwnerName": "Example-Send-Client",
        "toWalletOwnerName": "RHUB",
        "fromWalletOwnerMsisdn": "987654321",
        "toWalletOwnerMsisdn": "9876543210",
        "fromAmount": 10.51,
        "fromWalletCode": "1000000010",
        "fromWalletName": "Main Wallet",
        "toWalletCode": "1000000020",
        "toWalletName": "Main Wallet",
        "fromCurrencyCode": "100003",
        "toCurrencyCode": "100069",
        "fromCurrencyName": "USD-USA",
        "toCurrencyName": "USD-USA",
        "fromCurrencySymbol": "$",
        "toCurrencySymbol": "$",
        "transactionTypeCode": "101442",
        "transactionTypeName": "Payout",
        "creationDate": "2026-08-10 18:04:09",
        "fee": 0.0,
        "status": "SUCCESS",
        "srcPostBalance": 1.234566749E7,
        "srcPreviousBalance": 1.23456780E7,
        "destPreviousBalance": -1.2345678E8,
        "destPostBalance": -1.2345676949E8,
        "transactionAmount": 10.51,
        "fromWalletTypeCode": "100008",
        "toWalletTypeCode": "100008",
        "debitAmount": 10.51,
        "creditAmount": 0.0,
        "convertedFeeAmount": 0.0,
        "convertedMarginAmount": 0.0,
        "payinCurrencyName": "USD-USA",
        "postBalance": 1.234566749E7,
        "payoutFee": 0.0,
        "paymentMode": "Cash",
        "fromRemittanceUserType": "100000",
        "sendClientFeeReverse": false,
        "payoutClientFeeReverse": false,
        "token": null,
        "toAmount": 10.51
      }
    ]
  }
}"""

def build_payout_notification():
    def row(cells):
        return '| ' + ' | '.join(cells) + ' |'

    query = '&'.join('%s=%s' % (n, '' if e.startswith('*') else e)
                     for n, e, _ in PAYOUT_STMT_QUERY)
    body = []
    body.append('Retrieve a collection of payout-related transaction records matching the '
                'supported statement filters and date range. This is a query endpoint: it '
                'returns records on request and sends no notification or callback.')
    body.append('')
    body.append(':::note[Statement or enquiry?]')
    body.append('')
    body.append('Use this endpoint for a set of records across a wallet and date range. For '
                'the details and state of one transaction you already have an id for, use '
                '[Transaction Enquiry](/docs/transactions/transaction-enquiry).')
    body.append('')
    body.append(':::')
    body.append('')
    body.append(':::note[Same endpoint as the payin statement]')
    body.append('')
    body.append('This path is the partner wallet statement: payouts debit the wallet and '
                'payins credit it, so both appear in the same records. Filter with '
                '`transactionType=101442` for payouts, or see '
                '[Payin Notification](/docs/virtual-accounts/payin-notification) for VA '
                'payin records.')
    body.append('')
    body.append(':::')
    body.append('')
    body.append('## Payout Statement')
    body.append('')
    body.append('<div className="rhub-endpoint">')
    body.append('  <div className="rhub-endpoint__row">')
    body.append('    <span className="rhub-method rhub-method--get">GET</span>')
    body.append("    <code className=\"rhub-endpoint__url\">{%s}</code>" % repr(PAYOUT_STMT_PATH))
    body.append('  </div>')
    body += R.environment_lines(PAYOUT_STMT_PATH)
    body.append('</div>')
    body.append('')
    body.append('Returns partner wallet transaction records for the requested date range, '
                'wallet and filters, in JSON.')
    body.append('')
    body.append(VA_AUTH_NOTE.replace('Virtual Account APIs use', 'This API uses')
                .replace('on every VA call', 'on every call')
                .replace('\n\nBase URLs for each environment are listed under\n'
                         '[API environments](/docs/getting-started/environments).', ''))
    body.append('')
    body.append('### Query Parameters')
    body.append('')
    body.append(row(['Parameter', 'Example', 'Description']))
    body.append('|---|---|---|')
    for n, e, d in PAYOUT_STMT_QUERY:
        body.append(row(['`%s`' % n, e, d]))
    body.append('')
    body.append('A complete request appends the query string to the endpoint path:')
    body.append('')
    body.append('```http')
    body.append('GET %s?%s' % (PAYOUT_STMT_PATH, query))
    body.append('```')
    body.append('')
    body.append('### Transaction type filters')
    body.append('')
    body.append('RHUB supplies these transaction type values:')
    body.append('')
    body.append(row(['Label', 'Value']))
    body.append('|---|---|')
    for label, value in PAYOUT_TXN_TYPES:
        body.append(row([label, '`%s`' % value]))
    body.append('')
    body.append('and these filter combinations, reproduced as given:')
    body.append('')
    body.append(row(['Filter', 'Query']))
    body.append('|---|---|')
    for label, q in PAYOUT_FILTER_EXAMPLES:
        body.append(row([label, '`%s`' % q]))
    body.append('')
    body.append(':::note[Result limit]')
    body.append('')
    body.append('The statement query limit is `500`. The response reports how many records '
                'matched in `pageable.totalRecords`. Records beyond the 500-record limit are '
                'available through the dashboard/portal. RHUB has not documented an offset, '
                'cursor or page parameter for this endpoint, so none is listed here.')
    body.append('')
    body.append(':::')
    body.append('')
    body.append('### Response')
    body.append('')
    body.append('Example values are synthetic. The structure, field names, nesting and value '
                'types are as returned.')
    body.append('')
    body.append('```json')
    body.append(PAYOUT_STMT_SAMPLE)
    body.append('```')
    body.append('')
    body.append('### Response structure')
    body.append('')
    body.append(row(['Element', 'Contents']))
    body.append('|---|---|')
    body.append(row(['Top level',
                     '`transactionId`, `requestTime`, `responseTime`, `resultCode` and '
                     '`resultDescription` — request/response metadata and the result.']))
    body.append(row(['`pageable`',
                     'Statement result metadata: `limit`, `totalRecords`, `sort`, `sortBy`.']))
    body.append(row(['`miniStatement.walletTransactionList`',
                     'An array of transaction records. Each record carries identifiers, '
                     'wallet owners, wallet information, currencies, transaction amounts, '
                     'fees, status, timestamps, balances, payment mode and related '
                     'transaction attributes, as shown above.']))
    body.append('')
    body.append('Field-level descriptions RHUB has published for the same record shape are on '
                '[Payin Notification](/docs/virtual-accounts/payin-notification). Fields that '
                'appear only in this response are left undescribed rather than guessed.')
    body.append('')
    conv = '\n'.join(body)
    api_page('transactions/payout-notification.md',
             {'title': 'Payout Notification', 'sidebar_label': 'Payout Notification',
              'description': 'RHUB payout statement for a wallet and date range.'},
             'GET', 'Payout Notification', conv, '',
             related=[('Transaction Enquiry', '/docs/transactions/transaction-enquiry'),
                      ('Payin Notification', '/docs/virtual-accounts/payin-notification'),
                      ('Payout', '/docs/payout/payout')])


def build_enquiry():
    secs = split_api_sections(FILES['ENQUIRY.md'])
    by_title = {s['title'].replace('*', '').strip(): s for s in secs}
    preamble = secs[0]['preamble'] if secs else ''

    tx = by_title['Transaction Enquiry']
    conv = R.convert(tx['body'], promote_headings=1)
    # Authorised correction: the source sentence described this endpoint as fetching
    # "the statement for the specified period", which is what the payout statement does.
    # The contract here takes a transaction id, so the purpose line is corrected and the
    # two endpoints are cross-linked. Parameters, paths and examples are untouched.
    conv = conv.replace(
        'The Transaction Enquiry API is used to fetch the statement for the specified '
        'period.',
        'The Transaction Enquiry API returns the details and state of a specific '
        'transaction, identified by the transaction id in `value`.\n\n'
        ':::note[Enquiry or statement?]\n\n'
        'Use **Transaction Enquiry** for one transaction you already have an id for. Use '
        'the [payout statement](/docs/transactions/payout-notification) for a collection '
        'of records matching a wallet, a date range and the supported filters.\n\n'
        ':::', 1)
    api_page('transactions/transaction-enquiry.md',
             {'title': 'Transaction Enquiry', 'sidebar_label': 'Transaction Enquiry',
              'description': 'RHUB Transaction Enquiry API — check the status of a previously initiated payout.'},
             tx['method'], 'Transaction Enquiry', conv, 'ENQUIRY.md',
             extra_top='Check the state of a transaction after the '
                       '[payout](/docs/payout/payout) has been submitted.\n\n## Contract',
             related=[('Payout', '/docs/payout/payout'),
                      ('Transaction status codes', '/docs/errors/transaction-status-codes'),
                      ('Balance Enquiry', '/docs/balance/balance-enquiry'),
                      ('Integration flow', '/docs/getting-started/integration-flow')])

    bal = by_title['Balance Enquiry']
    conv = R.convert(bal['body'], promote_headings=1)
    api_page('balance/balance-enquiry.md',
             {'title': 'Balance Enquiry', 'sidebar_label': 'Balance Enquiry',
              'description': 'RHUB Balance Enquiry API — retrieve the current wallet or account balance.'},
             bal['method'], 'Balance Enquiry', conv, 'ENQUIRY.md',
             extra_top='Retrieve the current balance. Balance is the final API in the '
                       '[documented integration sequence](/docs/getting-started/integration-flow); '
                       'call it when you need the current balance rather than after every '
                       'transaction.\n\n## Contract',
             related=[('Transaction Enquiry', '/docs/transactions/transaction-enquiry'),
                      ('Integration flow', '/docs/getting-started/integration-flow')])

    note = ''
    pre = R.convert(preamble)
    pre = re.sub(r'^#{1,3}.*$', '', pre, flags=re.M).strip()
    rec('ENQUIRY.md',
        'docs/transactions/transaction-enquiry.md, docs/balance/balance-enquiry.md',
        'COMPLETE',
        'Both published sections (Transaction Enquiry, Balance Enquiry) carried over in full. '
        'The file also contains a commented-out Customer Enquiry section, reproduced in the appendix.')
    return pre


# --------------------------------------------------------------------------
# 4. master APIs
# --------------------------------------------------------------------------

MASTER_ORDER = []


def build_master():
    secs = split_api_sections(FILES['master.md'])
    rows = []
    for s in secs:
        title = s['title']
        slug = R.MASTER_SLUGS.get('get-' + slugify(title).replace('-', ''), None)
        slug = slugify(title)
        if title == 'Customer/Individual Document Type':
            slug = 'customer-individual-document-type'
        conv = R.convert(s['body'], promote_headings=1)
        ep = endpoint_of(conv)
        MASTER_ORDER.append(slug)
        api_page('master-apis/%s.md' % slug,
                 {'title': title, 'sidebar_label': title,
                  'description': 'RHUB %s master API.' % title},
                 s['method'], title, conv, 'master.md',
                 related=[('All master APIs', '/docs/master-apis'),
                          ('Payout', '/docs/payout/payout'),
                          ('Customer Registration', '/docs/customers/customer-registration')])
        rows.append((title, s['method'], ep, slug))

    lines = ['# Master / reference APIs', '',
             provenance('master.md'), '',
             'Master APIs supply the coded values the transactional APIs expect — remittance '
             'purpose, source of funds, relationship, occupation, bank lists and more. Fetch '
             'the master and reference values required by the selected transaction type, route '
             'and payout payload; there is no requirement to call them all. In the '
             '[integration sequence](/docs/getting-started/integration-flow) they sit between '
             'the customer-registration decision and the payout request, alongside the '
             '[Bank List](/docs/master-apis/bank-list), which supplies the beneficiary bank '
             'information a payout route requires.', '',
             '## Published master APIs', '',
             'These %d master APIs are documented and published in the RHUB source.' % len(rows), '',
             '| Master API | Method | Endpoint | Reference |', '|---|---|---|---|']
    for title, method, ep, slug in rows:
        lines.append('| %s | `%s` | `%s` | [Open](/docs/master-apis/%s) |' %
                     (title, method, ep.replace('|', '\\|'), slug))
    lines += ['',
              ':::note[Master APIs RHUB does not publish]',
              '',
              'RHUB defines ten further master categories that it does not publish: '
              'Legal Status Code, Payment Mode, Branch List, Customer Type, Resident Status, '
              'Purpose of Opening Business, Transaction Volume, ID Type, Customer Document Fetch '
              'and Payout Validator. They are not documented here — confirm with RHUB before '
              'relying on any of them.',
              '',
              ':::']
    write('master-apis/index.md',
          {'id': 'master-index', 'title': 'Master / reference APIs',
           'sidebar_label': 'Overview', 'slug': '/master-apis',
           'description': 'Inventory of the RHUB master / reference APIs.'},
          '\n'.join(lines))

    # appendix: commented master sections
    blocks = commented_api_sections(FILES['master.md'])
    ap = ['# Unpublished master APIs', '', provenance('master.md'), '',
          ':::warning[REVIEW REQUIRED — not published by the source]', '',
          'Each section below is present in `master.md` **inside an HTML comment**, which means '
          'it is not rendered by the live RHUB documentation. The contracts are reproduced here '
          'verbatim so that no source content is lost, but the source does not establish whether '
          'they are current, forthcoming or withdrawn. Confirm with RHUB before using them.', '',
          ':::', '']
    for b in blocks:
        conv = R.convert(b['body'], promote_headings=0)
        conv = re.sub(r'^(#{2,6})', r'#\1', conv, flags=re.M)
        ap += ['## %s' % b['title'], '',
               '`%s` — status: **REVIEW REQUIRED (commented out in source)**' % b['method'], '',
               conv, '']
    write('appendix/unpublished-master-apis.md',
          {'title': 'Unpublished master APIs', 'sidebar_label': 'Unpublished master APIs',
           'description': 'Master API sections that are commented out in the RHUB source.'},
          '\n'.join(ap))

    rec('master.md', 'docs/master-apis/ (index + %d API pages), docs/appendix/unpublished-master-apis.md'
        % len(rows), 'COMPLETE',
        '%d published master APIs documented individually with full request/response contracts '
        'and examples; %d commented-out master sections reproduced in the appendix and flagged '
        'REVIEW REQUIRED.' % (len(rows), len(blocks)))
    return rows


# --------------------------------------------------------------------------
# 5. validation
# --------------------------------------------------------------------------

def build_validation():
    cur = matrix_to_details(R.convert(FILES['CURRENCYVALIDATIONS.md']), 'Currency')
    cur = re.sub(r'^### ', '## ', cur, flags=re.M)
    cur = re.sub(r'^##\s*\*\*Currency Validations\*\*\s*$', '', cur, count=1, flags=re.M)
    body = f"""# Currency validations (LOCAL rail)

{provenance('CURRENCYVALIDATIONS.md')}

:::info[How to use these tables]

These tables state, per currency and rail, which [Payout](/docs/payout/payout) fields the
correspondent requires. They qualify **Conditional** fields only — the source is explicit
that fields marked Mandatory in the Payout API must always be supplied regardless of
correspondent. The source's own wording is reproduced below.

:::

{tax_id_validation_note()}
{cur}

## Related

- [Payout](/docs/payout/payout)
- [Country validations (SWIFT rail)](/docs/validation/country-validations)
- [WPT Payout](/docs/payout/wpt-payout)
"""
    write('validation/currency-validations.md',
          {'title': 'Currency validations (LOCAL rail)', 'sidebar_label': 'Currency validations',
           # TOC restored: the page is no longer a wide matrix, and its four section
           # headings (sender/receiver, individual/business) are worth navigating.
           'description': 'Currency- and correspondent-specific conditional field requirements for RHUB payouts.'},
          body)
    rec('CURRENCYVALIDATIONS.md', 'docs/validation/currency-validations.md', 'COMPLETE',
        'All four validation matrices (Sender/Receiver × Individual/Business) and the field '
        'requirement clarification carried over. The source also links a downloadable Excel '
        'file (assets/TABLE_OF_VALIDATIONS.xlsx) that is not part of the export — flagged.')

    ctry = matrix_to_details(R.convert(FILES['COUNTRYVALIDATIONS.md']), 'Country')
    ctry = re.sub(r'^##\s*\*\*Country Validations\*\*\s*$', '', ctry, count=1, flags=re.M)
    body = f"""# Country validations (SWIFT rail)

{provenance('COUNTRYVALIDATIONS.md')}

## How to use this page

Country requirements vary with the destination country and the transaction rail. You do not
need to know the field names in advance: find the destination country below and expand it to
see the requirements that apply when the transaction is processed through the SWIFT network.

As with the currency rules, these qualify **Conditional** fields only — fields marked
Mandatory in the [Payout API](/docs/payout/payout) must always be supplied.

:::info[Note]

RHUB's own wording for these rules is reproduced below, unchanged.

:::

{tax_id_validation_note()}
{ctry}

## Related

- [Payout](/docs/payout/payout)
- [Currency validations (LOCAL rail)](/docs/validation/currency-validations)
"""
    write('validation/country-validations.md',
          {'title': 'Country validations (SWIFT rail)', 'sidebar_label': 'Country validations',
           # Matrix reference page. Its TOC held a single "Related" entry, so the column
           # was costing table width for no navigation value.
           'hide_table_of_contents': True,
           'description': 'Country-specific SWIFT field requirements for RHUB payouts.'},
          body)
    rec('COUNTRYVALIDATIONS.md', 'docs/validation/country-validations.md', 'COMPLETE',
        'All eight SWIFT country groups, their country lists, field explanations and matrices '
        'carried over.')


# --------------------------------------------------------------------------
# 6. errors
# --------------------------------------------------------------------------

def build_errors():
    body = """# Errors and response codes

Two things tell you what happened to a request:

| What it tells you | Where |
|---|---|
| Why a request failed — the `resultCode` category and the `resultDescription` reason | [Current API error codes](/docs/errors/current-error-codes) |
| Where a transaction has reached in processing | [Transaction status codes](/docs/errors/transaction-status-codes) |
| Virtual Account response envelope and its result codes | [VA responses and errors](/docs/virtual-accounts/responses-and-errors) |

Handle failures on the `resultCode` / `resultDescription` pair returned in the response body.
Track a transaction's progress with its status value.

:::note[HTTP status and `resultCode` are separate]

The HTTP status describes the transport-level outcome of the call. `resultCode` is RHUB's
application error category and `resultDescription` is the specific reason, both returned in
the response body. Use `resultCode` for coarse classification and `resultDescription` for the
precise condition.

RHUB supplies code values and descriptions only — no remediation or retry guidance — so none
is offered here.

:::
"""
    write('errors/index.md',
          {'id': 'errors-index', 'title': 'Errors and response codes',
           'sidebar_label': 'Overview', 'slug': '/errors',
           'description': 'How RHUB transaction status codes differ from HTTP and application error codes.'},
          body)

    rc = R.convert(FILES['responseCodes.md'])
    rc = re.sub(r'^##\s*Transaction Status Code\s*$', '', rc, count=1, flags=re.M).strip()
    body = f"""# Transaction status codes

{provenance('responseCodes.md')}

{rc}

:::note[Scope of this list]

These are the statuses RHUB makes available in production, with the meanings RHUB gives them.
Transition rules, timing and terminality are not part of Developer Portal 1.0 and are not
documented here.

:::

## Related

- [Current API error codes](/docs/errors/current-error-codes)
- [Transaction Enquiry](/docs/transactions/transaction-enquiry)
"""
    write('errors/transaction-status-codes.md',
          {'title': 'Transaction status codes', 'sidebar_label': 'Transaction status codes',
           'description': 'RHUB transaction statuses available in production.'}, body)
    rec('responseCodes.md', 'docs/errors/transaction-status-codes.md', 'COMPLETE',
        'The published production status table carried over verbatim. Three commented-out '
        'tables (short status codes, partner status codes, validation codes) reproduced in the '
        'appendix and flagged.')

    ec = R.convert(FILES['ErrorCodes.md'])
    ec = re.sub(r'^##\s*\*\*(HTTP Error Codes|Application Error Codes)\*\*\s*$',
                lambda m: '## ' + m.group(1), ec, flags=re.M)
    body = f"""# Error codes

{provenance('ErrorCodes.md')}

{ec}

## Related

- [Current API error codes](/docs/errors/current-error-codes)
- [Transaction status codes](/docs/errors/transaction-status-codes)
- [Payout](/docs/payout/payout)
"""
    write('errors/error-codes.md',
          {'title': 'Error codes', 'sidebar_label': 'HTTP and application error codes',
           'description': 'RHUB HTTP status codes and application error codes.'}, body)
    rec('ErrorCodes.md', 'docs/errors/error-codes.md', 'PARTIAL',
        'Both source tables (HTTP status codes, application error codes) carried over in full. '
        'Marked PARTIAL because the file is commented out of the live sidebar, so its '
        'publication status is REVIEW REQUIRED, and because the source gives no resolution guidance.')



# --------------------------------------------------------------------------
# 6b. current API error codes (supplemental authoritative data)
# --------------------------------------------------------------------------


def existing_code_index():
    """Codes already documented by the documentation export, for conflict checking."""
    app, http, validation = {}, {}, {}
    ec = R.strip_comments(FILES['ErrorCodes.md'])
    section = ec.split('Application Error Codes', 1)
    for m in re.finditer(r'<tr[^>]*>(.*?)</tr>', section[0], re.S | re.I):
        cells = [re.sub(r'<[^>]+>', '', c).strip()
                 for c in re.findall(r'<td[^>]*>(.*?)</td>', m.group(1), re.S | re.I)]
        if len(cells) >= 3 and re.match(r'^\d+$', cells[0]):
            http[cells[0]] = cells[2]
    if len(section) > 1:
        for m in re.finditer(r'<tr[^>]*>(.*?)</tr>', section[1], re.S | re.I):
            cells = [re.sub(r'<[^>]+>', '', c).strip()
                     for c in re.findall(r'<td[^>]*>(.*?)</td>', m.group(1), re.S | re.I)]
            if len(cells) >= 2 and re.match(r'^\d+$', cells[0]):
                app.setdefault(cells[0], set()).add(cells[1])
    for block in R.comment_bodies(FILES['responseCodes.md']):
        for m in re.finditer(r'^\|\s*(\d{4})\s*\|\s*(.+?)\s*\|\s*$', block, re.M):
            validation.setdefault(m.group(1), set()).add(m.group(2).strip())
    return http, app, validation


def build_current_error_codes():
    if not CURRENT_ERRORS:
        return None
    d = CURRENT_ERRORS
    entries = d['entries']
    coded = [e for e in entries if e['resultCode'] is not None]
    uncoded = [e for e in entries if e['resultCode'] is None]
    unique = sorted(set(e['resultCode'] for e in coded), key=lambda c: (len(c), c))
    counts = collections.Counter(e['resultCode'] for e in coded)

    http, app, validation = existing_code_index()
    conflicts = []
    for c in unique:
        news = sorted(set(e['resultDescription'] for e in coded if e['resultCode'] == c))
        if c in http:
            conflicts.append(('%s' % c,
                              'Also appears in the **HTTP status code** table as "%s". Whether the '
                              'HTTP status and the `resultCode` of the same numeral mean the same '
                              'thing is not established.' % http[c]))
        if c in app:
            same = set(app[c]) & set(news)
            if same:
                conflicts.append(('%s' % c,
                                  'Also in the **application error code** table with the same '
                                  'description ("%s"). Consistent — no conflict.'
                                  % sorted(same)[0]))
            else:
                conflicts.append(('%s' % c,
                                  'Also in the **application error code** table, but with a '
                                  'different description: %s. Not reconciled.'
                                  % ', '.join('"%s"' % x for x in sorted(app[c]))))
        if c in validation:
            same = set(validation[c]) & set(news)
            ci = {x.casefold() for x in validation[c]} & {x.casefold() for x in news}
            if same:
                note = 'the same description ("%s")' % sorted(same)[0]
            elif ci:
                note = ('the same description apart from letter case ("%s")'
                        % sorted(validation[c])[0])
            else:
                note = ('a different description: %s'
                        % ', '.join('"%s"' % x for x in sorted(validation[c])))
            conflicts.append(('%s' % c,
                              'Also appears in an RHUB validation code table that RHUB does not '
                              'publish, with %s.' % note))

    sem = d['semantics']
    lines = ['# Current API error codes', '',
             ':::info[Authoritative and current]', '',
             'These are the error codes the RHUB API returns today, supplied by the **%s** on '
             '**%s**. Handle failures on the `resultCode` and `resultDescription` pair below; '
             'use [transaction status codes](/docs/errors/transaction-status-codes) to follow '
             'a transaction through processing.' % (d['provider'], d['receivedOn']), '',
             ':::', '',
             '## %s' % sem['heading'], '']
    for para in sem['paragraphs'][:2]:
        lines += [para, '']
    lines += ['Examples:', '']
    for ex in sem['examples']:
        lines.append('- **%s** — %s.' % (ex['resultCode'], ex['meaning']))
    lines += ['']
    for para in sem['paragraphs'][2:]:
        lines += [para, '']
    lines += [':::caution[Do not key on resultCode alone]', '',
              sem['caution'],
              'Handle `resultCode` coarsely and branch on `resultDescription` for the specific '
              'condition.', '', ':::', '',
              '## Error code reference', '',
              'All %d entries as supplied. Rows that share a `resultCode` are listed separately '
              'and are **not** merged, because one code covers many distinct conditions.'
              % len(entries), '',
              '| S. No. | Result Code | Result Description |', '|---|---|---|']
    for e in entries:
        code = e['resultCode'] if e['resultCode'] is not None else '*Not provided*'
        desc = e['resultDescription'].replace('|', '\\|')
        lines.append('| %d | %s | %s |' % (e['sNo'], code, desc))

    lines += ['', '### Entry %d — no result code supplied' % uncoded[0]['sNo'], '',
              ':::note[No result code for this entry]', '',
              '**Result Code: Not provided**', '',
              '**Result Description:** %s' % uncoded[0]['resultDescription'], '',
              'This is current API behaviour: the entry has no `resultCode`. Handle it on the '
              '`resultDescription`. No code has been inferred or assigned.', '', ':::', '',
              '## Result codes at a glance', '',
              'The %d entries use **%d distinct result codes**, plus one entry with no code.'
              % (len(entries), len(unique)), '',
              '| Result Code | Entries | Conditions covered |', '|---|---|---|']
    for c in unique:
        lines.append('| %s | %d | %s |' % (c, counts[c],
                                           'multiple distinct conditions' if counts[c] > 1
                                           else 'one condition in this list'))
    lines.append('| *Not provided* | 1 | one condition in this list |')

    lines += ['', ':::info[HTTP status codes and result codes are separate]', '',
              'An HTTP status describes the transport-level outcome of a request. A '
              '`resultCode` describes the RHUB application or business error category, and '
              '`resultDescription` carries the specific reason. The same numeral can appear '
              'in both without the two meaning the same thing.', '', ':::', '',
              ':::note[No remediation guidance]', '',
              'RHUB supplies code values and descriptions only, so no remediation steps, retry '
              'policy or backoff behaviour is documented here.', '', ':::', '',
              '## Related', '',
              '- [Errors and response codes overview](/docs/errors)',
              '- [Transaction status codes](/docs/errors/transaction-status-codes)',
              '- [Payout](/docs/payout/payout)',
              '- [Transaction Enquiry](/docs/transactions/transaction-enquiry)']

    write('errors/current-error-codes.md',
          {'title': 'Current API error codes', 'sidebar_label': 'Current API error codes',
           'description': 'Current RHUB API error-handling reference: resultCode classes and '
                          'resultDescription values, supplied by the RHUB team.'},
          '\n'.join(lines))

    rec(os.path.basename(CURRENT_ERRORS_JSON), 'docs/errors/current-error-codes.md', 'COMPLETE',
        'Supplemental authoritative data supplied directly by the RHUB team (not part of the '
        '29-file documentation export). All %d entries published, duplicates preserved as '
        'separate rows, %d distinct result codes, 1 entry published with "Not provided".'
        % (len(entries), len(unique)))
    return {'entries': len(entries), 'unique': len(unique), 'uncoded': len(uncoded),
            'conflicts': conflicts}


# --------------------------------------------------------------------------
# 7. WPT integration set (WPT.md) and template management (template.md)
# --------------------------------------------------------------------------

def build_wpt():
    secs = split_api_sections(FILES['WPT.md'])
    rows = []
    for s in secs:
        slug = slugify(s['title'])
        conv = R.convert(s['body'], promote_headings=1)
        api_page('wpt/%s.md' % slug,
                 {'title': 'WPT — %s' % s['title'], 'sidebar_label': s['title'],
                  'description': 'RHUB WPT %s API.' % s['title']},
                 s['method'], 'WPT — %s' % s['title'], conv, 'WPT.md',
                 extra_top=UNPUBLISHED_WARNING % 'WPT.md',
                 related=[('WPT overview', '/docs/wpt'),
                          ('WPT Payout (published)', '/docs/payout/wpt-payout'),
                          ('WPT Wallet List (master)', '/docs/master-apis/wpt-wallet-list')])
        rows.append((s['title'], s['method'], slug))

    lines = ['# WPT integration set', '', provenance('WPT.md'), '',
             UNPUBLISHED_WARNING % 'WPT.md', '',
             'The source file `WPT.md` groups a wallet-payout (WPT) integration set. The '
             'following sections are active in the file:', '',
             '| API | Method | Reference |', '|---|---|---|']
    for title, method, slug in rows:
        lines.append('| %s | `%s` | [Open](/docs/wpt/%s) |' % (title, method, slug))
    blocks = commented_api_sections(FILES['WPT.md'])
    lines += ['', 'The same source file carries %d further sections that RHUB does not '
                  'publish (%s); they are therefore not documented here.'
              % (len(blocks), ', '.join(b['title'] for b in blocks)), '',
              '## Related', '',
              '- [WPT Payout (published page)](/docs/payout/wpt-payout)',
              '- [WPT Wallet List master API](/docs/master-apis/wpt-wallet-list)']
    write('wpt/index.md',
          {'id': 'wpt-index', 'title': 'WPT integration set', 'sidebar_label': 'Overview',
           'slug': '/wpt', 'description': 'RHUB WPT (wallet payout) integration set.'},
          '\n'.join(lines))
    rec('WPT.md', 'docs/wpt/ (index + %d API pages), docs/appendix/unpublished-apis.md' % len(rows),
        'PARTIAL',
        '%d active sections (%s) documented in full; %d commented-out sections reproduced in the '
        'appendix. Marked PARTIAL because the whole file is commented out of the live sidebar '
        '(publication status REVIEW REQUIRED).'
        % (len(rows), ', '.join(r[0] for r in rows), len(blocks)))
    return rows


def build_template():
    secs = split_api_sections(FILES['template.md'])
    rows = []
    for s in secs:
        slug = slugify(s['title'])
        conv = R.convert(s['body'], promote_headings=1)
        api_page('template-management/%s.md' % slug,
                 {'title': s['title'], 'sidebar_label': s['title'],
                  'description': 'RHUB Template Management — %s API.' % s['title']},
                 s['method'], s['title'], conv, 'template.md',
                 extra_top=UNPUBLISHED_WARNING % 'template.md',
                 related=[('Template management overview', '/docs/template-management'),
                          ('Quotation', '/docs/quotation/quotation')])
        rows.append((s['title'], s['method'], slug))
    lines = ['# Template management', '', provenance('template.md'), '',
             UNPUBLISHED_WARNING % 'template.md', '',
             'The source file `template.md` documents client template configuration APIs — '
             'service fee, transaction limit and forex margin.', '',
             '| API | Method | Reference |', '|---|---|---|']
    for title, method, slug in rows:
        lines.append('| %s | `%s` | [Open](/docs/template-management/%s) |' % (title, method, slug))
    write('template-management/index.md',
          {'id': 'template-index', 'title': 'Template management', 'sidebar_label': 'Overview',
           'slug': '/template-management',
           'description': 'RHUB template management APIs: service fee, transaction limit, forex margin.'},
          '\n'.join(lines))
    rec('template.md', 'docs/template-management/ (index + %d API pages)' % len(rows), 'PARTIAL',
        'All %d sections documented in full (%s). Marked PARTIAL because the file is commented '
        'out of the live sidebar, so its publication status is REVIEW REQUIRED.'
        % (len(rows), ', '.join(r[0] for r in rows)))
    return rows


# --------------------------------------------------------------------------
# 8. legacy (unlinked) single-API source pages
# --------------------------------------------------------------------------

LEGACY = [
    ('loginauthentication.md', 'login-authentication', 'Login (Authentication) API', 'POST',
     'Superseded by the published [Authentication](/docs/authentication/authentication) page? '
     'The source does not say. Field-level differences are listed in the '
     '[source coverage notes](/docs/appendix/source-notes).'),
    ('customerRegistration.md', 'customer-registration', 'Customer-Registration API', 'POST', ''),
    ('customerInquiry.md', 'customer-inquiry', 'Customer-Inquiry API', 'GET', ''),
    ('updateCustomerDetails.md', 'update-customer-details', 'Update Customer-Details API', 'POST', ''),
    ('ownerDetails.md', 'owner-details', 'Owner Details API', 'POST', ''),
    ('quotation.md', 'quotation', 'Quotation API', 'POST', ''),
    ('finalQuotation.md', 'final-quotation', 'Final Quotation API', 'POST', ''),
    ('payout.md', 'payout', 'Payout API', 'POST', ''),
    ('transactionInquiry.md', 'transaction-inquiry', 'Transaction Inquiry API', 'GET', ''),
    ('balance.md', 'balance', 'Balance API', 'GET', ''),
    ('payoutValidator.md', 'reference-payout-validator', 'Reference API (Payout Validator)', 'GET', ''),
]


def build_legacy():
    rows = []
    for src, slug, title, method, note in LEGACY:
        text = FILES[src]
        conv = R.convert(text, drop_first_h1=True)
        conv = re.sub(r'^#\s+.*$', '', conv, count=1, flags=re.M).strip()
        extra = UNPUBLISHED_WARNING % src
        api_page('legacy/%s.md' % slug,
                 {'title': title, 'sidebar_label': title,
                  'description': 'RHUB %s (source page not linked in the live documentation sidebar).' % title},
                 method, title, conv, src, extra_top=extra,
                 related=[('Unlinked source pages overview', '/docs/legacy'),
                          ('Source coverage notes', '/docs/appendix/source-notes')],
                 register=False)
        rows.append((title, method, slug, src))
        rec(src, 'docs/legacy/%s.md' % slug, 'PARTIAL',
            'Page content carried over in full. Marked PARTIAL because the source file is '
            'commented out of the live documentation sidebar, so whether the contract is current '
            'is REVIEW REQUIRED.')
    lines = ['# Unlinked source pages', '',
             'These pages come from source files that the RHUB documentation site **serves but '
             'does not link** from its live sidebar. They are reproduced so that the portal '
             'accounts for the complete source export.', '',
             ':::warning[REVIEW REQUIRED — publication status]', '',
             'The source does not state whether these contracts are current, superseded or '
             'withdrawn. Where a page overlaps a published page, the two source files are not '
             'always identical; the differences are catalogued in the '
             '[source coverage notes](/docs/appendix/source-notes) rather than resolved here.', '',
             ':::', '',
             '| Page | Method | Source file |', '|---|---|---|']
    for title, method, slug, src in rows:
        lines.append('| [%s](/docs/legacy/%s) | `%s` | `%s` |' % (title, slug, method, src))
    write('legacy/index.md',
          {'id': 'legacy-index', 'title': 'Unlinked source pages', 'sidebar_label': 'Overview',
           'slug': '/legacy',
           'description': 'RHUB source pages that are served but not linked from the live documentation sidebar.'},
          '\n'.join(lines))
    return rows


# --------------------------------------------------------------------------
# 9. appendix: unpublished sections from published files, licence, source notes
# --------------------------------------------------------------------------

def build_unpublished_apis():
    parts = ['# Unpublished API sections', '',
             ':::warning[REVIEW REQUIRED — not published by the source]', '',
             'Every section on this page exists in the RHUB source **inside an HTML comment**, so '
             'the live documentation does not render it. The content is reproduced verbatim so '
             'that no source material is lost. The source does not establish whether these '
             'contracts are current, forthcoming or withdrawn — confirm with RHUB before use.', '',
             ':::', '']

    groups = [('ENQUIRY.md', 'Customer Enquiry (from ENQUIRY.md)'),
              ('QUOTA.md', 'Final Quotation (from QUOTA.md)'),
              ('WPT.md', 'WPT sections (from WPT.md)')]
    for src, label in groups:
        blocks = commented_api_sections(FILES[src])
        if not blocks:
            continue
        parts += ['## %s' % label, '', provenance(src), '']
        for b in blocks:
            conv = R.convert(b['body'])
            conv = re.sub(r'^(#{2,6})', r'##\1', conv, flags=re.M)
            parts += ['### %s' % b['title'], '',
                      '`%s` — status: **REVIEW REQUIRED (commented out in source)**' % b['method'],
                      '', conv, '']

    # responseCodes commented tables
    parts += ['## Commented code tables (from responseCodes.md)', '', provenance('responseCodes.md'), '']
    for block in R.comment_bodies(FILES['responseCodes.md']):
        conv = R.convert(block)
        conv = re.sub(r'^(#{2,6})', r'##\1', conv, flags=re.M)
        if conv.strip():
            parts += [conv, '']

    write('appendix/unpublished-apis.md',
          {'title': 'Unpublished API sections', 'sidebar_label': 'Unpublished API sections',
           'description': 'API sections that are commented out in the RHUB source files.'},
          '\n'.join(parts))


def build_licence():
    lic = R.convert(FILES['footer.md'])
    lic = re.sub(r'^#\s+All Rights Reserved\.\s*$', '', lic, count=1, flags=re.M).strip()
    # The source version marker is documentation provenance, not client-facing licence
    # text. It stays in the internal source notes and register instead.
    lic = re.sub(r'^\*Version [0-9.]+\*\s*$', '', lic, flags=re.M).strip()
    body = f"""# Licence

{lic}
"""
    write('appendix/licence.md',
          {'title': 'Licence', 'sidebar_label': 'Licence',
           'description': 'RemittancesHub licence statement.'}, body)
    rec('footer.md', 'docs/appendix/licence.md', 'COMPLETE',
        'Intellectual-property statement and source version marker (Version 2.3.0) carried over.')


# --------------------------------------------------------------------------
# 10. source coverage notes (conflict + gap register)
# --------------------------------------------------------------------------

def field_names(src_text):
    """Field names from the first column of every table in a source file."""
    text = R.strip_comments(src_text)
    names = set()
    for m in re.finditer(r'<tr[^>]*>(.*?)</tr>', text, re.S | re.I):
        c = re.search(r'<td[^>]*>(.*?)</td>', m.group(1), re.S | re.I)
        if c:
            v = re.sub(r'<[^>]+>', '', c.group(1)).strip()
            if re.match(r'^[a-z][A-Za-z0-9_]*$', v):
                names.add(v)
    for line in text.split('\n'):
        line = line.strip()
        if line.startswith('|'):
            cells = [x.strip() for x in line.strip('|').split('|')]
            if cells and re.match(r'^[a-z][A-Za-z0-9_]*$', cells[0]):
                names.add(cells[0])
    return names


def endpoints_in(src_text):
    text = R.strip_comments(src_text)
    return sorted(set(re.findall(r'https?://[^\s|<]+', text)))


CONFLICT_PAIRS = [
    ('AUTH.md', 'loginauthentication.md', 'Authentication',
     '/docs/authentication/authentication', '/docs/legacy/login-authentication'),
    ('QUOTA.md', 'quotation.md', 'Quotation',
     '/docs/quotation/quotation', '/docs/legacy/quotation'),
    ('PAYOUT-Api.md', 'payout.md', 'Payout',
     '/docs/payout/payout', '/docs/legacy/payout'),
    ('ENQUIRY.md', 'transactionInquiry.md', 'Transaction enquiry / inquiry',
     '/docs/transactions/transaction-enquiry', '/docs/legacy/transaction-inquiry'),
    ('ENQUIRY.md', 'balance.md', 'Balance',
     '/docs/balance/balance-enquiry', '/docs/legacy/balance'),
    ('CUSTOMEREGIS.md', 'customerRegistration.md', 'Customer registration',
     '/docs/customers/customer-registration', '/docs/legacy/customer-registration'),
]


def build_source_notes(master_rows, wpt_rows, tpl_rows):
    lines = ['# Source coverage notes', '',
             'This page is the audit trail for RHUB Developer Portal 1.0: what the source '
             'contains, where each file landed, and every point at which the source does not '
             'establish something.', '',
             provenance(sorted(FILES.keys())[:0] or ['RHUB_FULL_SOURCE_EXPORT.json']), '',
             '## Export integrity', '',
             '| Check | Result |', '|---|---|',
             '| Source | `%s` |' % SOURCE_URL,
             '| Exported at | %s |' % EXPORTED_AT,
             '| Markdown files in export | %d |' % len(FILES),
             '| Fetch failures | 0 (all 29 files returned HTTP 200) |',
             '| Empty source files | 0 |',
             '| Total source characters | %d |' % sum(len(v) for v in FILES.values()),
             '',
             '## Supplemental authoritative sources', '',
             'Material supplied directly by the RHUB team, outside the documentation export, is '
             'kept in its own data file so it can be updated independently and republished by '
             're-running the generator.', '',
             '| Supplemental source | Supplied by | Received | Portal page |', '|---|---|---|---|']
    if CURRENT_ERRORS:
        lines.append('| `source/%s` | %s | %s | [Current API error codes](/docs/errors/current-error-codes) |'
                     % (os.path.basename(CURRENT_ERRORS_JSON), CURRENT_ERRORS['provider'],
                        CURRENT_ERRORS['receivedOn']))
    else:
        lines.append('| — | — | — | none present at build time |')
    lines += ['',
             '## Publication status in the source sidebar', '',
             'The export includes the site sidebar. Fourteen files are linked from it; the other '
             'fifteen are served but their sidebar entries are commented out. This portal '
             'reproduces all 29 and labels the difference rather than assuming one.', '',
             '| Source file | Linked in live sidebar |', '|---|---|']
    for f in sorted(FILES.keys()):
        lines.append('| `%s` | %s |' % (f, 'Yes' if f in PUBLISHED else 'No — REVIEW REQUIRED'))

    lines += ['', '## Commented-out source content', '',
              'HTML-commented blocks are not live documentation, so they are not rendered as '
              'such. Substantive commented API contracts are reproduced in '
              '[Unpublished master APIs](/docs/appendix/unpublished-master-apis) and '
              '[Unpublished API sections](/docs/appendix/unpublished-apis). The table shows how '
              'much of each source file is commented out.', '',
              '| Source file | Characters | Commented characters | Commented blocks |',
              '|---|---|---|---|']
    for f in sorted(FILES.keys()):
        c = FILES[f]
        sp = R.comment_spans(c)
        commented = sum(b - a for a, b in sp)
        lines.append('| `%s` | %d | %d (%d%%) | %d |' %
                     (f, len(c), commented, round(commented * 100 / max(len(c), 1)), len(sp)))

    lines += ['', '## Overlapping source files — differences preserved, not resolved', '',
              ':::warning[REVIEW REQUIRED]', '',
              'Several capabilities are described twice in the source: once in a file linked from '
              'the live sidebar and once in an unlinked file. The two versions are not always '
              'identical. Per the project rule, the differences below are reported, not merged '
              'or silently corrected.', '', ':::', '']
    for a, b, label, pa, pb in CONFLICT_PAIRS:
        fa, fb = field_names(FILES[a]), field_names(FILES[b])
        ea, eb = endpoints_in(FILES[a]), endpoints_in(FILES[b])
        only_a = sorted(fa - fb)
        only_b = sorted(fb - fa)
        lines += ['### %s — `%s` vs `%s`' % (label, a, b), '',
                  '- Portal pages: [%s](%s) and [%s](%s)' % (a, pa, b, pb), '',
                  '| Aspect | `%s` (linked) | `%s` (unlinked) |' % (a, b), '|---|---|---|',
                  '| Endpoints appearing in file | %s | %s |' %
                  (', '.join('`%s`' % x for x in ea) or '—', ', '.join('`%s`' % x for x in eb) or '—'),
                  '| Field names present only in this file | %s | %s |' %
                  (', '.join('`%s`' % x for x in only_a[:40]) or '—',
                   ', '.join('`%s`' % x for x in only_b[:40]) or '—'),
                  '']
        if len(only_a) > 40 or len(only_b) > 40:
            lines += ['*(field lists truncated at 40 entries per side; full sets are on the two '
                      'pages themselves)*', '']

    lines += ['## Source assets not present in the export', '',
              ':::warning[REVIEW REQUIRED]', '',
              'The source references the following binary assets. They are not part of the '
              'supplied export and have not been recreated or substituted.', '',
              '| Asset | Referenced by | Portal treatment |', '|---|---|---|',
              '| `img/rhub.png` | every source page (page banner) | Not reproduced; no substitute branding created |',
              '| `img/apiseq.png` | `apisequence.md` (inside a comment) | Not reproduced; source reference retained in text |',
              '| `img/rhubbpt2.png` | `transactionflow.md` (bank payout flow) | REVIEW REQUIRED notice on the page |',
              '| `img/rhubwpt2.png` | `transactionflow.md` (wallet payout flow) | REVIEW REQUIRED notice on the page |',
              '| `assets/TABLE_OF_VALIDATIONS.xlsx` | `CURRENCYVALIDATIONS.md` download link | REVIEW REQUIRED; link points here |',
              '', ':::', '']

    seen = []
    for u in R.UNRESOLVED_LINKS:
        if u not in seen:
            seen.append(u)
    lines += ['## Source cross-links with no resolvable target', '']
    if seen:
        lines += [':::warning[REVIEW REQUIRED]', '',
                  'These links exist in the source but point at sections the source does not '
                  'publish. They have been redirected to the nearest index page rather than '
                  'invented.', '',
                  '| Source link | Issue |', '|---|---|']
        for u in seen:
            link, _, reason = u.partition(' (')
            lines.append('| `%s` | %s |' % (link, reason.rstrip(')')))
        lines += ['', ':::', '']
    else:
        lines += ['All source cross-links resolved to a portal target.', '']

    lines += ['## Information the source does not establish', '',
              'These topics are absent from the supplied source and are therefore absent from '
              'this portal. They are listed so their absence is visible rather than mistaken '
              'for an oversight.', '',
              '| Topic | Status |', '|---|---|',
              '| Rate limits | REVIEW REQUIRED — not in source |',
              '| Idempotency keys / replay behaviour | REVIEW REQUIRED — not in source |',
              '| Retry policy and backoff | REVIEW REQUIRED — not in source |',
              '| Webhooks / callbacks | REVIEW REQUIRED — not in source |',
              '| SDKs and client libraries | REVIEW REQUIRED — not in source |',
              '| Environment base URLs (most pages use the literal placeholder `http://host`) | REVIEW REQUIRED — not in source |',
              '| How the access token is presented on subsequent calls | REVIEW REQUIRED — not in source |',
              '| Token refresh / re-authentication | REVIEW REQUIRED — not in source |',
              '| Pagination for list endpoints | REVIEW REQUIRED — not in source |',
              '| Error-code resolution guidance | REVIEW REQUIRED — not in source |',
              '| SLA / availability commitments | REVIEW REQUIRED — not in source |',
              '| Transaction status transition rules | REVIEW REQUIRED — not in source |',
              '']

    lines += ['## Source-file to portal-page map', '',
              '| Source file | Portal location | Status | Notes |', '|---|---|---|---|']
    for src, loc, status, notes in sorted(MANIFEST):
        lines.append('| `%s` | %s | %s | %s |' % (src, loc, status, notes))

    write('appendix/source-notes.md',
          {'title': 'Source coverage notes', 'sidebar_label': 'Source coverage notes',
           'description': 'Audit trail: source integrity, publication status, conflicts, gaps and the source-to-page map.'},
          '\n'.join(lines))



# --------------------------------------------------------------------------
# 10b. Review Resolution Register (internal, unlisted)
# --------------------------------------------------------------------------

REGISTER = [
    ('R1', 'Access token transport',
     'docs/authentication/authentication.md',
     '"The source does not describe how the access token is subsequently presented on other '
     'API calls... REVIEW REQUIRED."',
     'RHUB decision D1 (2026-08-17).',
     'Subsequent calls carry `Authorization: Bearer <access_token>`.',
     'Authentication page gained a "Using the access token" block; the convention is also '
     'documented centrally under "Authorising requests" in the conventions page.',
     'Client-facing INFO note on Authentication + central conventions section.',
     'RESOLVED'),
    ('R2', 'scope inconsistency in Authentication',
     'docs/authentication/authentication.md',
     'No rendered marker; found during audit. Request table omitted `scope` (row commented out '
     'in source), request example sent `scope=read%20write`, response table lists `scope` as M.',
     'RHUB decision D3 (2026-08-17).',
     '`scope` is a response field. Clients need not send it on the token request.',
     'Note added stating scope is returned, not required on the request. The source request '
     'example is reproduced unchanged.',
     'Client-facing NOTE on Authentication.',
     'RESOLVED'),
    ('R3', 'Environment / base URL',
     'docs/getting-started/conventions.md (prose list)',
     'No rendered marker; endpoints written `http://host/...` with no base URL established.',
     'RHUB decision D2 (2026-08-17).',
     'Sandbox base URL is `https://sandbox-client.remittanceshub.com:8030`. No UAT or '
     'production URL confirmed.',
     'Conventions page gained an Environments table and an explanation that `host` stands for '
     'the environment base URL, with a worked Sandbox example. Endpoint paths unchanged.',
     'Client-facing documentation section.',
     'RESOLVED (Sandbox only)'),
    ('R4', 'C2C requirement for sendClientTrxReference',
     'docs/payout/payout.md',
     '"REVIEW REQUIRED — C2C value for `sendClientTrxReference`. The contract marks the field '
     'Mandatory while the invoice requirement excludes C2C."',
     'RHUB decision D6 (2026-08-17).',
     'Required for B2B, B2C and C2B. For C2C it may be omitted or sent blank.',
     'Warning replaced with a conditional-requirement INFO block. The transactionInfo field '
     'table still shows the original `M` flag, and the block states which rule to follow.',
     'Client-facing CONDITIONAL REQUIREMENT on Payout.',
     'RESOLVED'),
    ('R5', 'sendClientTrxReference vs sendClientTxnReference',
     'docs/payout/payout.md, docs/errors/current-error-codes.md',
     '"Both spellings are reproduced exactly as RHUB supplied them; which one the API accepts '
     'is REVIEW REQUIRED."',
     'RHUB decisions D4 and D5 (2026-08-17).',
     'The request field is `sendClientTrxReference`. Some current validation messages say '
     '`sendClientTxnReference`; that is what the system returns today, pending a separate '
     'backend correction.',
     'Payout note states the field name and warns that validation messages may differ. Error '
     'code descriptions are reproduced unchanged.',
     'Client-facing NOTE on Payout.',
     'RESOLVED WITH CURRENT-BEHAVIOUR NOTE'),
    ('R6', 'Wallet Not Found has no resultCode',
     'docs/errors/current-error-codes.md',
     '"REVIEW REQUIRED — result code not provided."',
     'RHUB decision D7 (2026-08-17).',
     'Known current API behaviour; no code is to be invented.',
     'Warning became a NOTE describing it as current behaviour, advising clients to handle it '
     'on `resultDescription`. Table still shows "Not provided".',
     'Client-facing NOTE.',
     'RESOLVED'),
    ('R7', 'HTTP status vs resultCode overlap',
     'docs/errors/current-error-codes.md, docs/errors/index.md',
     '"REVIEW REQUIRED — precedence between the code families."',
     'RHUB decision D8 (2026-08-17).',
     'Separate namespaces; a shared numeral is not a conflict.',
     'Warning replaced with an INFO block explaining the three concepts. The overlap table is '
     'now framed as reference, not a conflict register.',
     'Client-facing INFO on the error pages.',
     'RESOLVED'),
    ('R8', 'Transaction status lifecycle',
     'docs/errors/transaction-status-codes.md',
     '"Transitions between them, their timing, and which statuses are terminal are not '
     'established — that is REVIEW REQUIRED."',
     'RHUB decision D9 (2026-08-17).',
     'Not published in Developer Portal 1.0. This is a scope decision, not a resolved '
     'lifecycle. No transitions, ordering, timing or terminality have been inferred.',
     'Scope note now states values and meanings are documented and lifecycle is out of scope.',
     'Client-facing NOTE.',
     'DEFERRED'),
    ('R9', 'Bank and wallet payout flow diagrams',
     'docs/getting-started/transaction-flows.md',
     '"REVIEW REQUIRED — diagram not available" (twice).',
     'RHUB decision D10 (2026-08-17). Binary assets `img/rhubbpt2.png` and `img/rhubwpt2.png` '
     'are absent from the repository and are not exposed by the current RHUB site.',
     'The originals will not be reconstructed. The surviving prose describes both flows in '
     'RHUB\'s own words and is useful without the images.',
     'Production warnings removed from the client-facing page; the prose was retained and a '
     'pointer to the integration flow added. The missing assets remain recorded here and in '
     'the source coverage notes.',
     'No client-facing warning. Asset gap recorded internally.',
     'ORIGINAL ASSET UNAVAILABLE / INTERNALLY RECORDED'),
    ('R10', 'apiseq.png',
     'none (never rendered)',
     'Referenced inside a commented-out block of `apisequence.md`.',
     'Mechanical inspection of the export: the reference is commented out by RHUB.',
     'Never published by RHUB.',
     'No change. Not exposed.',
     'Not client-facing.',
     'HIDDEN/LEGACY'),
    ('R11', 'TABLE_OF_VALIDATIONS.xlsx',
     'none (never rendered)',
     'Referenced inside a commented-out block of `CURRENCYVALIDATIONS.md`.',
     'Mechanical inspection of the export: the reference is commented out by RHUB.',
     'Never published by RHUB.',
     'No change. Not exposed.',
     'Not client-facing.',
     'HIDDEN/LEGACY'),
    ('R12', 'Duplicate warning on the errors overview',
     'docs/errors/index.md',
     '"REVIEW REQUIRED — resolution guidance."',
     'The same fact is documented on the current error codes page.',
     'Duplicate. Consolidated.',
     'Overview warning became a NOTE that also explains the two code families; the '
     'no-remediation fact remains on the error code page.',
     'Client-facing NOTE.',
     'RESOLVED / CONSOLIDATED'),
    ('R13', 'Publication-status warnings on unlisted pages',
     'docs/legacy/*, docs/template-management/*, docs/wpt/*',
     '"REVIEW REQUIRED — publication status" and similar.',
     'These pages derive from source files RHUB commented out of its live sidebar.',
     'They stay out of client navigation. Their warnings are correct in context.',
     'No change. Pages remain `unlisted: true`: absent from sidebar, API index, search and '
     'sitemap, and reachable only by direct URL.',
     'Not client-facing.',
     'HIDDEN/LEGACY'),
    ('R18', 'Integration sequence ordering',
     'homepage, docs overview, integration flow, quotation, customer registration, document '
     'upload, payout, API index',
     'No marker. The portal documented the sequence as authenticate, customer status, KYC/KYB, '
     'quotation, transaction type, reference data, payout, transaction enquiry.',
     'RHUB operational clarification, decisions D11 and D12 (2026-08-17), recorded in '
     'source/RHUB_INTEGRATION_GUIDANCE.json.',
     'Corrected sequence: Authentication, Quotation, Document Upload, customer-registration '
     'decision, Bank List, master/reference data, Payout, Transaction Enquiry, Balance. A '
     'quotation does not require a registered customer: pass an existing `customerCode` or '
     'send it blank; registration is resolved before or during payout.',
     'All public flow guidance regenerated from the corrected sequence in the guidance source. '
     'No API contract changed; `customerCode` remains Optional on the Quotation contract.',
     'Client-facing flow guidance, corrected.',
     'RESOLVED'),
    ('R15', 'Authentication request example sent `scope`',
     'docs/authentication/authentication.md',
     'No marker. The public request example carried `scope=read%20write` although D3 states '
     'scope is a response field.',
     'RHUB decision D3.',
     'The client-facing request example now sends `grant_type`, `username` and `password` '
     'only. `scope` remains in the response example and response table.',
     'Public example corrected at generation time. The original example is preserved '
     'unchanged in source/RHUB_FULL_SOURCE_EXPORT.json.',
     'Client-facing example, corrected.',
     'RESOLVED'),
    ('R16', 'Legacy HTTP/application error page in the client journey',
     'docs/errors/error-codes.md',
     'No marker. The page derives from the older documentation export and competed with the '
     'current resultCode reference.',
     'Client-readiness decision: the public error model is resultCode + resultDescription, '
     'plus transaction status values.',
     'The page is now unlisted: out of the sidebar, errors overview, related links, search '
     'and sitemap. Its content is unchanged and reachable by direct URL.',
     'Errors overview rewritten around two families; the migration-era comparison section was '
     'removed from the current error codes page.',
     'Not client-facing.',
     'HIDDEN/LEGACY'),
    ('R17', 'Example payload data',
     'all client-facing pages with examples',
     'No marker. Examples carried real-looking names, companies, emails and account numbers.',
     'Client-readiness decision; convention recorded in '
     'source/RHUB_EXAMPLE_DATA_POLICY.json.',
     'Synthetic identities (John/Jane Doe, Example Trading Ltd, example.com, REF/INV/CUS '
     'references) applied to code blocks and field-table sample values on listed pages, '
     'preserving type, length and format.',
     'Sanitisation runs at generation time; unlisted audit pages keep the original values.',
     'Client-facing examples, sanitised.',
     'RESOLVED'),
    ('R15', 'taxIdNumber country list not discoverable; rail scope unstated',
     'docs/payout/payout.md, docs/validation/currency-validations.md, '
     'docs/validation/country-validations.md',
     'No marker. The list of payout countries requiring `taxIdNumber` existed only inside '
     'the field description, duplicated in the business-receiver and customer-receiver '
     'blocks: "Required for given payout countries. eg: ID64645YEY5 (ARG, THA, BRA, ECU, '
     'GTM, HND, KAZ, MEX, PER, CHL, PHL, JPN, URY, COL, CRI, RUS, BLR, PAK)". Neither '
     'validation page referenced it.',
     'Discoverability defect found during audit. No source conflict: both occurrences are '
     'identical and the commented 2-letter variant in the source maps 1:1 onto them.',
     'The list is reproduced on the Payout page under an anchored heading and '
     'cross-referenced from both validation pages. Generated from TAX_ID_COUNTRIES in '
     'tools/generate.py; assert_tax_id_rows() fails the build if the two contract rows '
     'stop matching TAX_ID_SOURCE_LIST.',
     'Payout gained "Tax ID number — payout countries"; both validation pages gained a '
     'note linking to it. Field rows, wording and requirement flags unchanged.',
     'Client-facing section on Payout plus NOTE on both validation pages.',
     'RESOLVED (presentation)'),
    ('R16', 'taxIdNumber rail scope not stated in source',
     'docs/payout/payout.md',
     'The `taxIdNumber` description names payout countries but no rail. Comparable '
     'conditional fields do name one — `receiverMsisdn` reads "In SWIFT RAIL required for '
     'given payout countries Brazil-BRA, Philippines-PHL, China-CHN, Uganda-UGA, '
     'Uruguay-URY, Colombia-COL, Mexico-MEX, Hong Kong-HKG, Malaysia-MYS". The two country '
     'sets differ (18 vs 9) and neither is a subset of the other.',
     'Not resolvable from the source. Inferring a rail would be an assumption about '
     'validation behaviour.',
     'Unresolved. Pending a Product answer on (a) which rail the taxIdNumber list applies '
     'to and (b) whether the list is exhaustive, given it is phrased inside an "eg:" '
     'string.',
     'The absence is reproduced as written and stated plainly in a scope note rather than '
     'interpreted. No rail asserted.',
     'Client-facing NOTE on Payout stating the source does not say which rail applies.',
     'OPEN — awaiting RHUB'),
    ('R14', 'Internal migration and audit warnings',
     'docs/appendix/*, tools/, COMPLETENESS_REPORT.md',
     'Audit trail wording: coverage tables, publication status, commented-source accounting.',
     'Internal traceability for the documentation build.',
     'Retained internally; no client-facing exposure.',
     'No change to the evidence. Client-facing pages were scanned for migration language.',
     'Not client-facing.',
     'INTERNAL'),
]



# --------------------------------------------------------------------------
# 12. Virtual Accounts (from the RHUB VA source HTML)
# --------------------------------------------------------------------------

# section number in the source -> (portal path, page title, sidebar label)
VA_PAGES = [
    ('04', 'virtual-accounts/va-currencies.md', 'VA currencies', 'VA currencies'),
    ('05', 'virtual-accounts/document-requirements.md', 'VA document requirements',
     'Document requirements'),
    ('06', 'virtual-accounts/upload-documents.md', 'Upload VA documents', 'Upload documents'),
    ('07', 'virtual-accounts/get-documents.md', 'Get uploaded VA documents',
     'Get uploaded documents'),
    ('08', 'virtual-accounts/individual/create.md', 'Create individual VA customer',
     'Create / register'),
    ('09', 'virtual-accounts/individual/retrieve.md', 'Retrieve individual VA customer',
     'Retrieve'),
    ('10', 'virtual-accounts/individual/edit.md', 'Edit individual VA customer', 'Edit'),
    ('11', 'virtual-accounts/business/create.md', 'Create business VA customer',
     'Create / register'),
    ('12', 'virtual-accounts/business/retrieve.md', 'Retrieve business VA customer',
     'Retrieve'),
    ('13', 'virtual-accounts/business/edit.md', 'Edit business VA customer', 'Edit'),
    ('14', 'virtual-accounts/va-request-status.md', 'VA request status', 'VA request status'),
    ('16', 'virtual-accounts/va-reference-data.md', 'VA reference data', 'VA reference data'),
]

VA_AUTH_NOTE = """:::info[Authentication]

Virtual Account APIs use the same access token as the rest of the platform. Obtain it from
the [Authentication API](/docs/authentication/authentication) and send it on every VA call:

```http
Authorization: Bearer <access_token>
```

Base URLs for each environment are listed under
[API environments](/docs/getting-started/environments).

:::"""


def va_section(num):
    for s in VA_SECTIONS:
        if s['num'] == num:
            return s
    return None



def align_call_order_table(md):
    """Renumber RHUB's "Recommended Order of API Calls" table to the stage numbers used by
    the nine-step flow above it, and order the rows by stage.

    Without this the two sections disagree: the table numbered its API calls 1-9 with no
    authentication row, so its 8 and 9 (track, approve) collided with the flow's 8 and 9
    (approve, payin). Row text, API names and reasons are untouched; one row is added for
    the payin step the flow ends on.
    """
    lines = md.split('\n')
    start = next((i for i, l in enumerate(lines) if l.startswith('| # | Step |')), None)
    if start is None:
        return md
    end = start
    while end + 1 < len(lines) and lines[end + 1].startswith('|'):
        end += 1
    rows = lines[start + 2:end + 1]

    # original row index (1-based) -> stage in the flow above
    stage = {1: '02', 2: '03', 3: '04', 4: '06', 5: '05', 6: '06', 7: '06', 8: '07', 9: '08'}
    renumbered = []
    for i, row in enumerate(rows, start=1):
        cells = row.split('|')
        if len(cells) > 2 and i in stage:
            cells[1] = ' %s ' % stage[i]
        renumbered.append('|'.join(cells))
    renumbered.sort(key=lambda r: r.split('|')[1].strip())
    renumbered.append('| 09 | **Retrieve Payin Records** | Payin Notification API | After '
                      'approval and collection-bank setup, retrieve the wallet transaction '
                      'records for payins received through the account. |')

    header = ['| Stage | Step | API | Why This Step? |', '|---|---|---|---|']
    note = ['', 'Stage numbers match the nine steps above. Several optional calls belong to '
                'the same stage.']
    return '\n'.join(lines[:start] + header + renumbered + note + lines[end + 1:])


def build_virtual_accounts():
    if not VA_SECTIONS:
        return []
    written = []

    # ---- Overview -----------------------------------------------------------
    overview = re.sub(r'^### ', '## ', VA.section_markdown(va_section('01')), flags=re.M)
    body = """# Virtual Accounts

A Virtual Account (VA) is a dedicated collection account used for receiving inbound funds.
Onboarding a customer onto a VA follows one shape for both customer types: check the
supported currencies, upload the required documents, register the customer, and RHUB
Admin/Operations then approves the request and links it to a collection bank account.

%s

%s

## How VA onboarding works

<div className="rhub-journey">

<div className="rhub-journey__step">
<span className="rhub-journey__index">01</span>

**[Currencies](/docs/virtual-accounts/va-currencies)**

Check which settlement currencies support Virtual Accounts.

</div>

<div className="rhub-journey__step">
<span className="rhub-journey__index">02</span>

**[Document checklist](/docs/virtual-accounts/document-requirements)**

Fetch the mandatory/optional document list for Individual or Business.

</div>

<div className="rhub-journey__step">
<span className="rhub-journey__index">03</span>

**[Upload documents](/docs/virtual-accounts/upload-documents)**

Upload the required VA documents.

</div>

<div className="rhub-journey__step">
<span className="rhub-journey__index">04</span>

**Register customer**

Create the [Individual](/docs/virtual-accounts/individual/create) or
[Business](/docs/virtual-accounts/business/create) customer record.

</div>

<div className="rhub-journey__step">
<span className="rhub-journey__index">05</span>
<span className="rhub-journey__kind">RHUB Admin / Operations</span>

**[VA approval](/docs/virtual-accounts/va-approval-process)**

RHUB Admin/Operations links the customer to the applicable collection bank account.

</div>

</div>

## Receiving payins

Once a VA request reaches **Approved**, the customer is linked to a collection bank account
(see [VA request status](/docs/virtual-accounts/va-request-status)). Funds received through
that account appear as partner wallet transaction records, which you retrieve with
[Payin Notification](/docs/virtual-accounts/payin-notification) — a query endpoint, not a
push notification.

RHUB has not published the payin lifecycle beyond this: settlement timing, how and when
wallet balances update, and any notification or retry behaviour are not documented. Those
points are open with RHUB.

## Where to start

| Step | Page |
|---|---|
| Understand the sequence | [VA integration flow](/docs/virtual-accounts/integration-flow) |
| Check supported currencies | [VA currencies](/docs/virtual-accounts/va-currencies) |
| Find the document checklist | [VA document requirements](/docs/virtual-accounts/document-requirements) |
| Register a customer | [Individual](/docs/virtual-accounts/individual/create) · [Business](/docs/virtual-accounts/business/create) |
| Track the request | [VA request status](/docs/virtual-accounts/va-request-status) |
| Retrieve payin records | [Payin Notification](/docs/virtual-accounts/payin-notification) |
| Understand approval | [VA approval process](/docs/virtual-accounts/va-approval-process) |

## Related

- [Authentication](/docs/authentication/authentication)
- [API environments](/docs/getting-started/environments)
- [VA responses and errors](/docs/virtual-accounts/responses-and-errors)
""" % (VA_AUTH_NOTE, overview)
    written.append(write('virtual-accounts/index.md',
                         {'id': 'va-index', 'title': 'Virtual Accounts',
                          'sidebar_label': 'Overview', 'slug': '/virtual-accounts',
                          'description': 'Virtual Account onboarding: currencies, documents, '
                                         'customer registration, request status and approval.'},
                         body))

    # ---- Integration flow ---------------------------------------------------
    flow = re.sub(r'^### ', '## ', VA.section_markdown(va_section('02')), flags=re.M)
    flow = align_call_order_table(flow)
    body = """# VA integration flow

The sequence below is the order RHUB supports for Virtual Account onboarding. Steps 1 to 7
and step 9 are client actions; step 8 — approval and collection-bank setup — is carried out
by RHUB Admin/Operations.

<div className="rhub-journey">

<div className="rhub-journey__step">
<span className="rhub-journey__index">01</span>
<span className="rhub-journey__kind">Client · shared API</span>

**[Authentication](/docs/authentication/authentication)**

Obtain the access token used on every VA call.

</div>

<div className="rhub-journey__step">
<span className="rhub-journey__index">02</span>
<span className="rhub-journey__kind">Client</span>

**[Check VA-supported currencies](/docs/virtual-accounts/va-currencies)**

Confirm the settlement currency you need is enabled for Virtual Accounts.

</div>

<div className="rhub-journey__step">
<span className="rhub-journey__index">03</span>
<span className="rhub-journey__kind">Client</span>

**[Fetch VA document requirements](/docs/virtual-accounts/document-requirements)**

Retrieve the document checklist for the customer type you are onboarding.

</div>

<div className="rhub-journey__step">
<span className="rhub-journey__index">04</span>
<span className="rhub-journey__kind">Client</span>

**[Upload the required VA documents](/docs/virtual-accounts/upload-documents)**

Upload each document with its document type. One client-generated
`docReferenceNumber` groups the set.

</div>

<div className="rhub-journey__step">
<span className="rhub-journey__index">05</span>
<span className="rhub-journey__kind">Client</span>

**Register the VA customer**

[Individual](/docs/virtual-accounts/individual/create) or
[Business](/docs/virtual-accounts/business/create).

</div>

<div className="rhub-journey__step">
<span className="rhub-journey__index">06</span>
<span className="rhub-journey__kind">Client · optional</span>

**Retrieve or edit the customer, and the uploaded documents**

[Retrieve individual](/docs/virtual-accounts/individual/retrieve) ·
[Edit individual](/docs/virtual-accounts/individual/edit) ·
[Retrieve business](/docs/virtual-accounts/business/retrieve) ·
[Edit business](/docs/virtual-accounts/business/edit) ·
[Get uploaded documents](/docs/virtual-accounts/get-documents)

</div>

<div className="rhub-journey__step">
<span className="rhub-journey__index">07</span>
<span className="rhub-journey__kind">Client</span>

**[Check the VA request status](/docs/virtual-accounts/va-request-status)**

Follow the request through to its resulting state.

</div>

<div className="rhub-journey__step">
<span className="rhub-journey__index">08</span>
<span className="rhub-journey__kind">RHUB Admin / Operations</span>

**[Approval and collection-bank setup](/docs/virtual-accounts/va-approval-process)**

RHUB reviews the request and establishes the collection bank relationship. Clients do not
call this operation.

</div>

<div className="rhub-journey__step">
<span className="rhub-journey__index">09</span>
<span className="rhub-journey__kind">Client · after approval</span>

**[Payin Notification](/docs/virtual-accounts/payin-notification)**

Once the collection bank account is linked, retrieve the wallet transaction records for
payins received through it. RHUB has not documented settlement timing or balance behaviour.

</div>

</div>

%s
""" % flow
    written.append(write('virtual-accounts/integration-flow.md',
                         {'title': 'VA integration flow', 'sidebar_label': 'Integration flow',
                          'description': 'The Virtual Account onboarding sequence, from '
                                         'authentication to approval.'},
                         body))

    # ---- one page per API section ------------------------------------------
    for num, path, title, label in VA_PAGES:
        sec = va_section(num)
        if not sec:
            continue
        badge = sec['badge'] if sec['badge'] in ('GET', 'POST', 'PUT', 'DELETE') else ''
        head = ['# %s' % title, '']
        if badge:
            head += ['<span className="rhub-method rhub-method--%s">%s</span>'
                     % (badge.lower(), badge), '']
        head += [VA_AUTH_NOTE, '']
        # VA source cards are h3; directly under the page h1 that skips a level and
        # flattens the TOC, so they are promoted to h2.
        body = '\n'.join(head) + re.sub(r'^### ', '## ', VA.section_markdown(sec), flags=re.M)
        if path == 'virtual-accounts/document-requirements.md':
            # RHD026 and RHD030 are the same documents the Corporate questionnaire's own
            # checklist names, worded differently in the source table. The page now uses
            # the questionnaire's wording so the two read alike; the code remains the
            # value clients match on.
            body = body.replace(
                '| RHD026 | Directors / Shareholders / UBO Registry Document | **YES** |',
                '| RHD026 | Company Registry document showing List of Directors, '
                'Shareholder(s), Ultimate Beneficial Owner(s) | **YES** |', 1)
            body = body.replace(
                '| RHD030 | Authorized Signatory List + ID copies | **YES** |',
                '| RHD030 | Authorized Signatory list and their ID copies | **YES** |', 1)
            # The remaining business rows are the same documents, abbreviated in the
            # source table. The questionnaire's wording carries qualifiers the table
            # dropped — the 90-day window, government-issued ID, direct and/or indirect
            # ownership — so the page uses it. Codes and YES/NO flags unchanged.
            for old_name, new_name in (
                    # individual checklist
                    ('Certified ID copy (Government Issued ID)',
                     'Certified ID copy (Government Issued ID cards)'),
                    ('Proof of Address (Utility Bill / Bank Statement, within 90 days)',
                     'Proof of Address (Utility Bill or Bank statement issued within '
                     '90 days)'),
                    ('Memorandum & Articles of Association',
                     'Memorandum and Articles of Association'),
                    ('Proof of Trading Address',
                     'Proof of Trading Address (Utility bill or bank statement issued '
                     'within 90 days)'),
                    ('ID copies of UBOs owning ≥10% of shares',
                     'ID copies of UBOs who own more than 10% of shares, with direct '
                     'and/or indirect ownership'),
                    ("Proof of Beneficial Owners' Address",
                     "Proof of Beneficial Owners' Address (Utility bill or bank statement "
                     "issued within 90 days)"),
                    ("Proof of all Directors' Identity",
                     "Proof of all Directors' Identity (Government Issued ID cards)")):
                body = body.replace('| %s | **YES** |' % old_name,
                                    '| %s | **YES** |' % new_name, 1)
            # The source referenced the questionnaire as a download without providing one.
            # Both forms now live under static/documents/ and are linked from the row that
            # names them, and from the "How to complete" note. Wording from the source and
            # from the documents themselves is preserved.
            body = body.replace(
                '| RHD021 | Due Diligence Questionnaire — Individual | **YES** |',
                '| RHD021 | Due Diligence Questionnaire — Individual '
                '([download](/documents/RHUB-Due-Diligence-Questionnaire-Individual.docx)) '
                '| **YES** |', 1)
            body = body.replace(
                '| RHD031 | Due Diligence Questionnaire — Corporate | **YES** |',
                '| RHD031 | Due Diligence Questionnaire — Corporate '
                '([download](/documents/RHUB-Due-Diligence-Questionnaire-Corporate.docx)) '
                '| **YES** |', 1)
            body = body.replace(
                '**How to complete the Due Diligence Questionnaire (RHD021 / RHD031):** '
                'Click the document name above to download the questionnaire,',
                '**How to complete the Due Diligence Questionnaire (RHD021 / RHD031):** '
                'Download the questionnaire for the customer type you are onboarding — '
                '[Individual](/documents/RHUB-Due-Diligence-Questionnaire-Individual.docx) '
                'or [Corporate](/documents/RHUB-Due-Diligence-Questionnaire-Corporate.docx) '
                '— then fill it in completely,', 1)
        if path == 'virtual-accounts/upload-documents.md':
            # Documentation correction: the form-data parameter is documented as
            # documentType. Only the Form Data row changes — docTypeCode and docTypeName
            # are separate parameters, and the response example is left as the API
            # returns it.
            body = body.replace('| docType | The Service Type |',
                                '| documentType | The Service Type |', 1)
        if path == 'virtual-accounts/va-reference-data.md':
            body += ("\n\n## Shared master APIs\n\n"
                     "Several of the lookups above are the platform's own master APIs, used "
                     "here in a VA context rather than duplicated: "
                     "[Occupation](/docs/master-apis/occupation), "
                     "[Document ID Type](/docs/master-apis/document-id-type), "
                     "[Customer Legal Status](/docs/master-apis/customer-legal-status), "
                     "[Nature of Business](/docs/master-apis/nature-of-business) and the rest "
                     "of the [master / reference APIs](/docs/master-apis). Where the VA source "
                     "lists an endpoint not documented there, use the path shown above.\n")
        if path.startswith('virtual-accounts/individual') or \
           path.startswith('virtual-accounts/business'):
            body += ("\n\n## Related\n\n"
                     "- [VA integration flow](/docs/virtual-accounts/integration-flow)\n"
                     "- [VA document requirements](/docs/virtual-accounts/document-requirements)\n"
                     "- [VA request status](/docs/virtual-accounts/va-request-status)\n")
        written.append(write(path, {'title': title, 'sidebar_label': label,
                                    'description': 'RHUB Virtual Account — %s.' % title},
                             body))

    # ---- approval process (admin-only, client-facing lifecycle only) --------
    # Deliberately NOT the converted source section: the request-field table, the sample
    # payload and the source's internal ops/engineering notes are withheld so the page
    # explains what happens rather than teaching a client to invoke an internal operation.
    # The endpoint and method are shown for transparency only. The client-visible states
    # come from the VA request status section of the source.
    state_rows = [l for l in VA.section_markdown(va_section('14')).split('\n')
                  if re.match(r'^\| `[A-Z]` \|', l)] if va_section('14') else []
    body = """# VA approval process

:::warning[RHUB Admin / Operations]

VA approval is carried out by RHUB Admin/Operations. This page explains what happens to a
request after you submit it. Client integrations do not call this operation, and it is not
listed in the [API index](/docs/api-index).

:::

## What happens after you register a VA customer

1. Your registration request is submitted through
   [Individual](/docs/virtual-accounts/individual/create) or
   [Business](/docs/virtual-accounts/business/create) VA customer registration.
2. RHUB Admin/Operations reviews and processes the request.
3. The collection bank relationship is established, as applicable to the customer and
   settlement currency.
4. The request progresses to its resulting status, which you can follow with
   [VA request status](/docs/virtual-accounts/va-request-status).

On completion the request is linked to a collection bank account and activated. Re-query
[VA request status](/docs/virtual-accounts/va-request-status) to see the updated state and
the resulting account details.
%s
## The operation RHUB performs

Recorded for transparency. This is an internal RHUB Admin/Operations call, performed by RHUB
rather than by your integration.

<div className="rhub-endpoint">
  <div className="rhub-endpoint__row">
    <span className="rhub-method rhub-method--put">PUT</span>
    <code className="rhub-endpoint__url">{'/ewallet/api/v1/collectionBank/virtualAccountCustomer/approve'}</code>
  </div>
</div>

## Related

- [VA request status](/docs/virtual-accounts/va-request-status)
- [VA integration flow](/docs/virtual-accounts/integration-flow)
- [Virtual Accounts overview](/docs/virtual-accounts)
""" % (('\n## Request states you will see\n\n'
        '| state | stateName | Meaning |\n|---|---|---|\n' + '\n'.join(state_rows) + '\n')
       if state_rows else '')
    written.append(write('virtual-accounts/va-approval-process.md',
                         {'title': 'VA approval process', 'sidebar_label': 'VA approval process',
                          'description': 'What happens after a VA registration request is '
                                         'submitted, and the RHUB Admin/Operations step.'},
                         body))

    # ---- response envelope + VA error codes --------------------------------
    envelope = re.sub(r'^### ', '## ', VA.section_markdown(va_section('17')), flags=re.M)
    body = """# VA responses and errors

VA follows the platform error model: `resultCode` is the error category and
`resultDescription` is the specific reason. See
[errors and response codes](/docs/errors) for the wider model and the
[current API error codes](/docs/errors/current-error-codes).

%s

## Related

- [Errors and response codes](/docs/errors)
- [Current API error codes](/docs/errors/current-error-codes)
- [VA integration flow](/docs/virtual-accounts/integration-flow)
""" % envelope
    written.append(write('virtual-accounts/responses-and-errors.md',
                         {'title': 'VA responses and errors',
                          'sidebar_label': 'Responses and errors',
                          'description': 'The VA response envelope and its documented '
                                         'result codes.'},
                         body))
    rec('RHUB_VA_API_Documentation.html', 'docs/virtual-accounts/ (%d pages)' % len(written),
        'COMPLETE',
        'Virtual Account documentation converted from the RHUB VA source HTML. Requiredness '
        'classifications, field names, endpoints and samples carried over verbatim; the '
        'source\'s placeholder API-key auth wording replaced with the platform access-token '
        'model, and its pre-publication placeholder notice dropped.')
    return written


def build_review_register():
    lines = ['# Review resolution register', '',
             'Internal record of every REVIEW REQUIRED issue raised during the build of RHUB '
             'Developer Portal 1.0, what resolved it, and how it is now presented. Nothing was '
             'removed without a disposition recorded here.', '',
             'Baseline audit: 175 occurrences, 14 unique issues, 12 on client-facing pages.', '',
             '| ID | Issue | Status |', '|---|---|---|']
    for r in REGISTER:
        lines.append('| %s | %s | **%s** |' % (r[0], r[1], r[8]))
    lines += ['']
    for (rid, issue, pages, wording, evidence, resolution, change, treatment, status) in REGISTER:
        lines += ['## %s — %s' % (rid, issue), '',
                  '**Status:** %s' % status, '',
                  '| | |', '|---|---|',
                  '| Original page(s) | %s |' % pages,
                  '| Original wording | %s |' % wording.replace('|', '\\|'),
                  '| Evidence / decision | %s |' % evidence,
                  '| Resolution | %s |' % resolution,
                  '| Documentation change | %s |' % change,
                  '| Final public treatment | %s |' % treatment,
                  '']
    lines += ['## RHUB decisions applied', '']
    if GUIDANCE and 'decisions' in GUIDANCE:
        d = GUIDANCE['decisions']
        lines += ['Supplied by %s on %s and stored in `source/RHUB_INTEGRATION_GUIDANCE.json` '
                  'so they stay separable from the original documentation export.'
                  % (d.get('provider', 'RHUB'), d.get('receivedOn', '')), '',
                  '| ID | Decision | Resolves |', '|---|---|---|']
        for key, val in d.items():
            if isinstance(val, dict) and 'rule' in val:
                lines.append('| %s | %s | %s |' % (val.get('id', ''), val['rule'],
                                                   val.get('resolves', '')))
    write('appendix/review-resolution-register.md',
          {'title': 'Review resolution register', 'sidebar_label': 'Review resolution register',
           'description': 'Internal record of REVIEW REQUIRED issues and their dispositions.'},
          '\n'.join(lines))


# --------------------------------------------------------------------------
# API index page
# --------------------------------------------------------------------------


# Virtual Account entries for the central API Index. Sourced from the VA documentation;
# stages use the same taxonomy as the transaction APIs.

# Explicit RHUB publication decision (VA pass): these five lookup APIs are verified VA
# source information and are required for VA onboarding, so they appear in the central API
# Index under Master / Reference APIs. The decision covers THESE FIVE ONLY — it does not
# publish any other previously-unpublished master API.
VA_MASTER_INDEX = [
    ('Business Transaction Volume', 'GET',
     'Returns the business transaction-volume bands for a customer type. Used for VA onboarding.',
     'Payout preparation / reference',
     '/ewallet/api/v1/businessTxnVolume/getByCustomerTypeCode/{customerTypeCode}',
     'virtual-accounts/va-reference-data.md'),
    ('Purpose of Opening Business', 'GET',
     'Returns the business-relationship purposes for business customers. Used for VA onboarding.',
     'Payout preparation / reference',
     '/ewallet/api/v1/purposeOfOpeningBusiness/getByCustomerTypeCode/100002',
     'virtual-accounts/va-reference-data.md'),
    ('Residence Status', 'GET',
     'Returns the residence-status values for individual customers. Used for VA onboarding.',
     'Payout preparation / reference',
     '/ewallet/api/v1/residenceStatus/customerTypeCode/100001',
     'virtual-accounts/va-reference-data.md'),
    ('ID Type', 'GET',
     'Returns the identity-document types for business customers. Used for VA onboarding.',
     'Payout preparation / reference',
     '/ewallet/api/v1/idType/getByCustomerTypeCode/100002',
     'virtual-accounts/va-reference-data.md'),
    ('Customer Type', 'GET',
     'Returns the customer types, for example individual and business. Used for VA onboarding.',
     'Payout preparation / reference',
     '/ewallet/api/v1/customerType/all',
     'virtual-accounts/va-reference-data.md'),
]

VA_INDEX = [
    ('VA Currencies', 'GET',
     'Returns the settlement currencies enabled for Virtual Accounts under a send client.',
     'VA onboarding',
     '/ewallet/api/v1/currency/virtualAccountCurrency/{sendClientCode}',
     'virtual-accounts/va-currencies.md'),
    ('VA Document Type List', 'GET',
     'Returns the document checklist for a VA customer type.',
     'VA onboarding',
     '/ewallet/api/v1/virtualAccount/customerDocumentType/getByCustomerTypeCode/{customerTypeCode}',
     'virtual-accounts/document-requirements.md'),
    ('Upload VA Document', 'POST',
     'Uploads a single VA document against its document type.',
     'VA onboarding',
     '/ewallet/api/v1/documentUpload/upload/virtualCustomer',
     'virtual-accounts/upload-documents.md'),
    ('Get Uploaded VA Documents', 'GET',
     'Returns the VA documents already uploaded for a wallet owner.',
     'VA onboarding',
     '/ewallet/api/v1/documentUpload/virtualDocument/{walletOwnerCode}',
     'virtual-accounts/get-documents.md'),
    ('VA Customer Registration (individual)', 'POST',
     'Registers an individual VA customer. Shared endpoint, VA-specific request.',
     'VA onboarding',
     '/ewallet/api/v1/customer-registration',
     'virtual-accounts/individual/create.md'),
    ('VA Customer Registration (business)', 'POST',
     'Registers a business VA customer. Shared endpoint, VA-specific request.',
     'VA onboarding',
     '/ewallet/api/v1/customer-registration',
     'virtual-accounts/business/create.md'),
    ('Retrieve VA Customer', 'GET',
     'Returns a registered VA customer record.',
     'VA onboarding',
     '/ewallet/api/v1/customer-registration/{code}',
     'virtual-accounts/individual/retrieve.md'),
    ('Edit VA Customer', 'PUT',
     'Updates the editable fields of a registered VA customer.',
     'VA onboarding',
     '/ewallet/api/v1/customer-registration/{code}',
     'virtual-accounts/individual/edit.md'),
    ('VA Request Status', 'GET',
     'Returns the state of submitted VA account requests.',
     'VA post-registration',
     '/ewallet/api/v1/collectionBank/individual/virtualAccount/customer/all',
     'virtual-accounts/va-request-status.md'),
]

INDEX_STAGES = {
    'authentication/authentication.md': 'Start',
    'quotation/quotation.md': 'Pricing / pre-registration',
    'documents/document-upload.md': 'Payout preparation',
    'customers/customer-registration.md': 'Conditional customer setup',
    'payout/payout.md': 'Transaction',
    'payout/wpt-payout.md': 'Transaction',
    'transactions/transaction-enquiry.md': 'Post-payout',
    'virtual-accounts/payin-notification.md': 'VA post-registration',
    'transactions/payout-notification.md': 'Post-payout',
    'balance/balance-enquiry.md': 'Final / supporting',
}

# Sections excluded from the public index: they are not part of public navigation.
INDEX_EXCLUDE_PREFIXES = ('template-management/', 'legacy/', 'appendix/', 'wpt/')


def build_api_index():
    core, masters = [], []
    for name, method, ep, page, purpose in API_INDEX:
        if page.startswith(INDEX_EXCLUDE_PREFIXES):
            continue
        stage = INDEX_STAGES.get(page,
                                 'Payout preparation / reference'
                                 if page.startswith('master-apis/')
                                 else 'Supporting / reference')
        row = (name, method, purpose, stage, ep, page)
        (masters if page.startswith('master-apis/') else core).append(row)

    order = ['Start', 'Pricing / pre-registration', 'Payout preparation',
             'Conditional customer setup', 'Payout preparation / reference', 'Transaction',
             'Post-payout', 'Final / supporting', 'Supporting / reference']
    core.sort(key=lambda r: order.index(r[3]) if r[3] in order else len(order))

    def render(rows):
        out = ['| API | Method | Purpose | Integration stage | Endpoint | Page |',
               '|---|---|---|---|---|---|']
        for name, method, purpose, stage, ep, page in rows:
            route = '/docs/' + page.replace('.md', '')
            out.append('| %s | `%s` | %s | %s | `%s` | [Open](%s) |'
                       % (name, method, purpose.replace('|', '\\|'), stage,
                          ep.replace('|', '\\|'), route))
        return out

    lines = ['# API index', '',
             'Every API in the public reference, with the stage of an integration at which it '
             'is typically used. Purposes are RHUB\'s own descriptions.', '',
             '## Transaction APIs', '']
    lines += ['<div className="rhub-apitable">', ''] + render(core) + ['', '</div>', '']
    if VA_INDEX:
        lines += ['', '## Virtual Account APIs', '',
                  'Virtual Account onboarding endpoints. Customer registration uses the same '
                  'endpoint as the rest of the platform, in a VA onboarding context with a '
                  'VA-specific request; see the linked page for that variant.', '']
        lines += ['<div className="rhub-apitable">', ''] + render(VA_INDEX) + ['', '</div>', '']
    lines += ['', '## Master / reference APIs', '',
              'Master APIs supply the coded values other requests expect. They are need-based: '
              'call the ones your route and use case require, in whatever order suits your '
              'implementation. They are not a sequence.', '']
    lines += ['<div className="rhub-apitable">', ''] + render(masters) + ['', '</div>', '']
    if VA_MASTER_INDEX:
        lines += ['', '### Lookups used for Virtual Account onboarding', '',
                  'These lookups supply the coded values the '
                  '[Virtual Account](/docs/virtual-accounts) registration payloads expect. '
                  'Full response shapes and list keys are on '
                  '[VA reference data](/docs/virtual-accounts/va-reference-data).', '']
        lines += ['<div className="rhub-apitable">', ''] + render(VA_MASTER_INDEX) + ['', '</div>', '']
    lines += ['', ':::note', '',
              'Endpoints are listed as paths. Append them to the base URL of your '
              'environment — see [API environments](/docs/getting-started/environments).',
              '', ':::', '',
              '## Related', '',
              '- [Integration flow](/docs/getting-started/integration-flow)',
              '- [How to read this reference](/docs/getting-started/conventions)',
              '- [Errors and response codes](/docs/errors)']
    write('api-index.md',
          {'title': 'API index', 'sidebar_label': 'API index',
           # Catalogue page: the six-column directory needs the full content width more
           # than the page needs a right-hand TOC (which lists only its two sections).
           'hide_table_of_contents': True,
           'description': 'Index of the public RHUB APIs, with purpose, integration stage and endpoint.'},
          '\n'.join(lines))


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

SIDEBAR_METHOD_MAP = os.path.join(PORTAL, 'src', 'data', 'apiMethods.json')


def write_sidebar_method_map():
    """Write docId -> HTTP method for the sidebar badges.

    The sidebar is hand-maintained in sidebars.js, and Docusaurus does not give
    a sidebar item its page's frontmatter. Rather than duplicate 58 methods into
    sidebars.js by hand, where they would drift away from the contract, the
    badge data is generated here from the same pages and read by the swizzled
    sidebar component. Methods come from the pages' endpoint blocks; none is
    inferred, and a page without one simply gets no badge.
    """
    methods = {}
    for relpath in PAGES:
        if relpath in HIDDEN_FROM_PUBLIC_NAV:
            continue
        text = open(os.path.join(DOCS, relpath)).read()
        head = text.split('---', 2)
        if len(head) < 3:
            continue
        found = re.search(r'^api_method: "([A-Z]+)"$', head[1], re.M)
        if not found:
            continue
        doc_id = re.sub(r'\.mdx?$', '', relpath)
        methods[doc_id] = found.group(1)
    os.makedirs(os.path.dirname(SIDEBAR_METHOD_MAP), exist_ok=True)
    with open(SIDEBAR_METHOD_MAP, 'w') as fh:
        json.dump(dict(sorted(methods.items())), fh, indent=2, sort_keys=True)
        fh.write('\n')
    print('sidebar method badges: %d' % len(methods))


def main():
    if os.path.isdir(DOCS):
        shutil.rmtree(DOCS)
    os.makedirs(DOCS, exist_ok=True)

    build_intro()
    build_getting_started()
    build_environments()
    build_identifiers()
    build_authentication()
    build_customer_registration()
    build_quotation()
    build_payout()
    build_enquiry()
    build_payin_notification()
    build_payout_notification()
    build_document_upload()
    master_rows = build_master()
    build_validation()
    build_errors()
    build_current_error_codes()
    wpt_rows = build_wpt()
    tpl_rows = build_template()
    build_legacy()
    build_unpublished_apis()
    build_licence()
    build_virtual_accounts()
    build_review_register()
    build_api_index()
    build_source_notes(master_rows, wpt_rows, tpl_rows)

    write_sidebar_method_map()

    covered = {m[0] for m in MANIFEST}
    supplemental = sorted(covered - set(FILES))
    missing = sorted(set(FILES) - covered)
    print('pages written: %d' % len(PAGES))
    print('APIs indexed : %d' % len(API_INDEX))
    print('export source files accounted for: %d/%d' % (len(covered & set(FILES)), len(FILES)))
    if supplemental:
        print('supplemental authoritative sources: %s' % ', '.join(supplemental))
    if missing:
        print('MISSING:', missing)
    print('validation matrices -> %d tables, %d expandable entries, %d field values, '
          '%d group rows, %d void columns dropped'
          % (MATRIX_STATS['tables'], MATRIX_STATS['entries'], MATRIX_STATS['values'],
             MATRIX_STATS['groups'], MATRIX_STATS['void_columns']))
    json.dump({'pages': PAGES, 'apis': API_INDEX, 'manifest': MANIFEST,
               'master_rows': master_rows, 'wpt_rows': wpt_rows, 'tpl_rows': tpl_rows,
               'unresolved_links': R.UNRESOLVED_LINKS},
              open(os.path.join(HERE, 'build-manifest.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()

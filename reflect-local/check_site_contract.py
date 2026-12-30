#!/usr/bin/env python3
"""Built-site structural contract gate for S26-1_202703.

Adapted from ArchivalEra/isui.ren-tool/reflect-local/check_site_contract.py and
extended with README home-page reuse + H1/<title> 5-way parity checks:
  - Home page (`index.html`) reuses `README.md` (H1 == SITE_NAME == README H1,
    body content present, zero redundant breadcrumb items).
  - Non-home pages align URL segments == breadcrumb trail == sidebar label trail
    == H1 == `<title>` prefix.
  - `data-root`, `data-site-path`, `assets/nav-structure.json` (`v=1`), active
    sidebar item, expanded ancestor groups, zero `#` / `index.html` dead links,
    zero duplicate legacy `<nav class="m3-breadcrumb">`, and local asset refs.
"""
from __future__ import annotations

import json
import os
import posixpath
import re
import subprocess
import sys
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "zreflect"))

import i18n  # noqa: E402

SITE_DIR = os.path.join(REPO, "\u7ad9\u70b9")
DEFAULT_DIST = os.path.join(SITE_DIR, "dist")
SITE_NAME = "S26-1_202703"
CANONICAL_ROOT = "/repo/S26-1_202703/"
_FM_RE = re.compile(r"^---\r?\n.*?\r?\n---\r?\n", re.S)
_H1_RE = re.compile(r"^#\s+(.+)$", re.M)
_CRUMB_ARIA = "\u5f53\u524d\u8def\u5f84"  # 当前路径


def url_segments(site_path: str) -> list[str]:
    """Extract human-visible URL segments from a canonical site path."""
    clean = site_path.strip("/")
    if not clean or clean == "index.html":
        return []
    parts = [p for p in clean.split("/") if p]
    if parts and parts[-1] == "index.html":
        parts.pop()
    elif parts and parts[-1].endswith(".html"):
        parts[-1] = parts[-1][:-5]
    return parts


def root_rel_of(site_path: str) -> str:
    """Return relative prefix back to site root from `site_path`."""
    clean = site_path.lstrip("/")
    if clean == "index.html":
        return "./"
    slashes = clean.count("/")
    return "../" * slashes if slashes > 0 else "./"


def html_file_of(site_path: str) -> str:
    """Map canonical `site_path` to built file path under `dist/`."""
    if not site_path or site_path == "index.html":
        return "index.html"
    return f"{site_path}index.html" if site_path.endswith("/") else site_path


def _classes(attrs: dict[str, str | None]) -> set[str]:
    return set((attrs.get("class") or "").split())


def _flatten_nav(nodes: list[dict], trail: tuple[str, ...] = ()) -> list[dict]:
    """Flatten nested nav tree into pre-order entries with ancestor label trails."""
    out: list[dict] = []
    for node in nodes:
        label = str(node.get("label") or "")
        next_trail = (*trail, label)
        children = node.get("children")
        has_kids = isinstance(children, list) and len(children) > 0
        out.append({
            "id": node.get("id"),
            "label": label,
            "href": node.get("href"),
            "trail": list(next_trail),
            "is_group": has_kids,
        })
        if has_kids:
            out.extend(_flatten_nav(children, next_trail))
    return out


def _expanded_groups(nodes: list[dict], target: str) -> set[str]:
    """Return IDs of group nodes that contain or equal `target`."""
    found: set[str] = set()
    for node in nodes:
        children = node.get("children")
        if not isinstance(children, list) or not children:
            continue
        sub_hits = _expanded_groups(children, target)
        direct_hit = node.get("href") == target or any(c.get("href") == target for c in children)
        if direct_hit or sub_hits:
            found.add(str(node.get("id")))
            found.update(sub_hits)
    return found


def _visible_nav_entries(nodes: list[dict], expanded_ids: set[str], trail: tuple[str, ...] = ()) -> list[dict]:
    """Flatten SSR-visible nav entries (skip children of collapsed lazy groups)."""
    out: list[dict] = []
    for node in nodes:
        nid = str(node.get("id") or "")
        label = str(node.get("label") or "")
        next_trail = (*trail, label)
        children = node.get("children")
        has_kids = isinstance(children, list) and len(children) > 0
        out.append({
            "id": nid,
            "label": label,
            "href": node.get("href"),
            "trail": list(next_trail),
            "is_group": has_kids,
        })
        if has_kids and nid in expanded_ids:
            out.extend(_visible_nav_entries(children, expanded_ids, next_trail))
    return out


def _validate_data_path(dp: str | None, ctx: str) -> str | None:
    if not dp:
        return f"{ctx}: empty data-path"
    if dp.startswith(("/", "../")) or dp == "#":
        return f"{ctx}: invalid data-path={dp!r}"
    if "index.html" in dp:
        return f"{ctx}: data-path must not contain index.html ({dp!r})"
    return None


class _PageParser(HTMLParser):
    """Minimal stdlib HTML extractor for site chrome, H1, title, and refs."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.html_root: str | None = None
        self.canonical_root: str | None = None
        self.body_site_path: str | None = None
        self.title = ""
        self.h1 = ""
        self.sidebar_items: list[dict[str, object]] = []
        self.breadcrumbs_aria: str | None = None
        self.has_legacy_body_crumb = False
        self.has_hash_data_path = False
        self.crumbs: list[dict[str, object]] = []
        self.refs: list[str] = []
        self.body_text_parts: list[str] = []

        self._in_title = False
        self._in_h1 = False
        self._got_h1 = False
        self._in_body = False
        self._nav_depth = 0
        self._crumbs_depth = 0
        self._cur_li: dict[str, object] | None = None
        self._capture_label = False
        self._cur_crumb: dict[str, object] | None = None

    def handle_starttag(self, tag: str, attrs_list: list[tuple[str, str | None]]) -> None:
        attrs = dict(attrs_list)
        cls = _classes(attrs)
        if attrs.get("data-path") == "#":
            self.has_hash_data_path = True
        self._track_root_and_meta(tag, attrs, cls)
        self._track_sidebar(tag, attrs, cls)
        self._track_crumbs(tag, attrs, cls)
        for key in ("href", "src"):
            val = attrs.get(key)
            if val:
                self.refs.append(val)

    def _track_root_and_meta(self, tag: str, attrs: dict[str, str | None], cls: set[str]) -> None:
        if tag == "html" and self.html_root is None:
            self.html_root = attrs.get("data-root")
            self.canonical_root = attrs.get("data-canonical-root")
        elif tag == "body" and self.body_site_path is None:
            self.body_site_path = attrs.get("data-site-path")
            self._in_body = True
        elif tag == "title":
            self._in_title = True
        elif tag == "h1" and not self._got_h1:
            self._in_h1 = True
        elif tag == "nav" and "m3-breadcrumb" in cls:
            self.has_legacy_body_crumb = True

    def _track_sidebar(self, tag: str, attrs: dict[str, str | None], cls: set[str]) -> None:
        if tag == "div" and "drawer-nav-scroll-area" in cls:
            self._nav_depth = 1
            return
        if self._nav_depth <= 0:
            return
        if tag == "div":
            self._nav_depth += 1
        elif tag == "li":
            self._open_li(attrs, cls)
        elif tag == "a" and self._cur_li is not None and not self._cur_li["label"]:
            self._cur_li["href"] = attrs.get("href")
            self._cur_li["data_path"] = attrs.get("data-path")
            self._capture_label = True
        elif tag == "span" and "drawer-section-title-text" in cls and self._cur_li is not None:
            self._capture_label = True

    def _open_li(self, attrs: dict[str, str | None], cls: set[str]) -> None:
        self._cur_li = {
            "id": attrs.get("data-node-id"),
            "active": "active" in cls,
            "expanded": "expanded" in cls,
            "lazy": attrs.get("data-nav-lazy") == "1",
            "is_group": "drawer-nav-group" in cls,
            "href": None,
            "data_path": None,
            "label": "",
        }
        self._capture_label = False
        self.sidebar_items.append(self._cur_li)

    def _track_crumbs(self, tag: str, attrs: dict[str, str | None], cls: set[str]) -> None:
        if tag == "nav" and "top-bar-breadcrumbs" in cls:
            self._crumbs_depth = 1
            self.breadcrumbs_aria = attrs.get("aria-label")
            return
        if self._crumbs_depth <= 0:
            return
        if tag == "nav":
            self._crumbs_depth += 1
        elif tag in ("a", "span") and "m3-breadcrumb-sep" not in cls:
            self._cur_crumb = {
                "tag": tag,
                "href": attrs.get("href"),
                "data_path": attrs.get("data-path"),
                "current": attrs.get("aria-current") == "page",
                "is_current_cls": "current-crumb" in cls,
                "label": "",
            }
            self.crumbs.append(self._cur_crumb)

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        if self._in_h1:
            self.h1 += data
        if self._in_body:
            self.body_text_parts.append(data)
        if self._capture_label and self._cur_li is not None:
            self._cur_li["label"] = f"{self._cur_li['label']}{data}"
        if self._cur_crumb is not None:
            self._cur_crumb["label"] = f"{self._cur_crumb['label']}{data}"

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        elif tag == "h1" and self._in_h1:
            self._in_h1 = False
            self._got_h1 = True
        elif tag == "body":
            self._in_body = False
        if self._nav_depth > 0:
            self._end_nav(tag)
        if self._crumbs_depth > 0:
            self._end_crumbs(tag)

    def _end_nav(self, tag: str) -> None:
        if tag == "div":
            self._nav_depth -= 1
        elif tag in ("a", "span") and self._capture_label:
            self._capture_label = False
        elif tag == "li":
            self._capture_label = False
            self._cur_li = None

    def _end_crumbs(self, tag: str) -> None:
        if tag == "nav":
            self._crumbs_depth -= 1
        elif tag in ("a", "span"):
            self._cur_crumb = None


def parse_page(html: str) -> _PageParser:
    """Parse HTML text into a `_PageParser`."""
    parser = _PageParser()
    parser.feed(html)
    parser.close()
    parser.title = " ".join(parser.title.split())
    parser.h1 = " ".join(parser.h1.split())
    for item in parser.sidebar_items:
        item["label"] = str(item["label"]).strip()
    for crumb in parser.crumbs:
        crumb["label"] = str(crumb["label"]).strip()
    return parser


def _check_nav_entry(entry: dict, seen_ids: set[str]) -> list[str]:
    problems: list[str] = []
    nid = entry["id"]
    if not nid or not isinstance(nid, str):
        problems.append(f"nav node missing string id: {entry}")
    elif nid in seen_ids:
        problems.append(f"duplicate nav node id: {nid}")
    else:
        seen_ids.add(nid)
    href = entry["href"]
    if href is None:
        return problems
    if not isinstance(href, str):
        return [*problems, f"nav node {nid}: invalid href {href!r}"]
    dp_err = _validate_data_path(href, f"nav node {nid}")
    if dp_err:
        problems.append(dp_err)
    elif url_segments(href) != entry["trail"]:
        problems.append(
            f"nav node {nid}: label trail {entry['trail']} != URL segments {url_segments(href)} ({href!r})",
        )
    return problems


def _check_group_state(item: dict, exp: dict, label: str, expanded_ids: set[str]) -> list[str]:
    if not exp["is_group"]:
        return []
    want_exp = exp["id"] in expanded_ids
    probs: list[str] = []
    if bool(item["expanded"]) != want_exp:
        probs.append(f"{label}: sidebar expanded mismatch for {exp['id']}")
    if not want_exp and not item.get("lazy"):
        probs.append(f"{label}: collapsed group {exp['id']} missing data-nav-lazy='1'")
    return probs


def _check_sidebar_item(item: dict, exp: dict, label: str, site_path: str, expanded_ids: set[str]) -> list[str]:
    problems: list[str] = []
    if item["id"] != exp["id"] or item["label"] != exp["label"] or bool(item["is_group"]) != exp["is_group"]:
        problems.append(f"{label}: sidebar item {item} != {exp}")
    if exp["href"] is None:
        if item["href"] is not None or item["data_path"] is not None:
            problems.append(f"{label}: page-less sidebar node {exp['id']} must not render link/data-path")
    else:
        if item["data_path"] != exp["href"]:
            problems.append(f"{label}: sidebar data-path {item['data_path']!r} != {exp['href']!r}")
        err = _validate_data_path(str(item["data_path"] or ""), f"{label} sidebar {exp['id']}")
        if err:
            problems.append(err)
    if bool(item["active"]) != (exp["href"] is not None and site_path == exp["href"]):
        problems.append(f"{label}: sidebar active mismatch for {exp['id']}")
    problems.extend(_check_group_state(item, exp, label, expanded_ids))
    return problems


def _check_sidebar(page: _PageParser, label: str, site_path: str, nodes: list[dict]) -> list[str]:
    expanded_ids = _expanded_groups(nodes, site_path)
    expected = _visible_nav_entries(nodes, expanded_ids)
    if len(page.sidebar_items) != len(expected):
        return [f"{label}: sidebar count {len(page.sidebar_items)} != expected {len(expected)}"]
    problems: list[str] = []
    for item, exp in zip(page.sidebar_items, expected, strict=True):
        problems.extend(_check_sidebar_item(item, exp, label, site_path, expanded_ids))
    return problems


def _check_one_crumb(crumb: dict, label: str) -> list[str]:
    problems: list[str] = []
    if crumb["href"] == "#":
        problems.append(f"{label}: dead '#' breadcrumb link for {crumb['label']!r}")
    if crumb["tag"] == "a":
        dp_err = _validate_data_path(str(crumb["data_path"] or ""), f"{label} crumb {crumb['label']!r}")
        if dp_err:
            problems.append(dp_err)
    elif crumb["data_path"] is not None or crumb["href"] is not None:
        problems.append(f"{label}: non-link crumb {crumb['label']!r} must not carry href/data-path")
    return problems


def _check_crumbs(page: _PageParser, label: str, site_path: str, expected_labels: list[str]) -> list[str]:
    problems: list[str] = []
    if page.has_legacy_body_crumb:
        problems.append(f"{label}: duplicate legacy <nav class='m3-breadcrumb'> in body")
    if page.has_hash_data_path:
        problems.append(f"{label}: invalid data-path='#' attribute present")
    if page.breadcrumbs_aria != _CRUMB_ARIA:
        problems.append(f"{label}: breadcrumbs aria-label={page.breadcrumbs_aria!r} != {_CRUMB_ARIA!r}")
    got = [str(c["label"]) for c in page.crumbs]
    if got != expected_labels:
        problems.append(f"{label}: breadcrumbs {got} != URL segments {expected_labels} for {site_path!r}")
    for crumb in page.crumbs:
        problems.extend(_check_one_crumb(crumb, label))
    if expected_labels and page.crumbs:
        leaf = page.crumbs[-1]
        if not (leaf["current"] and leaf["is_current_cls"]):
            problems.append(f"{label}: leaf breadcrumb missing aria-current='page'/current-crumb")
    return problems


def _check_identity_heading(
    page: _PageParser,
    label: str,
    site_path: str,
    site_name: str,
    expected_labels: list[str],
) -> list[str]:
    if not page.h1:
        return [f"{label}: missing <h1>"]
    if site_path == "index.html":
        probs: list[str] = []
        if page.h1 != site_name:
            probs.append(f"{label}: home H1 {page.h1!r} != SITE_NAME {site_name!r}")
        if page.title != site_name:
            probs.append(f"{label}: home <title> {page.title!r} != SITE_NAME {site_name!r}")
        return probs
    leaf = expected_labels[-1] if expected_labels else ""
    probs = []
    if leaf and page.h1 != leaf:
        probs.append(f"{label}: H1 {page.h1!r} != URL segment {leaf!r}")
    exp_title = f"{page.h1} | {site_name}"
    if page.title != exp_title:
        probs.append(f"{label}: <title> {page.title!r} != {exp_title!r}")
    return probs


def _check_local_refs(page: _PageParser, label: str, page_rel: str, dist_dir: str) -> list[str]:
    problems: list[str] = []
    base_dir = posixpath.dirname(page_rel)
    for raw in page.refs:
        parsed = urlsplit(raw)
        if parsed.scheme or raw.startswith("#"):
            continue
        clean = unquote(parsed.path)
        if not clean:
            continue
        joined = posixpath.normpath(posixpath.join(base_dir, clean))
        if joined.startswith(".."):
            problems.append(f"{label}: local ref escapes dist -> {raw}")
            continue
        full = os.path.join(dist_dir, joined)
        if clean.endswith("/"):
            full = os.path.join(full, "index.html")
        if not os.path.exists(full):
            problems.append(f"{label}: broken local ref -> {raw}")
    return problems


def check_readme_reuse(readme_md: str, home_html: str, site_name: str = SITE_NAME) -> list[str]:
    """Verify `dist/index.html` reuses `README.md` (H1 + first body line)."""
    body = _FM_RE.sub("", readme_md, count=1)
    m = _H1_RE.search(body)
    if not m:
        return ["README.md: missing H1 heading"]
    readme_h1 = m.group(1).strip()
    page = parse_page(home_html)
    problems: list[str] = []
    if readme_h1 != site_name:
        problems.append(f"README.md: H1 {readme_h1!r} != SITE_NAME {site_name!r}")
    if page.h1 != readme_h1:
        problems.append(f"index.html: H1 {page.h1!r} != README.md H1 {readme_h1!r}")
    first_para = next(
        (ln.strip() for ln in body[m.end():].splitlines() if ln.strip() and not ln.strip().startswith(("<!--", "#", "|", "-", ">"))),
        "",
    )
    probe = re.sub(r"[`*_]", "", first_para)[:16].strip()
    rendered = " ".join("".join(page.body_text_parts).split())
    if probe and probe not in rendered:
        problems.append(f"index.html: missing README.md body text ({probe!r})")
    return problems


def check_page(
    html: str,
    *,
    label: str,
    site_path: str,
    root_rel: str,
    expected_nodes: list[dict],
    site_name: str = SITE_NAME,
    canonical_root: str | None = CANONICAL_ROOT,
    dist_dir: str | None = None,
    page_rel: str = "index.html",
) -> list[str]:
    """Validate one rendered HTML page against the 5-way structural contract."""
    page = parse_page(html)
    exp_labels = url_segments(site_path)
    problems: list[str] = []
    if page.html_root != root_rel:
        problems.append(f"{label}: data-root={page.html_root!r} != {root_rel!r}")
    if canonical_root is not None and page.canonical_root != canonical_root:
        problems.append(f"{label}: data-canonical-root={page.canonical_root!r} != {canonical_root!r}")
    if page.body_site_path != site_path:
        problems.append(f"{label}: data-site-path={page.body_site_path!r} != {site_path!r}")
    problems.extend(_check_identity_heading(page, label, site_path, site_name, exp_labels))
    problems.extend(_check_sidebar(page, label, site_path, expected_nodes))
    problems.extend(_check_crumbs(page, label, site_path, exp_labels))
    if dist_dir is not None:
        problems.extend(_check_local_refs(page, label, page_rel, dist_dir))
    return problems


def _read_text(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _check_nav_tree(nav: dict) -> list[str]:
    if nav.get("v") != 1 or not isinstance(nav.get("nodes"), list):
        return ["assets/nav-structure.json must have v=1 and nodes list"]
    problems: list[str] = []
    seen_ids: set[str] = set()
    for entry in _flatten_nav(nav["nodes"]):
        problems.extend(_check_nav_entry(entry, seen_ids))
    return problems


def _build_dist_if_missing(dist_dir: str) -> list[str]:
    if os.path.isfile(os.path.join(dist_dir, "index.html")):
        return []
    proc = subprocess.run(
        ["node", "build.mjs", "--canonical-root", CANONICAL_ROOT],
        cwd=SITE_DIR,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if proc.returncode != 0:
        return [f"site build failed: {proc.stderr or proc.stdout}"]
    return []


def check_dist(dist_dir: str, repo_dir: str = REPO) -> list[str]:
    """Validate built `dist/` for README reuse and URL/sidebar/breadcrumb/H1 parity."""
    nav_path = os.path.join(dist_dir, "assets", "nav-structure.json")
    home_path = os.path.join(dist_dir, "index.html")
    readme_path = os.path.join(repo_dir, "README.md")
    for req in (nav_path, home_path, readme_path):
        if not os.path.isfile(req):
            return [f"missing required file: {os.path.relpath(req, repo_dir)}"]

    nav = json.loads(_read_text(nav_path))
    problems = _check_nav_tree(nav)
    nodes = nav.get("nodes", []) if isinstance(nav.get("nodes"), list) else []
    home_html = _read_text(home_path)
    problems.extend(check_readme_reuse(_read_text(readme_path), home_html))
    problems.extend(
        check_page(
            home_html,
            label="index.html",
            site_path="index.html",
            root_rel="./",
            expected_nodes=nodes,
            dist_dir=dist_dir,
            page_rel="index.html",
        ),
    )
    for entry in _flatten_nav(nodes):
        href = entry["href"]
        if not isinstance(href, str):
            continue
        page_rel = html_file_of(href)
        full = os.path.join(dist_dir, page_rel)
        if not os.path.isfile(full):
            problems.append(f"nav target missing in dist: {page_rel}")
            continue
        problems.extend(
            check_page(
                _read_text(full),
                label=page_rel,
                site_path=href,
                root_rel=root_rel_of(href),
                expected_nodes=nodes,
                dist_dir=dist_dir,
                page_rel=page_rel,
            ),
        )
    return problems


def run(argv: list[str]) -> int:
    """Validate `--dist <dir>` if provided, else validate `站点/dist` (building if missing)."""
    if len(argv) >= 2 and argv[0] == "--dist":
        dist_dir = os.path.abspath(argv[1])
    else:
        dist_dir = DEFAULT_DIST
        build_probs = _build_dist_if_missing(dist_dir)
        if build_probs:
            for item in build_probs:
                print(f"FAIL: {item}", file=sys.stderr)
            return 1
    problems = check_dist(dist_dir)
    if problems:
        for item in problems:
            print(f"FAIL: {item}", file=sys.stderr)
        return 1
    print("OK (README home reuse + URL <-> nav-structure <-> sidebar <-> breadcrumbs <-> H1/<title>)")
    return 0


def _sample_html(
    *,
    root_rel: str = "../",
    site_path: str = "demo/",
    title: str | None = None,
    h1: str = "demo",
    sidebar: str = (
        '<li class="drawer-nav-item active" data-node-id="demo/">'
        '<a href="../demo/" data-path="demo/" class="drawer-nav-link"><span>demo</span></a></li>'
    ),
    crumbs: str = '<span class="current-crumb" aria-current="page">demo</span>',
    body_extra: str = "",
) -> str:
    page_title = title if title is not None else (SITE_NAME if site_path == "index.html" else f"{h1} | {SITE_NAME}")
    return (
        f'<!doctype html><html data-root="{root_rel}" data-canonical-root="{CANONICAL_ROOT}">'
        f"<head><title>{page_title}</title></head>"
        f'<body data-site-path="{site_path}">'
        f'<div class="drawer-nav-scroll-area"><ul class="drawer-nav-list">{sidebar}</ul></div>'
        f'<nav class="top-bar-breadcrumbs" aria-label="{_CRUMB_ARIA}">{crumbs}</nav>'
        f"<h1>{h1}</h1>{body_extra}</body></html>"
    )


def _cases():
    flat = [{"id": "demo/", "label": "demo", "href": "demo/"}]
    home_sidebar = (
        '<li class="drawer-nav-item" data-node-id="demo/">'
        '<a href="./demo/" data-path="demo/" class="drawer-nav-link"><span>demo</span></a></li>'
    )
    return [
        (
            "aligned_page_passes",
            lambda: check_page(
                _sample_html(),
                label="demo/index.html",
                site_path="demo/",
                root_rel="../",
                expected_nodes=flat,
            ) == [],
        ),
        (
            "readme_reuse_passes",
            lambda: check_readme_reuse(
                f"# {SITE_NAME}\n\nWelcome to the repo.\n",
                _sample_html(
                    root_rel="./",
                    site_path="index.html",
                    h1=SITE_NAME,
                    sidebar=home_sidebar,
                    crumbs="",
                    body_extra="<p>Welcome to the repo.</p>",
                ),
            ) == [],
        ),
        (
            "readme_h1_drift_fails",
            lambda: bool(
                check_readme_reuse(
                    "# Old Title\n\nWelcome.\n",
                    _sample_html(
                        root_rel="./",
                        site_path="index.html",
                        h1=SITE_NAME,
                        sidebar=home_sidebar,
                        crumbs="",
                        body_extra="<p>Welcome.</p>",
                    ),
                ),
            ),
        ),
        (
            "h1_url_mismatch_fails",
            lambda: bool(
                check_page(
                    _sample_html(h1="wrong"),
                    label="demo/index.html",
                    site_path="demo/",
                    root_rel="../",
                    expected_nodes=flat,
                ),
            ),
        ),
        (
            "dead_hash_crumb_fails",
            lambda: bool(
                check_page(
                    _sample_html(crumbs='<a href="#" data-path="#">demo</a>'),
                    label="demo/index.html",
                    site_path="demo/",
                    root_rel="../",
                    expected_nodes=flat,
                ),
            ),
        ),
        (
            "home_nonempty_crumb_fails",
            lambda: bool(
                check_page(
                    _sample_html(
                        root_rel="./",
                        site_path="index.html",
                        h1=SITE_NAME,
                        sidebar=home_sidebar,
                        crumbs='<span class="current-crumb" aria-current="page">首页</span>',
                    ),
                    label="index.html",
                    site_path="index.html",
                    root_rel="./",
                    expected_nodes=flat,
                ),
            ),
        ),
    ]


if __name__ == "__main__":
    raise SystemExit(
        i18n.main_selftest_or(
            sys.argv[1:],
            "Built-site README reuse + URL/sidebar/breadcrumb/H1 contract gate",
            _cases,
            run,
        ),
    )

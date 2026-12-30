"""The repository's own documentation, checked as an executable contract."""

import pathlib
from collections.abc import Iterable
from urllib.parse import unquote

import pytest
import yaml
from typer._click import (  # private-import-allow: Typer vendors its own click
    exceptions as typer_exceptions,
)

from tests.architecture import _doc_sources
from tests.architecture._heading_anchors import anchors_of

_ENCODING = "utf-8"
_MARKDOWN = ".md"
_HOOK_CONFIG = pathlib.Path(".pre-commit-config.yaml")
_HOOK_GUIDES = (pathlib.Path("CONTRIBUTING.md"), pathlib.Path("docs/development.md"))
_INTAKE_FILES = (
    pathlib.Path(".github/ISSUE_TEMPLATE/bug_report.md"),
    pathlib.Path("SECURITY.md"),
)
_SENSITIVE_SUBJECTS = (
    "api token",
    "server url",
    "document title",
    "document text",
    "correspondent",
    "custom field",
)
_PAGE_WITH_COMMANDS = r"""| cell | `pngx --one` |
```bash
NAME=value pngx --two \
  --three 2>errors.txt | less
cat ids.txt | pngx --four
```
The pngx command, and `search` without its program name.
"""


def _unresolved_fragments(
    links: Iterable[_doc_sources.Link],
) -> list[_doc_sources.Link]:
    """Return the links whose fragment names no heading of their markdown target.

    Only the fragment is judged here. A link whose file is missing belongs to
    the path check, and a fragment on another kind of file, such as a GitHub
    line anchor on a source file, is left alone.
    """
    anchors: dict[pathlib.Path, frozenset[str]] = {}
    unresolved = []
    for link in filter(_has_checkable_fragment, links):
        destination = link.destination()
        if destination not in anchors:
            anchors[destination] = anchors_of(_doc_sources.read_lines(destination))
        if unquote(link.fragment) not in anchors[destination]:
            unresolved.append(link)
    return unresolved


def _has_checkable_fragment(link: _doc_sources.Link) -> bool:
    """True if a link carries a fragment into a markdown file that exists."""
    destination = link.destination()
    return (
        bool(link.fragment)
        and destination.suffix == _MARKDOWN
        and destination.is_file()
    )


class TestLinkContract:
    """Every local link in governed markdown points at something real."""

    def test_every_local_link_resolves(self) -> None:
        # given
        links = list(_doc_sources.local_links())
        assert links, "no local links harvested — check governed_files()"

        # when
        broken = [
            f"{link.path}:{link.line} -> {link.target}"
            for link in links
            if not link.destination().exists()
        ]

        # then
        assert broken == [], f"these documentation links point at nothing: {broken}"

    def test_a_link_to_this_repository_on_github_is_checked_as_local(
        self, tmp_path: pathlib.Path
    ) -> None:
        # given — an absolute link, as the README uses because PyPI renders it
        page = tmp_path / "page.md"
        page.write_text(
            f"[page]({_doc_sources.OWN_BLOB}docs/architecture.md)\n",
            encoding=_ENCODING,
        )

        # when
        links = list(_doc_sources.links_in(page))

        # then — it resolves the way a relative link from the repository root would
        assert [(page.parent / link.target).resolve() for link in links] == [
            pathlib.Path("docs/architecture.md").resolve()
        ]

    def test_every_link_fragment_names_a_heading(self) -> None:
        # given
        links = [link for link in _doc_sources.local_links() if link.fragment]
        assert links, "no fragment links harvested — check links_in()"

        # when
        unresolved = [
            f"{link.path}:{link.line} -> {link.target}#{link.fragment}"
            for link in _unresolved_fragments(links)
        ]

        # then
        assert unresolved == [], f"these fragments name no heading: {unresolved}"

    def test_a_fragment_naming_no_heading_in_another_file_is_rejected(
        self, tmp_path: pathlib.Path
    ) -> None:
        # given
        (tmp_path / "guide.md").write_text("# Guide\n\n## Setup\n", encoding=_ENCODING)
        page = tmp_path / "page.md"
        page.write_text(
            "[ok](guide.md#setup)\n[bad](guide.md#missing)\n", encoding=_ENCODING
        )

        # when
        unresolved = _unresolved_fragments(_doc_sources.links_in(page))

        # then
        assert [(link.line, link.fragment) for link in unresolved] == [(2, "missing")]

    def test_a_fragment_naming_no_heading_in_the_same_file_is_rejected(
        self, tmp_path: pathlib.Path
    ) -> None:
        # given
        page = tmp_path / "page.md"
        page.write_text(
            "## Setup\n\n[ok](#setup)\n[bad](#nowhere)\n", encoding=_ENCODING
        )

        # when
        links = list(_doc_sources.links_in(page))

        # then — same-file links are harvested, and only the bad one is reported
        assert [(link.target, link.fragment) for link in links] == [
            ("", "setup"),
            ("", "nowhere"),
        ]
        assert [
            (link.line, link.fragment) for link in _unresolved_fragments(links)
        ] == [(4, "nowhere")]

    def test_a_fragment_on_a_link_to_this_repository_on_github_is_checked(
        self, tmp_path: pathlib.Path
    ) -> None:
        # given — absolute links, as the README writes them for PyPI
        guide = f"{_doc_sources.OWN_BLOB}docs/development.md"
        page = tmp_path / "page.md"
        page.write_text(
            f"[ok]({guide}#cutting-a-release)\n" f"[bad]({guide}#no-such-heading)\n",
            encoding=_ENCODING,
        )

        # when
        unresolved = _unresolved_fragments(_doc_sources.links_in(page))

        # then
        assert [(link.line, link.fragment) for link in unresolved] == [
            (2, "no-such-heading")
        ]

    def test_a_github_link_splits_into_its_file_and_its_fragment(
        self, tmp_path: pathlib.Path
    ) -> None:
        # given
        page = tmp_path / "page.md"
        page.write_text(
            f"[x]({_doc_sources.OWN_BLOB}docs/development.md#cutting-a-release)\n",
            encoding=_ENCODING,
        )

        # when
        links = list(_doc_sources.links_in(page))

        # then — the path resolves on its own, and the fragment is kept apart
        assert [(link.destination(), link.fragment) for link in links] == [
            (
                pathlib.Path("docs/development.md").resolve(),
                "cutting-a-release",
            )
        ]

    def test_a_missing_file_is_left_to_the_path_check(
        self, tmp_path: pathlib.Path
    ) -> None:
        # given
        page = tmp_path / "page.md"
        page.write_text("[x](absent.md#setup)\n", encoding=_ENCODING)

        # when
        links = list(_doc_sources.links_in(page))

        # then
        assert [link.destination().exists() for link in links] == [False]
        assert _unresolved_fragments(links) == []

    def test_a_fragment_on_a_file_that_is_not_markdown_is_not_checked(
        self, tmp_path: pathlib.Path
    ) -> None:
        # given — a GitHub line anchor on a source file
        (tmp_path / "module.py").write_text("x = 1\n", encoding=_ENCODING)
        page = tmp_path / "page.md"
        page.write_text("[x](module.py#L1)\n", encoding=_ENCODING)

        # when / then
        assert _unresolved_fragments(_doc_sources.links_in(page)) == []

    def test_a_percent_encoded_fragment_matches_its_heading(
        self, tmp_path: pathlib.Path
    ) -> None:
        # given
        (tmp_path / "guide.md").write_text("## Über uns\n", encoding=_ENCODING)
        page = tmp_path / "page.md"
        page.write_text("[x](guide.md#%C3%BCber-uns)\n", encoding=_ENCODING)

        # when / then
        assert _unresolved_fragments(_doc_sources.links_in(page)) == []


class TestHistoricalRecords:
    """History may quote the CLI as it was; it still has to link to real files."""

    @pytest.mark.parametrize(
        "path",
        [
            "CHANGELOG.md",
            "docs/decisions/detect-secrets-for-credential-scanning.md",
        ],
    )
    def test_the_historical_records_are_recognised(self, path: str) -> None:
        assert _doc_sources.is_historical_record(pathlib.Path(path))

    @pytest.mark.parametrize(
        "path",
        ["README.md", "docs/development.md", "skills/pngx/SKILL.md"],
    )
    def test_a_current_document_is_not_historical(self, path: str) -> None:
        assert not _doc_sources.is_historical_record(pathlib.Path(path))

    def test_historical_records_stay_under_the_link_check(self) -> None:
        # given / when
        linked_from = {link.path for link in _doc_sources.local_links()}

        # then
        assert any(_doc_sources.is_historical_record(path) for path in linked_from)


class TestCommandContract:
    """Every documented invocation parses against the real command tree."""

    def test_every_documented_invocation_parses(self) -> None:
        # given
        documented = list(_doc_sources.invocations())
        assert documented, "no pngx invocations harvested"

        # when
        failures = []
        for found in documented:
            try:
                _doc_sources.parse(_doc_sources.to_argv(found.command))
            except typer_exceptions.UsageError as error:
                failures.append(
                    f"{found.path}:{found.line} {found.command} "
                    f"-> {error.format_message()}"
                )

        # then
        assert failures == [], (
            "these documented commands do not parse; write a planned command "
            f"without the program name: {failures}"
        )

    def test_a_command_is_harvested_wherever_a_reader_would_copy_it(
        self, tmp_path: pathlib.Path
    ) -> None:
        # given
        page = tmp_path / "page.md"
        page.write_text(_PAGE_WITH_COMMANDS, encoding=_ENCODING)

        # when
        harvested = [
            (found.line, _doc_sources.to_argv(found.command))
            for found in _doc_sources.invocations_in(page)
        ]

        # then
        assert harvested == [
            (1, ["--one"]),
            (3, ["--two", "--three"]),
            (5, ["--four"]),
        ]

    def test_an_eager_option_that_ends_the_run_parses(self) -> None:
        _doc_sources.parse(["--version"])

    @pytest.mark.parametrize("command", ["pngx nonesuch", "pngx --nonesuch"])
    def test_a_command_or_option_that_does_not_exist_is_rejected(
        self, command: str
    ) -> None:
        # given
        argv = _doc_sources.to_argv(command)

        # when / then
        with pytest.raises(typer_exceptions.UsageError):
            _doc_sources.parse(argv)


class TestContributorContract:
    """What the guides tell a contributor or a reporter covers every case."""

    def test_documented_hooks_match_the_configuration(self) -> None:
        # given
        configured = _configured_hook_ids()
        assert configured, "no hook ids read from the pre-commit configuration"

        # when
        undocumented = [
            f"{guide} never names the {identifier} hook"
            for guide in _HOOK_GUIDES
            for identifier in configured
            if identifier not in guide.read_text(encoding=_ENCODING)
        ]

        # then
        assert undocumented == []

    def test_report_intake_warns_about_sensitive_data(self) -> None:
        # given / when
        missing = [
            f"{path} never mentions {subject}"
            for path in _INTAKE_FILES
            for subject in _SENSITIVE_SUBJECTS
            if subject not in path.read_text(encoding=_ENCODING).casefold()
        ]

        # then
        assert missing == [], (
            "report intake must warn against sharing each of these before a "
            f"reporter pastes anything: {missing}"
        )


def _configured_hook_ids() -> list[str]:
    """Return every hook id ``pre-commit`` runs on a commit."""
    document = yaml.safe_load(_HOOK_CONFIG.read_text(encoding=_ENCODING))
    return [hook["id"] for repo in document["repos"] for hook in repo["hooks"]]

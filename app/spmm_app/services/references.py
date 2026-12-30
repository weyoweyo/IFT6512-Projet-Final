"""The references of the report: short form in the texts, full form in the list.

In a text, ``@Birge2011`` is the author with the year in brackets, ``[@Birge2011, chapter 3]`` puts all
of it in brackets, and ``[@A; @B]`` cites two works. Each one links to its DOI.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from ..ports import PortError, Results

GROUP = re.compile(r"\[(@[^\]]+)\]")
UNSAFE = re.compile(r"[^\w./~-]", re.ASCII)  # in a DOI, and in a link of Markdown: brackets, for example
SINGLE = re.compile(r"(?<![\w.@])@([A-Za-z]+\d{4}|[A-Z]\w+)")


def link(record: Mapping[str, str]) -> str:
    if "doi" in record:
        return "https://doi.org/" + UNSAFE.sub(lambda m: f"%{ord(m[0]):02X}", record["doi"])
    return record.get("howpublished", "")


def surnames(record: Mapping[str, str]) -> str:
    names = [a.split(",")[0].strip() for a in record["author"].split(" and ")]
    if len(names) == 1:
        return names[0]
    return f"{names[0]} and {names[1]}" if len(names) == 2 else f"{names[0]} et al."


def full(record: Mapping[str, str]) -> str:
    """One line of the list of references, in Markdown."""
    r = record
    place = [f"*{r['journal']}*" if "journal" in r else r.get("publisher") or r.get("institution", "")]
    if "volume" in r:
        place.append(r["volume"] + (f"({r['number']})" if "number" in r else ""))
    if "pages" in r:
        place.append(r["pages"])
    title = r["title"] + (f", {r['edition']} edition" if "edition" in r else "")
    if r["kind"] == "techreport" and "number" in r:
        place.append(f"report {r['number']}")
    where = ", ".join(p for p in place if p)
    parts = [f"{r['author'].replace(' and ', '; ')} ({r['year']})", title, where, r.get("note", "")]
    text = ". ".join(p.rstrip(".") for p in parts if p) + "."
    address = link(r)
    return f"{text} [{address.removeprefix('https://')}]({address})" if address else text


class References:
    def __init__(self, results: Results) -> None:
        self.records: dict[str, dict] = results.facts("references")

    def record(self, key: str) -> dict:
        if key not in self.records:
            raise PortError(f"a text cites {key}, which is not in the references of the report")
        return self.records[key]

    def cite(self, text: str) -> str:
        """Replace the citation marks of a text by authors and years."""
        return SINGLE.sub(lambda m: self._narrative(m[1]), GROUP.sub(self._bracket, text))

    def _narrative(self, key: str) -> str:
        r = self.record(key)
        return self._linked(f"{surnames(r)} ({r['year']})", r)

    def _bracket(self, match: re.Match) -> str:
        cited = []
        for part in match[1].split(";"):
            key, _, where = part.strip().removeprefix("@").partition(",")
            r = self.record(key)
            cited.append(self._linked(f"{surnames(r)}, {r['year']}", r) + (f",{where}" if where else ""))
        return "(" + "; ".join(cited) + ")"

    @staticmethod
    def _linked(text: str, record: dict) -> str:
        address = link(record)
        return f"[{text}]({address})" if address else text

    def listed(self) -> list[str]:
        """Every reference, in the order of the authors."""
        rows = sorted(self.records.values(), key=lambda r: (r["author"].casefold(), r["year"]))
        return [full(r) for r in rows]

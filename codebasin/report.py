# Copyright (C) 2019-2024 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
"""
Contains functions for generating command-line reports.
"""

import filecmp
import hashlib
import itertools as it
import logging
import numbers
import os
import re
import string
import sys
import warnings
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Self, TextIO

from tabulate import tabulate

from codebasin import CodeBase, util
from codebasin.finder import ParserState
from codebasin.preprocessor import CodeNode

log = logging.getLogger(__name__)


def _heading(text: str, stream: TextIO):
    """
    Parameters
    ----------
    text: str
        The text to use as the heading.

    stream: TextIO
        The stream the heading will eventually be written to.

    Returns
    -------
    str
        A heading string appropriately formatted for the output stream.
    """
    if stream.isatty():
        return f"\033[1m\033[4m{text}\033[0m\n"
    else:
        underline = "=" * len(text)
        return f"{text}\n{underline}"


def extract_platforms(setmap):
    """
    Extract a list of unique platforms from a set map
    """
    unique_platforms = set(it.chain.from_iterable(setmap.keys()))
    return list(unique_platforms)


def coverage(
    setmap: dict[frozenset[str], int],
    platforms: set[str] | None = None,
) -> float:
    """
    Compute the percentage of lines in `setmap` required by at least one
    platform in the supplied `platforms` set.

    Parameters
    ----------
    setmap: dict[frozenset[str], int]
        A mapping from platform set to SLOC count.

    platforms: set[str], optional
        The set of platforms to use when computing coverage.
        If not provided, computes coverage for all platforms.

    Returns
    -------
    float
        The amount of code used by at least one platform, as a percentage.
        If `setmap` contains no lines of code or no platforms, returns NaN.
    """
    if not platforms:
        platforms = set().union(*setmap.keys())

    used = 0
    total = 0
    for subset, sloc in setmap.items():
        total += sloc
        if subset == frozenset():
            continue
        elif any([p in platforms for p in subset]):
            used += sloc

    if total == 0:
        return float("nan")

    return (used / total) * 100.0


def average_coverage(
    setmap: dict[frozenset[str], int],
    platforms: set[str] | None = None,
) -> float:
    """
    Computes the coverage for each platform in the supplied `platforms` set
    (by calling :py:func:`coverage` for each platform), then returns the
    average (mean) of these values.

    Parameters
    ----------
    setmap: dict[frozenset[str], int]
        A mapping from platform set to SLOC count.

    platforms: set[str], optional
        The set of platforms to use when computing coverage.
        If not provided, computes average over all platforms.

    Returns
    -------
    float
        The average amount of code used by each platform, as a percentage.
        If `setmap` contains no lines of code or no platforms, returns NaN.
    """
    if not platforms:
        platforms = set().union(*setmap.keys())

    if len(platforms) == 0:
        return float("nan")

    total = sum([coverage(setmap, [p]) for p in platforms])
    return total / len(platforms)


def distance(setmap, p1, p2):
    """
    Compute distance between two platforms
    """
    total = 0
    for pset, count in setmap.items():
        if (p1 in pset) or (p2 in pset):
            total += count
    d = 0
    for pset, count in setmap.items():
        if (p1 in pset) ^ (p2 in pset):
            d += count / float(total)
    return d


def divergence(setmap):
    """
    Compute code divergence as defined by Harrell and Kitson
    i.e. average of pair-wise distances between platform sets
    """
    platforms = extract_platforms(setmap)

    d = 0
    npairs = 0
    for p1, p2 in it.combinations(platforms, 2):
        d += distance(setmap, p1, p2)
        npairs += 1

    if npairs == 0:
        return float("nan")
    return d / float(npairs)


def summary(setmap: defaultdict[str, int], stream: TextIO = sys.stdout):
    """
    Produce a summary report for the platform set, including
    a breakdown of SLOC per platform subset, code divergence, etc.

    Parameters
    ----------
    setmap: defaultdict[str, int]
        The setmap used to compute the summary report.

    stream: TextIO, default: sys.stdout
        The stream to write the report to.
    """
    lines = ["", _heading("Summary", stream)]

    total = sum(setmap.values())
    data = []
    total_count = 0
    for pset in sorted(setmap.keys(), key=len):
        name = "{" + ", ".join(sorted(pset)) + "}"
        count = setmap[pset]
        percent = (float(setmap[pset]) / float(total)) * 100
        data += [[name, str(count), f"{percent:.2f}"]]
        total_count += setmap[pset]

    lines += [
        tabulate(
            data,
            headers=["Platform Set", "LOC", "% LOC"],
            tablefmt="simple_grid",
            floatfmt=".2f",
            stralign="right",
        ),
    ]

    cd = divergence(setmap)
    cc = coverage(setmap)
    ac = average_coverage(setmap)
    lines += [f"Code Divergence: {cd:.2f}"]
    lines += [f"Coverage (%): {cc:.2f}"]
    lines += [f"Avg. Coverage (%): {ac:.2f}"]
    lines += [f"Total SLOC: {total_count}"]

    print("\n".join(lines), file=stream)


def clustering(
    output_name: str,
    setmap: defaultdict[str, int],
    stream: TextIO = sys.stdout,
):
    """
    Produce a clustering report for the platform set.

    Parameters
    ----------
    output_name: str
        The filename for the dendrogram.

    setmap: defaultdict[str, int]
        The setmap used to compute the clustering statistics.

    stream: TextIO, default: sys.stdout
        The stream to write the report to.
    """
    lines = ["", _heading("Clustering", stream)]

    # Sort the platform list to ensure that the ordering of platforms in the
    # distance matrix and dendrogram do not change from run to run
    platforms = sorted(extract_platforms(setmap))

    if len(platforms) == 1:
        log.error("clustering is not supported for a single platform.")
        return None
    util.ensure_ext(output_name, ".png")

    # Import additional modules required by clustering report
    # Force Agg backend to matplotlib to avoid DISPLAY errors
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    # Remove misleading axes
    for axis in ["left", "right", "top"]:
        matplotlib.rcParams["axes.spines." + axis] = False

    from scipy.cluster import hierarchy
    from scipy.spatial.distance import squareform

    # Compute distance matrix between platforms
    matrix = [
        [distance(setmap, p1, p2) for p2 in platforms] for p1 in platforms
    ]

    # Print distance matrix as a table
    lines += ["Distance Matrix:"]
    labelled_matrix = [
        [name] + [f"{column:.2f}" for column in matrix[row]]
        for (row, name) in enumerate(platforms)
    ]
    lines += [
        tabulate(
            labelled_matrix,
            headers=platforms,
            tablefmt="simple_grid",
            floatfmt=".2f",
        ),
    ]

    # Hierarchical clustering using average inter-cluster distance
    clusters = hierarchy.linkage(squareform(matrix), method="average")

    # Plot dendrogram of hierarchical clustering
    # Ignore SciPy warning about axis limits, because we override them
    fig, ax = plt.subplots()
    with warnings.catch_warnings(action="ignore"):
        hierarchy.dendrogram(clusters, labels=platforms, orientation="right")
    ax.set_xlim(xmin=0, xmax=1)
    ax.axvline(x=divergence(setmap), linestyle="--", label="Average")
    ax.text(
        divergence(setmap),
        ax.get_ylim()[1],
        "Average",
        ha="center",
        va="bottom",
    )
    ax.set_xlabel("Code Divergence")
    with util.safe_open_write_binary(output_name) as fp:
        fig.savefig(fp)

    lines += [""]
    lines += [f"Dendrogram written to {output_name}"]

    print("\n".join(lines), file=stream)


def find_duplicates(codebase: CodeBase) -> list[set[Path]]:
    """
    Search for duplicate files in the code base.

    Returns
    -------
    list[set[Path]]
        A list of all sets of Paths with identical contents.
    """
    # Search for possible matches using a hash, ignoring symlinks.
    possible_matches = {}
    for path in codebase:
        path = Path(path)
        if path.is_symlink():
            continue
        with open(path, "rb") as f:
            digest = hashlib.file_digest(f, "sha512").hexdigest()
        if digest not in possible_matches:
            possible_matches[digest] = set()
        possible_matches[digest].add(path)

    # Confirm equality for files with the same hash.
    confirmed_matches = []
    for digest, path_set in possible_matches.items():
        # Skip files with no hash conflicts.
        if len(path_set) == 1:
            continue

        # Check for equality amongst all files in the set.
        # Iterate until we have identified all conflicting hashes.
        remaining = path_set.copy()
        while len(remaining) > 1:
            first = remaining.pop()
            matches = {first}
            for path in remaining:
                if filecmp.cmp(first, path, shallow=False):
                    matches.add(path)
            remaining.difference_update(matches)
            if len(matches) > 1:
                confirmed_matches.append(matches)

    return confirmed_matches


def duplicates(codebase: CodeBase, stream: TextIO = sys.stdout):
    """
    Produce a report identifying sets of duplicate files.

    Parameters
    ----------
    codebase: CodeBase
        The code base to search for duplicates.

    stream: TextIO, default: sys.stdout
        The stream to write the report to.
    """
    confirmed_matches = find_duplicates(codebase)

    print("", file=stream)
    print(_heading("Duplicates", stream), file=stream)

    if len(confirmed_matches) == 0:
        print("No duplicates found.", file=stream)
        return

    for i, matches in enumerate(confirmed_matches):
        print(f"Match {i}:", file=stream)
        for path in matches:
            print(f"- {path}")
        if i != len(confirmed_matches) - 1:
            print("")


def _human_readable(x: int) -> str:
    """
    Parameters
    ----------
    x: int
        An integer.

    Returns
    -------
    str
        A human-readable representation of x.

    Raises
    ------
    TypeError
        If `x` is not an integer.
    """
    if not isinstance(x, numbers.Integral):
        raise TypeError("x must be Integral")

    digits = len(str(x))
    if digits <= 3:
        return str(x)
    elif digits <= 6:
        return f"{x/10**3:.1f}k"
    elif digits <= 9:
        return f"{x/10**6:.1f}M"
    elif digits <= 12:
        return f"{x/10**9:.1f}G"
    return "******"


def _strip_colors(s: str) -> str:
    """
    Strip ASCII color codes from a string.

    Parameters
    ----------
    s: str
        The string to strip color codes from.

    Returns
    -------
    str
        A copy of s with all color codes removed.

    Raises
    ------
    TypeError
        If `s` is not a string.
    """
    if not isinstance(s, str):
        raise TypeError("s must be a string")

    return re.sub(r"\033\[[0-9]*m", "", s)


class FileTree:
    """
    A FileTree represents all of the files in a directory using a tree
    structure, with hierarchical tracking of the platform set used by
    each file and directory.
    """

    class Node:
        """
        A FileTree.Node represents a single file or directory in a FileTree.
        """

        def __init__(self, path, setmap=None, is_root=False):
            self.path = Path(path)
            self.children = {}
            self.setmap = setmap if setmap is not None else defaultdict(int)
            self.is_root = is_root

        @property
        def name(self):
            return self.path.name

        @property
        def platforms(self):
            return set().union(*self.setmap.keys())

        @property
        def sloc(self):
            return sum(self.setmap.values())

        def is_dir(self):
            return self.path.is_dir()

        def is_symlink(self):
            return self.path.is_symlink()

        def _platforms_str(self, all_platforms: set[str], labels: Iterable[str]=string.ascii_uppercase) -> str:
            platform_labels = []
            label_map = {p: l for p, l in zip(sorted(all_platforms), labels)}
            
            for platform in sorted(self.platforms):
                if platform in label_map:
                    platform_labels.append(f"\033[33m{label_map[platform]}\033[0m")
            
            return "".join(platform_labels) if platform_labels else "-"

        def _sloc_str(self, max_sloc: int) -> str:
            sloc = self.sloc
            width = len(_human_readable(max_sloc))
            return f"{_human_readable(sloc):>{width}}"

        def _coverage_str(self, platforms: set[str]) -> str:
            cov = coverage(self.setmap, platforms)
            return f"{cov:.1f}"

        def _average_coverage_str(self, platforms: set[str]) -> str:
            avg_cov = average_coverage(self.setmap, platforms)
            return f"{avg_cov:.1f}"

        def _meta_str(self, root: 'FileTree.Node') -> str:
            platforms = root.platforms
            max_sloc = root.sloc
            
            parts = [
                self._platforms_str(platforms),
                self._sloc_str(max_sloc),
                self._coverage_str(platforms),
                self._average_coverage_str(platforms)
            ]
            
            return "[" + " | ".join(parts) + "]"

    def __init__(self, rootdir: (str | os.PathLike[str])):
        self.root = self.Node(rootdir, is_root=True)
        self.root.path = Path(rootdir)

    def insert(self, filename: (str | os.PathLike[str]), setmap: defaultdict[str, int]):
        path = Path(filename)
        relative = path.relative_to(self.root.path)
        parts = relative.parts
        
        current = self.root
        current.setmap = defaultdict(int)
        
        # Create directory nodes as needed
        for part in parts[:-1]:
            if part not in current.children:
                dir_path = current.path / part
                current.children[part] = self.Node(dir_path)
            current = current.children[part]
        
        # Add the file node
        file_node = self.Node(path, setmap)
        current.children[parts[-1]] = file_node
        
        # Propagate setmap up the tree
        self._propagate_setmap(file_node)

    def _propagate_setmap(self, node: Node):
        current = node
        while current.path != self.root.path:
            parent = None
            for child_node in self.root.children.values():
                if current.path in child_node.path.parents:
                    parent = child_node
                    break
            
            if parent is None:
                parent = self.root
            
            for platform_set, count in current.setmap.items():
                parent.setmap[platform_set] += count
            
            current = parent

    def _print(self, node: Node, prefix: str='', connector: str='', fancy: bool=True):
        line = []
        
        if fancy:
            if node.is_dir():
                line.append("\033[34m")  # Blue for directories
            elif node.is_symlink():
                line.append("\033[35m")  # Magenta for symlinks
            else:
                line.append("\033[0m")  # Default for files
            
            line.append(connector)
            line.append(node.name)
            line.append("\033[0m")  # Reset color
            line.append(" ")
            line.append(node._meta_str(self.root))
        else:
            line.append(connector)
            line.append(node.name)
            line.append(" ")
            line.append(_strip_colors(node._meta_str(self.root)))
        
        print("".join(line))
        
        if not node.is_dir():
            return
            
        children = sorted(node.children.values(), key=lambda n: n.name)
        for i, child in enumerate(children):
            is_last = i == len(children) - 1
            new_prefix = prefix + ("    " if is_last else "│   ")
            new_connector = "└── " if is_last else "├── "
            self._print(child, new_prefix, new_connector, fancy)

    def write_to(self, stream: TextIO):
        original_stdout = sys.stdout
        try:
            sys.stdout = stream
            self._print(self.root, fancy=stream.isatty())
        finally:
            sys.stdout = original_stdout


def files(
    codebase: CodeBase,
    state: ParserState | None = None,
    stream: TextIO = sys.stdout,
):
    """
    Produce a file tree representing the code base.

    Parameters
    ----------
    codebase: CodeBase
        The code base to visualize as a tree.

    state: ParserState, default: None
        An optional ParserState used to annotate the tree with platform
        information.

    stream: TextIO, default: sys.stdout
        The stream to write the report to.

    Raises
    ------
    NotImplementedError
        If the number of directories in the code base is not 1.
    """
    if len(codebase.directories) != 1:
        raise NotImplementedError(
            "'files' report currently requires a code base with 1 directory.",
        )

    # Build up a tree from the list of files.
    tree = FileTree(codebase.directories[0])
    for f in codebase:
        setmap = defaultdict(int)
        if state:
            association = state.get_map(f)
            for node in filter(
                lambda x: isinstance(x, CodeNode),
                state.get_tree(f).walk(),
            ):
                platform = frozenset(association[node])
                setmap[platform] += node.num_lines
        tree.insert(f, setmap)

    print("", file=stream)
    print(_heading("Files", stream), file=stream)

    # Print a legend.
    legend = []
    legend += ["Legend:"]
    for i, platform in enumerate(sorted(tree.root.platforms)):
        label = string.ascii_uppercase[i]
        legend += [f"\033[33m{label}\033[0m: {platform}"]
    legend += [""]
    legend += ["Columns:"]
    header = [
        "Platforms",
        "SLOC",
        "Coverage (%)",
        "Avg. Coverage (%)",
    ]
    legend += ["[" + " | ".join(header) + "]"]
    legend += [""]
    legend = "\n".join(legend)
    if not stream.isatty():
        legend = _strip_colors(legend)
    print(legend, file=stream)

    # Print the tree.
    tree.write_to(stream)

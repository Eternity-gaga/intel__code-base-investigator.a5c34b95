# Copyright (C) 2019-2024 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
"""
Contains classes and functions related to parsing a file,
and building a tree of nodes from it.
"""

import logging
import os

from codebasin import preprocessor
from codebasin.file_source import get_file_source

log = logging.getLogger(__name__)


class LineGroup:
    """
    Represents a grouping of lines. It contains the extent, and the
    number of countable lines for the group.
    """

    def __init__(self):
        self.line_count = 0
        self.start_line = -1
        self.end_line = -1
        self.lines = []
        self.body = []

    def empty(self):
        """
        Return a boolean that tells if this group contains any line
        information or not.
        """
        if (
            (self.line_count != 0)
            or (self.start_line != -1)
            or (self.end_line != -1)
        ):
            return False
        return True

    def add_line(self, phys_int, sloc_count, source=None, lines=None):
        """
        Add a line to this line group. Update the extent appropriately,
        and if it's a countable line, add it to the line count.
        """

        if self.start_line == -1 or phys_int[0] < self.start_line:
            self.start_line = phys_int[0]

        if phys_int[1] - 1 > self.end_line:
            self.end_line = phys_int[1] - 1

        self.line_count += sloc_count
        if source is not None:
            self.body.append(source)
        if lines is not None:
            self.lines.extend(lines)

    def reset(self):
        """
        Reset the countable group
        """
        self.line_count = 0
        self.start_line = -1
        self.end_line = -1
        self.lines = []
        self.body = []

    def merge(self, line_group):
        """
        Merge another line group into this line group, and reset the
        other group.
        """
        self.line_count += line_group.line_count

        if self.start_line == -1:
            self.start_line = line_group.start_line
        elif line_group.start_line == -1:
            line_group.start_line = self.start_line
        self.start_line = min(self.start_line, line_group.start_line)

        self.lines.extend(line_group.lines)
        self.body.extend(line_group.body)

        self.end_line = max(self.end_line, line_group.end_line)
        line_group.reset()


class FileParser:
    """
    Contains methods for parsing an entire source file and returning a
    source tree object, along with utility methods for determining
    information about source lines and helping to build the source tree.
    """

    def __init__(self, _filename):
        """
        Initialize the file parser with the given filename.
        """
        self.filename = _filename
        self.file_source = None

    @staticmethod
    def handle_directive(out_tree, groups, logical_line):
        """
        Handle inserting code and directive nodes, where appropriate.
        Update the file group, and reset the code and directive groups.
        """
        if not groups["code"].empty():
            FileParser.insert_code_node(out_tree, groups["code"])
            groups["file"].merge(groups["code"])
            groups["code"].reset()

        if not groups["directive"].empty():
            FileParser.insert_directive_node(out_tree, groups["directive"], logical_line)
            groups["file"].merge(groups["directive"])
            groups["directive"].reset()

    @staticmethod
    def insert_code_node(tree, line_group):
        """
        Build a code node, and insert it into the source tree
        """
        if line_group.empty():
            return
        tree.insert_code_node(
            line_group.start_line,
            line_group.end_line,
            line_group.line_count,
            line_group.lines,
            line_group.body,
        )

    @staticmethod
    def insert_directive_node(tree, line_group, logical_line):
        """
        Build a directive node by parsing a directive line, and insert a
        new directive node into the tree.
        """
        if line_group.empty():
            return
        tree.insert_directive_node(
            line_group.start_line,
            line_group.end_line,
            line_group.line_count,
            line_group.lines,
            line_group.body,
            logical_line,
        )

    def parse_file(self, *, summarize_only=False, language=None):
        """
        Parse the file that this parser points at, build a SourceTree
        representing this file, and return it.
        """
        if not os.path.isfile(self.filename):
            log.error("File not found: %s", self.filename)
            return None

        self.file_source = get_file_source(self.filename, language)
        if self.file_source is None:
            log.error("Unsupported file type: %s", self.filename)
            return None

        return preprocessor.parse_file(
            self.filename,
            self.file_source,
            summarize_only=summarize_only,
        )

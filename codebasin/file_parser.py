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
        self._filename = os.path.abspath(_filename)

    @staticmethod
    def handle_directive(out_tree, groups, logical_line):
        """
        Handle inserting code and directive nodes, where appropriate.
        Update the file group, and reset the code and directive groups.
        """
        # We will actually use this directive, if it is not empty
        # We need to finalize the previously started
        # CodeNode (if there was one) before processing
        # this DirectiveNode
        if not groups["code"].empty():
            FileParser.insert_code_node(out_tree, groups["code"])
            groups["file"].merge(groups["code"])

        FileParser.insert_directive_node(
            out_tree,
            groups["directive"],
            logical_line,
        )

        groups["file"].merge(groups["directive"])

    @staticmethod
    def insert_code_node(tree, line_group):
        """
        Build a code node, and insert it into the source tree
        """
        new_node = preprocessor.CodeNode(
            line_group.start_line,
            line_group.end_line,
            line_group.line_count,
            line_group.body,
            lines=line_group.lines,
        )
        tree.insert(new_node)

    @staticmethod
    def insert_directive_node(tree, line_group, logical_line):
        """
        Build a directive node by parsing a directive line, and insert a
        new directive node into the tree.
        """
        new_node = preprocessor.DirectiveParser(
            preprocessor.Lexer(logical_line, line_group.start_line).tokenize(),
        ).parse()
        new_node.start_line = line_group.start_line
        new_node.end_line = line_group.end_line
        new_node.num_lines = line_group.line_count
        new_node.lines = line_group.lines

        # Issue a warning for unrecognized directives, but suppress warnings
        # for common directives that shouldn't impact correctness.
        if isinstance(new_node, preprocessor.UnrecognizedDirectiveNode):
            tokens = new_node.tokens
            unhandled = ["line", "warning", "error"]
            if len(tokens) >= 2 and str(tokens[1]) not in unhandled:
                filename = tree.root.filename
                line = tokens[0].line
                column = tokens[0].col
                spelling = new_node.spelling()
                message = f"unrecognized directive '{spelling}'"
                log.warning(f"{filename}:{line}:{column}: {message}")

        tree.insert(new_node)

    def parse_file(self, *, summarize_only=False, language=None):
        """
        Parse the file that this parser points at, build a SourceTree
        representing this file, and return it.
        """
        source = get_file_source(self._filename)
        if source is None:
            return None

        out_tree = preprocessor.SourceTree(self._filename)
        groups = {
            "file": LineGroup(),
            "code": LineGroup(),
            "directive": LineGroup(),
        }

        lexer = preprocessor.Lexer(source)
        tokens = lexer.tokenize()

        for token in tokens:
            if isinstance(token, preprocessor.LogicalLine):
                if token.is_directive:
                    self.handle_directive(out_tree, groups, token)
                else:
                    # Countable line of code
                    groups["code"].add_line(
                        token.phys,
                        token.sloc_count,
                        source=token.source,
                        lines=token.lines,
                    )
            else:
                # Physical line (comment or whitespace)
                groups["code"].add_line(
                    token.phys,
                    0,
                    source=token.source,
                    lines=token.lines,
                )

        # Insert any remaining code after last directive
        if not groups["code"].empty():
            self.insert_code_node(out_tree, groups["code"])
            groups["file"].merge(groups["code"])

        return out_tree

#!/usr/bin/env python3
# Copyright (C) 2019-2024 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause

import logging
import re


class Formatter(logging.Formatter):
    """
    A Formatter that formats LogRecords using a format inspired by compilers
    like gcc/clang, with optional colors.
    """

    def __init__(self, *, colors: bool = False):
        """
        Initialize this Formatter.

        Parameters
        ----------
        colors: bool, default: False
            Whether to colorize the output.
        """
        self.colors = colors

    def format(self, record: logging.LogRecord) ->str:
        """
        Format the specified record.

        Parameters
        ----------
        record: logging.LogRecord
            The record to format.

        Returns
        -------
        str
            The formatted output string.
        """
        # Determine level name
        level = record.levelname.lower()
        if record.levelno == logging.WARNING:
            level = "warning"
        elif record.levelno == logging.ERROR:
            level = "error"
    
        # Format the basic message
        formatted = f"{record.filename}:{record.lineno}: {level}: {record.getMessage()}"
    
        if self.colors:
            # Add color codes
            if record.levelno == logging.WARNING:
                formatted = f"\033[33m{formatted}\033[0m"  # Yellow
            elif record.levelno == logging.ERROR:
                formatted = f"\033[31m{formatted}\033[0m"  # Red
    
        return formatted


class MetaWarning:
    """
    A MetaWarning is used to represent multiple warnings, and to provide
    suggested actions to the user.
    """

    def __init__(self, regex: str, msg: str):
        """
        Initialize a new MetaWarning.

        Parameters
        ----------
        regex: str
            A regular expression used to identify constituent warnings.
            If any warning matches `regex`, this MetaWarning will trigger.

        msg: str
            The message to display when this MetaWarning is triggered.
        """
        self.regex = re.compile(regex)
        self.msg = msg
        self._count = 0

    def inspect(self, record: logging.LogRecord) -> bool:
        """
        Inspect a LogRecord to determine if it matches this MetaWarning.

        Parameters
        ----------
        record: logging.LogRecord
            The LogRecord to inspect.

        Returns
        -------
        bool
            True if `record` matches this MetaWarning and False otherwise.
        """
        if self.regex.search(record.msg):
            self._count += 1
            return True
        return False

    def warn(self, logger: logging.Logger):
        """
        Produce the warning associated with this MetaWarning.

        Parameters
        ----------
        log: logging.Logger
            The Logger that should be used to generate the MetaWarning.
        """
        if self._count == 0:
            return
        logger.warning(self.msg.format(self._count))


class WarningAggregator(logging.Filter):
    """
    A WarningAggregator is a logging.Filter that inspects warnings to generate
    meta-warnings and statistics. It does not perform any filtering, but uses
    the logging.Filter mechanism as a hook to automatically inspect every
    warning passing through a logger.
    """

    def __init__(self):
        self.meta_warnings = [
            MetaWarning(".", "{} warnings generated during preprocessing."),
            MetaWarning(
                "user include",
                "{} user include files could not be found.\n"
                + "  These could contain important macros and includes.\n"
                + "  Suggested solutions:\n"
                + "  - Check that the file(s) exist in the code base.\n"
                + "  - Check the include paths in the compilation database.\n"
                + "  - Check if the include(s) should have used '<>'.",
            ),
            MetaWarning(
                "system include",
                "{} system include files could not be found.\n"
                + "  These could define important feature macros.\n"
                + "  Suggested solutions:\n"
                + "  - Check that the file(s) exist on your system.\n"
                + "  - Use .cbi/config to define system include paths.\n"
                + "  - Use .cbi/config to define important macros.",
            ),
        ]

    def filter(self, record: logging.LogRecord) -> bool:
        """
        Inspect the specified LogRecord, attempting to match it against each
        possible MetaWarning.

        Parameters
        ----------
        record: logging.LogRecord
            The record to inspect.

        Returns
        -------
        bool
            True, to prevent any warnings from being filtered.
        """
        if record.levelno == logging.WARNING:
            for meta_warning in self.meta_warnings:
                meta_warning.inspect(record)
        return True

    def warn(self, logger: logging.Logger):
        """
        Produce the warning associated with any MetaWarning(s) that were
        matched by this WarningAggregator.

        Parameters
        ----------
        logger: logging.Logger
            The Logger that should be used to generate the MetaWarning(s).
        """
        for meta_warning in self.meta_warnings:
            meta_warning.warn(logger)

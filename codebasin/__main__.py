#!/usr/bin/env python3
# Copyright (C) 2019-2024 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
"""
This script is the main executable of Code Base Investigator.
"""

import argparse
import logging
import os
import sys

from codebasin import CodeBase, config, finder, report, util
from codebasin._detail.logging import Formatter, WarningAggregator

log = logging.getLogger("codebasin")
version = "1.2.0"


def _help_string(*lines: str, is_long=False, is_last=False):
    """
    Parameters
    ----------
    *lines: str
        Each line in the help string.

    is_long: bool
        A flag indicating whether the option is long enough to generate an
        initial newline by default.

    is_last: bool
        A flag indicating whether the option is the last in the list.

    Returns
    -------
        An argparse help string formatted as a paragraph.
    """
    result = ""

    # A long option like --exclude will force a newline.
    if not is_long:
        result = "\n"

    # argparse.HelpFormatter indents by 24 characters.
    # We cannot override this directly, but can delete them with backspaces.
    lines = ["\b" * 20 + x for x in lines]

    # The additional space is required for argparse to respect newlines.
    result += "\n".join(lines)

    if not is_last:
        result += "\n "

    return result


def _main():
    """TODO: Implement this function"""
    parser = argparse.ArgumentParser(
        description="Code Base Investigator",
        formatter_class=argparse.RawTextHelpFormatter,
    )

    # Required arguments
    parser.add_argument(
        "config",
        help=_help_string(
            "Configuration file (YAML format) specifying:",
            "- The code base(s) to analyze",
            "- The compilation database(s) to use",
            "- The platforms to consider",
            is_long=True,
        ),
    )

    # Optional arguments
    parser.add_argument(
        "--output",
        "-o",
        help=_help_string(
            "Output file for report (default: stdout)",
            is_last=True,
        ),
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="count",
        default=0,
        help=_help_string(
            "Increase verbosity (can be specified multiple times)",
            is_last=True,
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {version}",
        help=_help_string(
            "Show version number and exit",
            is_last=True,
        ),
    )

    args = parser.parse_args()

    # Configure logging
    log_level = logging.WARNING
    if args.verbose == 1:
        log_level = logging.INFO
    elif args.verbose >= 2:
        log_level = logging.DEBUG
    logging.basicConfig(level=log_level)
    log.setLevel(log_level)

    # Process configuration file
    try:
        conf = config.load_file(args.config)
    except Exception as e:
        log.error(f"Error loading configuration file: {e}")
        sys.exit(1)

    # Create codebase object
    codebase = CodeBase(conf["codebase"])

    # Find nodes in the codebase
    try:
        finder.find_nodes(codebase, conf["compile_commands"], conf["platforms"])
    except Exception as e:
        log.error(f"Error processing codebase: {e}")
        sys.exit(1)

    # Generate report
    rep = report.create_report(codebase)

    # Output report
    if args.output:
        try:
            with open(args.output, "w") as f:
                f.write(rep)
        except Exception as e:
            log.error(f"Error writing output file: {e}")
            sys.exit(1)
    else:
        print(rep)

    # Show any warnings that were collected
    if WarningAggregator.count > 0:
        log.warning(f"{WarningAggregator.count} warnings were generated during processing")


def main():
    try:
        _main()
    except Exception as e:
        log.error(str(e))
        sys.exit(1)


if __name__ == "__main__":
    sys.argv[0] = "codebasin"
    main()

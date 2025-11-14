# Copyright (C) 2019-2024 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause

import os
from pathlib import Path


def is_source_file(filename: (str | os.PathLike)) ->bool:
    """
    Parameters
    ----------
    filename: Union[str, os.Pathlike]
        The filename of a potential source file.

    Returns
    -------
    bool
        True if the file ends in a recognized extension and False otherwise.
        Only files that can be parsed correctly have recognized extensions.

    Raises
    ------
    TypeError
        If filename is not a string or Path.
    """
    if not isinstance(filename, (str, os.PathLike)):
        raise TypeError("filename must be a string or PathLike object")
    
    # Convert to Path object if it's a string
    path = Path(filename) if isinstance(filename, str) else filename
    
    # List of recognized source file extensions
    source_extensions = {'.c', '.cpp', '.cc', '.cxx', '.h', '.hpp', '.hxx', '.py'}
    
    # Check if the file has a recognized extension
    return path.suffix.lower() in source_extensions

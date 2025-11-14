# Copyright (C) 2019-2024 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
"""
Contains the Platform class used to specify definitions and include
options for a specific platform.
"""

import os


class Platform:
    """
    Represents a platform, and everything associated with a platform.
    Contains a list of definitions, and include paths.
    """

    def __init__(self, name, _root_dir):
        self.name = name
        self._root_dir = _root_dir
        self._include_paths = []
        self._definitions = {}
        self._includes_to_skip = set()

    def add_include_path(self, path):
        if path not in self._include_paths:
            self._include_paths.append(path)

    def undefine(self, identifier):
        if identifier in self._definitions:
            del self._definitions[identifier]

    def define(self, identifier, macro):
        if identifier not in self._definitions:
            self._definitions[identifier] = macro

    def add_include_to_skip(self, fn):
        self._includes_to_skip.add(fn)

    def process_include(self, fn):
        return fn not in self._includes_to_skip

    def is_defined(self, identifier):
        return identifier in self._definitions

    def get_macro(self, identifier):
        return self._definitions.get(identifier, None)

    def find_include_file(self, filename, this_path, is_system_include=False):
        # Check in the current directory first
        if os.path.exists(os.path.join(this_path, filename)):
            return os.path.join(this_path, filename)
        
        # Check system includes (without root_dir)
        if is_system_include:
            for path in self._include_paths:
                full_path = os.path.join(path, filename)
                if os.path.exists(full_path):
                    return full_path
        else:
            # Check local includes (with root_dir)
            for path in self._include_paths:
                full_path = os.path.join(self._root_dir, path, filename)
                if os.path.exists(full_path):
                    return full_path
        
        return None

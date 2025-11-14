# Copyright (C) 2019-2024 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
"""
Contains classes and functions related to language detection
and providing information about the language to other parts of
code base investigator
"""

import logging
import os

log = logging.getLogger(__name__)


class FileLanguage:
    """
    Represents the language and modifiers for a given filename
    """
    _supported_languages = ['fortran-free', 'fortran-fixed', 'c', 'c++', 'asm']
    _language_extensions = {}
    _language_extensions['fortran-free'] = ['.f90', '.F90']
    _language_extensions['fortran-fixed'] = ['.f', '.ftn', '.fpp', '.F',
        '.FOR', '.FTN', '.FPP']
    _language_extensions['c'] = ['.c', '.h']
    _language_extensions['c++'] = ['.c++', '.cxx', '.cpp', '.cc', '.hpp',
        '.hxx', '.h++', '.hh', '.inc', '.inl', '.tcc', '.icc', '.ipp',
        '.cu', '.cuh', '.cl']
    _language_extensions['asm'] = ['.s', '.S', '.asm']

    def __init__(self, filename):
        """Initialize the FileLanguage object with the given filename and detect its language"""
        self.filename = filename
        self.language = None
        
        # Get file extension
        _, ext = os.path.splitext(filename)
        ext = ext.lower()
        
        # Find language that matches this extension
        for lang, exts in self._language_extensions.items():
            if ext in [e.lower() for e in exts]:
                self.language = lang
                break

    def get_language(self):
        """Return the detected language of the file"""
        return self.language

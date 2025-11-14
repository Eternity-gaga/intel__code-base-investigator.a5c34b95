// Copyright (c) 2024 Intel Corporation
// SPDX-License-Identifier: 0BSD
#include <cstdio>
#include "third-party/library.h"
void foo();

int main(int argc, char* argv[]) {
    printf("Program started with %d arguments\n", argc);
    for (int i = 0; i < argc; i++) {
        printf("Argument %d: %s\n", i, argv[i]);
    }
    
    foo();
    
    return 0;
}

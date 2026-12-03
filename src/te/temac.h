/*	temac.h

	TE for CP/M-68K on the Macintosh: what MESCC's headers gave TE, for
	Alcyon C.  It replaces TE's #include <mescc.h>, <string.h>, <ctype.h>,
	<fileio.h> and <sprintf.h> (see tools/te.py).

	Copyright (c) 2026 the cpm68mac authors.  Part of the port of TE, by
	Miguel Garcia / FloppySoftware.

	This program is free software; you can redistribute it and/or modify it
	under the terms of the GNU General Public License as published by the
	Free Software Foundation; either version 2, or (at your option) any
	later version.

	This program is distributed in the hope that it will be useful,
	but WITHOUT ANY WARRANTY; without even the implied warranty of
	MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
	GNU General Public License for more details.
*/

#include <stdio.h>
#include <ctype.h>

/* Alcyon has 16-bit ints but 32-bit pointers: a null pointer passed to a
   function has to be a long, and TE's arrays of line pointers are arrays
   of pointers, not of MESCC's 16-bit WORDs */
#undef NULL
#define NULL 0L
#define WORD char *
#define SIZEOF_INT 2
#define SIZEOF_PTR 4

#define FILENAME_MAX 16		/* "15:A:FILENAME.TYP" less the user */

/* What the library returns that is not an int */
char *malloc(), *strcpy(), *strcat(), *strchr(), *fgets();
FILE *fopen();
long __BDOS();

/* Alcyon's toupper() and tolower() are macros that use their argument
   twice, and TE calls toupper(getchr()): functions, in te_mac.c */
#undef toupper
#undef tolower

#define remove unlink
#define bdos_a(fn, arg) ((int)__BDOS((fn), (long)(arg)))

/* TE's own functions that return pointers */
char *AllocMem(), *CurrentFile(), *GetKeyName(), *GetKeyWhat();

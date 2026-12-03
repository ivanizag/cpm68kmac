/*      te_mac.c

        Text editor.

        Adaptation for CP/M-68K on the Macintosh Plus, made from te_ansi.c.

        Copyright (c) 2015-2021 Miguel Garcia / FloppySoftware
        Copyright (c) 2026 the cpm68mac authors (this adaptation)

        This program is free software; you can redistribute it and/or modify it
        under the terms of the GNU General Public License as published by the
        Free Software Foundation; either version 2, or (at your option) any
        later version.

        This program is distributed in the hope that it will be useful,
        but WITHOUT ANY WARRANTY; without even the implied warranty of
        MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
        GNU General Public License for more details.

        You should have received a copy of the GNU General Public License
        along with this program; if not, write to the Free Software
        Foundation, 675 Mass Ave, Cambridge, MA 02139, USA.

        Usage:

        te [filename]

        Compilation:

        See the Makefile: tools/te.py prepares the sources for Alcyon C.

        Notes:

        The BIOS draws a VT52 screen of 24 lines of 80, without reverse
        video.  The keys are TE's own (TE_ANSI.CF), except:
        - the Mac keyboard has no DEL key: ^G deletes the character on the
          right, as in WordStar, and ^Y deletes the line or the block; macros
          run with ^Q.
        - the arrows up, down and right send ^^, ^_ and ^]: they are read as
          ^E, ^X and ^D.  The left arrow sends ^H, the same as Backspace,
          so it deletes: ^S moves left.
        - the keypad's Clear key, or Ctrl-[, is ESC.
*/

/* Default configuration values
   ----------------------------
*/
#define CRT_DEF_ROWS 24
#define CRT_DEF_COLS 80

/* Options
   -------
*/
#define OPT_Z80   0     /* no Z80 code */
#define OPT_LWORD 0     /* Go to word on the left */
#define OPT_RWORD 0     /* Go to word on the right */
#define OPT_FIND  1     /* Find string */
#define OPT_GOTO  1     /* Go to line # */
#define OPT_BLOCK 1     /* Block selection */
#define OPT_MACRO 1     /* Enable macros */

#define CRT_CAN_REV 0   /* no reverse video */

/* Include main code
   -----------------
*/
#include "te.c"

/* Configuration: what the TE_CONF block in te_conf.c holds, and TECF
   patches in the CP/M-80 versions, with the values of TE_ANSI.CF
   ------------------------------------------------------------------
*/
unsigned int cf_start;
unsigned char cf_version = 2;
char cf_name[32] = "Macintosh Plus";
unsigned char cf_rows = 24;
unsigned char cf_cols = 80;
int cf_mx_lines = 4096;         /* 16K of pointers */
unsigned char cf_tab_cols = 4;
unsigned char cf_num = 5;       /* 4 digits and the separator */
unsigned char cf_clang = 1;
unsigned char cf_indent = 1;
unsigned char cf_list = 1;
char cf_list_chr[8] = "-*>";
unsigned char cf_rul_chr = '.';
unsigned char cf_rul_tab = '!';
unsigned char cf_vert_chr = '|';
unsigned char cf_horz_chr = '-';
unsigned char cf_lnum_chr = '|';
char cf_cr_name[8] = "RETURN";
char cf_esc_name[8] = "ESC";

/* Key bindings, in the order of K_UP .. K_MACRO in te_keys.h */
unsigned char cf_keys[KEYS_MAX] = {
        CTL_E, CTL_X, CTL_S, CTL_D,     /* up down left right */
        CTL_V, CTL_A, CTL_P, CTL_F,     /* begin end top bottom */
        CTL_R, CTL_C,                   /* page up, page down */
        CTL_I, CTL_M, ESC,              /* tab, return, escape */
        CTL_G, CTL_H,                   /* delete right, delete left */
        CTL_U, CTL_O, CTL_W,            /* cut copy paste */
        CTL_Y, CTL_T,                   /* delete, clear clipboard */
        CTL_K, CTL_L, CTL_J,            /* find, find next, go to line */
        0, 0,                           /* word left, word right */
        CTL_B, CTL_B, CTL_B,            /* block start, end, unset */
        CTL_Q                           /* macro */
};
unsigned char cf_keys_ex[KEYS_MAX] = {
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
        0, 0, 0, 0, 0,
        'S', 'E', 'U',
        0
};

int cf_bytes;

/* Console: BDOS direct console I/O, which neither waits nor echoes
   ----------------------------------------------------------------
*/
#define DCONIO 6

/* Setup CRT: Used when the editor starts
   --------------------------------------
*/
CrtSetup()
{
}

/* Reset CRT: Used when the editor exits
   -------------------------------------
*/
CrtReset()
{
}

/* Output character to the CRT
   ---------------------------
   All program output is done with this function.
   On '\n' outputs '\n' + '\r'.
*/
CrtOut(ch)
int ch;
{
        __BDOS(DCONIO, (long)(ch & 0xFF));
        if(ch == '\n')
                __BDOS(DCONIO, (long)'\r');
}

/* Input character from the keyboard
   ---------------------------------
   All program input is done with this function.
*/
CrtIn()
{
        int ch;

        while(!(ch = (int)__BDOS(DCONIO, 0xFFL) & 0xFF))
                ;

        switch(ch) {
                case 0x1E : return CTL_E;       /* up arrow */
                case 0x1F : return CTL_X;       /* down arrow */
                case 0x1D : return CTL_D;       /* right arrow */
        }

        return ch;
}

/* Clear screen and send cursor to 0,0
   -----------------------------------
*/
CrtClear()
{
        CrtOut(ESC); CrtOut('H');
        CrtOut(ESC); CrtOut('J');
}

/* Locate the cursor (HOME is 0,0)
   -------------------------------
*/
CrtLocate(row, col)
int row, col;
{
        CrtOut(ESC); CrtOut('Y'); CrtOut(row + 32); CrtOut(col + 32);
}

/* Erase line and cursor to row,0
   ------------------------------
*/
CrtClearLine(row)
int row;
{
        CrtLocate(row, 0); CrtClearEol();
}

/* Erase from the cursor to the end of the line
   --------------------------------------------
*/
CrtClearEol()
{
        CrtOut(ESC); CrtOut('K');
}

/* Turn on / off reverse video: there is none
   ------------------------------------------
*/
CrtReverse(on)
int on;
{
}

/* What MESCC's library had and Alcyon's has not, or as a macro
   ------------------------------------------------------------
*/
toupper(ch)
int ch;
{
        return ch >= 'a' && ch <= 'z' ? ch - 'a' + 'A' : ch;
}

tolower(ch)
int ch;
{
        return ch >= 'A' && ch <= 'Z' ? ch - 'A' + 'a' : ch;
}

memcmp(s1, s2, n)
char *s1, *s2; int n;
{
        while(n--) {
                if(*s1 != *s2)
                        return (*s1 & 0xFF) - (*s2 & 0xFF);
                ++s1; ++s2;
        }
        return 0;
}

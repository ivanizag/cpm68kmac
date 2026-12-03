/************************************************************************/
/*      SETUP: the settings of CP/M-68K on the Macintosh Plus           */
/*                                                                      */
/*      An interactive menu to choose the keyboard layout and the       */
/*      background, which take effect at once, then to save them on     */
/*      the disk CP/M started from, keep them until the next boot, or   */
/*      go back to what there was.  The settings go into the copy of    */
/*      CP/M on its boot tracks: on a floppy the first tracks of A:,    */
/*      on a SCSI disk its CPMBOOT partition, which BIOS functions 53   */
/*      and 54 (ours) read and write.                                   */
/*                                                                      */
/*      BIOS function 50 (ours) gives the address of where CP/M starts  */
/*      (a long), followed by the settings block as it is kept in the   */
/*      data of CP/M: cfg (CFGSZ bytes) then the keyboard layout table  */
/*      (KSIZE).  The layouts on offer are in layouts.s, made by        */
/*      tools/mkkeys.py.  Alcyon C.                                     */
/************************************************************************/

#define LONG    long
#define WORD    short
#define BYTE    char
#define REG     register

#define CFGSZ   16              /* cfg: version, video, spare */
#define KSIZE   1024            /* a layout table */
#define SETSZ   (CFGSZ + KSIZE) /* the block saved */
#define BOOTBLK 1024L           /* the boot blocks before CP/M on track 0 */
#define VIDEO   1               /* cfg word: 0 white background, 1 black */

extern LONG bios();     /* setups.s: bios(func, d1, d2) */
extern WORD kbnum;      /* layouts.s: how many layouts */
extern BYTE kbdesc[];   /*            their names, 24 bytes each */
extern BYTE kblist[];   /*            their tables */

/* the key codes of 1-9, the same on every Plus keyboard */
BYTE numkey[] = { 0x12, 0x13, 0x14, 0x15, 0x17, 0x16, 0x1a, 0x1c, 0x19 };
#define KPLAIN  16      /* the plain characters in a layout table */

BYTE    secbuf[128];
BYTE    old[SETSZ];     /* the settings as SETUP found them */
BYTE    *set;           /* the settings block in the BIOS */
WORD    *cfg;
BYTE    *kb;
LONG    sysbase;

putch(c)
WORD c;
{
        bios(4L, (LONG)(c & 0xff), 0L); /* CONOUT */
}

WORD getch()
{
        return (WORD)bios(3L, 0L, 0L) & 0xff;   /* CONIN */
}

pstr(s)
REG BYTE *s;
{
        while (*s) putch(*s++);
}

/* the name of layout table t, padded to 8 */
pname(t, pad)
REG BYTE *t;
WORD pad;
{
        REG WORD i;

        for (i = 0; i < 8 && t[i]; i++) putch(t[i]);
        if (pad) for (; i < 8; i++) putch(' ');
}

WORD upper(c)
REG WORD c;
{
        return (c >= 'a' && c <= 'z') ? c - 32 : c;
}

copy(to, from, n)
REG BYTE *to, *from;
REG WORD n;
{
        while (n-- > 0) *to++ = *from++;
}

/* the index of the layout in use in kblist, or -1 */
WORD current()
{
        REG WORD i, j;
        REG BYTE *l;

        for (i = 0, l = kblist; i < kbnum; i++, l += KSIZE) {
                for (j = 0; j < 8 && l[j] == kb[j]; j++)
                        ;
                if (j == 8) return i;
        }
        return -1;
}

/* the number 1-9 key c is on, without Shift, in the layout in use: on
   some keyboards (French) the digits need Shift; 0 if none */
WORD number(c)
REG WORD c;
{
        REG WORD i;

        if (c >= '1' && c <= '9') return c - '0';
        for (i = 0; i < 9; i++)
                if ((kb[KPLAIN + numkey[i]] & 0xff) == c) return i + 1;
        return 0;
}

menu()
{
        REG WORD i;

        putch(26);      /* clear, in the new colours */
        pstr("CP/M-68K for the Macintosh Plus: setup\r\n\r\n");
        pstr("  K  Keyboard layout   ");
        pname(kb, 1);
        if ((i = current()) >= 0) pstr(&kbdesc[i * 24]);
        pstr("\r\n");
        pstr("  B  Background        ");
        pstr(cfg[VIDEO] & 1 ? "black" : "white");
        pstr("\r\n\r\n");
        pstr(bios(53L, 0L, (LONG)secbuf) == -1L ?
            "  S  Save on the disk in A: and use\r\n" :
            "  S  Save on the hard disk CP/M started from, and use\r\n");
        pstr("  U  Use until the next boot\r\n");
        pstr("  Q  Quit, leaving the settings as they were\r\n\r\n");
        pstr("Choice? ");
}

/* choose a layout from the list */
layouts()
{
        REG WORD i, c;
        REG BYTE *l;

        pstr("K\r\n\r\nKeyboard layouts:\r\n\r\n");
        for (i = 0, l = kblist; i < kbnum && i < 9; i++, l += KSIZE) {
                pstr("  ");
                putch('1' + i);
                pstr("  ");
                pname(l, 1);
                pstr(&kbdesc[i * 24]);
                pstr("\r\n");
        }
        pstr("\r\nLayout number (Return to keep ");
        pname(kb, 0);
        pstr(")? ");
        for (;;) {
                c = getch();
                if (c == 13 || c == 27 || c == 3) return;
                i = number(c);
                if (i >= 1 && i <= kbnum) break;
        }
        bios(50L, 0L, 0L);      /* forget a pending dead key */
        copy(kb, &kblist[(i - 1) * KSIZE], KSIZE);
}

/* write the settings block into the copy of CP/M on the boot tracks of
   drive A, sector by sector through the BIOS */
WORD save()
{
        REG LONG s, a, off, end;
        REG WORD j;

        off = BOOTBLK + ((LONG)set - sysbase);
        end = off + SETSZ;
        if (bios(53L, off >> 7, (LONG)secbuf) != -1L) {  /* a SCSI disk */
                for (s = off & ~127L; s < end; s += 128) {
                        if (bios(53L, s >> 7, (LONG)secbuf)) return 0;
                        for (j = 0; j < 128; j++) {
                                a = s + j;
                                if (a >= off && a < end) secbuf[j] = set[a - off];
                        }
                        if (bios(54L, s >> 7, (LONG)secbuf)) return 0;
                }
                return 1;
        }
        if (bios(9L, 0L, 0L) == 0L) return 0;           /* SELDSK A: */
        for (s = off & ~127L; s < end; s += 128) {
                bios(10L, s >> 13, 0L);                 /* SETTRK */
                bios(11L, (s & 8191L) >> 7, 0L);        /* SETSEC */
                bios(12L, (LONG)secbuf, 0L);            /* SETDMA */
                if (bios(13L, 0L, 0L)) return 0;        /* READ */
                for (j = 0; j < 128; j++) {
                        a = s + j;
                        if (a >= off && a < end) secbuf[j] = set[a - off];
                }
                bios(10L, s >> 13, 0L);
                bios(11L, (s & 8191L) >> 7, 0L);
                bios(12L, (LONG)secbuf, 0L);
                if (bios(14L, 0L, 0L)) return 0;        /* WRITE */
        }
        return bios(21L, 0L, 0L) == 0L;                 /* FLUSH */
}

main()
{
        REG WORD c;
        LONG info;

        info = bios(50L, 0L, 0L);
        if (info == 0L) {
                pstr("SETUP: this is not the Macintosh Plus BIOS\r\n");
                return;
        }
        sysbase = *(LONG *)info;
        set = (BYTE *)(info + 4);
        cfg = (WORD *)set;
        kb = set + CFGSZ;
        copy(old, set, SETSZ);

        for (;;) {
                menu();
                c = upper(getch());
                switch (c) {
                case 'K':
                        layouts();
                        break;
                case 'B':
                        cfg[VIDEO] ^= 1;
                        break;
                case 'S':
                        pstr("S\r\n");
                        pstr(save() ? "Saved\r\n" :
                            "Disk error: NOT saved, in use until the next boot\r\n");
                        return;
                case 'U':
                        pstr("U\r\nIn use until the next boot\r\n");
                        return;
                case 'Q':
                case 3:                 /* ^C */
                case 27:                /* ESC */
                        bios(50L, 0L, 0L);
                        copy(set, old, SETSZ);
                        putch(26);      /* back to the old colours */
                        pstr("Settings unchanged\r\n");
                        return;
                }
        }
}
